#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Replaces Java files of lanes.tsv by AOSP's own, newest release that fits first. Dirty side.

aosp_swap.py plan [--only REGEX] [--not PATH...] --out PLAN.tsv   finds the release for each file, changes nothing
aosp_swap.py apply PLAN.tsv [--only REGEX]                        writes the files, each with its origin line
aosp_swap.py undo PLAN.tsv --only REGEX                           puts back what dine-atl's HEAD has, for swapped files
aosp_swap.py rows PLAN.tsv [--only REGEX]                         the rows for dine-atl/licensing/AOSP.md

A release's file fits when the whole tree compiles with it, it has every public and protected member the old class
offers, it drops no native method, and each native method it adds is defined in some C source. A member that no
release offers may go. AOSP files our tree lacks are added when a swapped file names them, one level deep
(annotations: with the annotations on them): kind "helper" in the plan. The old classes are the Linux build's jars:
build before planning. The plan can't see behaviour of our own that a file holds: compare each pair, exclude with --not.
A plan made after its own swaps were built compares them with themselves: its "dropped" column is empty then.
out/aosp/modules-utils-android-17.0.0_r2/java is `java/` of platform/frameworks/libs/modules-utils at that tag, which
holds the annotations since Android 13.
"""
import argparse
import csv
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from itertools import repeat
from multiprocessing import get_context
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import apidiff  # noqa: E402
import classfile as cf  # noqa: E402
from lanetable import AOSP, ATL, lanes  # noqa: E402
from skeleton import BOOT, JARS  # noqa: E402

RELEASES = ['android-17.0.0_r2', 'android-16.0.0_r4', 'android-15.0.0_r36', 'android-13.0.0_r84', 'android-11.0.0_r48',
            'android-security-10.0.0_r75', 'android-8.1.0_r81', 'android-7.1.2_r39', 'android-6.0.1_r81',
            'android-5.1.1_r38', 'android-4.4.4_r2']
JAVAC = '/usr/lib/jvm/java-8-openjdk/bin/javac'
ROOTS = ['src/api-impl', 'src/test-runner', 'src/ghax', 'src/gstub']
SOURCES = [f'{part}/{sub}' for part in ('core', 'graphics', 'media', 'opengl', 'location', 'telephony', 'wifi', 'drm',
           'sax', 'keystore', 'test-runner', 'test-base', 'test-mock') for sub in ('java', 'src')]
ERROR = re.compile(r'^(/\S+\.java):(\d+): error: (.*)$')
COLUMNS = ['path', 'kind', 'tag', 'aosp', 'dropped', 'why']
MODULES = 'modules-utils-android-17.0.0_r2'


def tail(path):
    return next((path[len(r) + 1:] for r in ROOTS if path.startswith(r + '/')), None)


def index(release):
    """a/b/C.java -> its path in the release"""
    out = {}
    for folder, dirs, files in os.walk(AOSP / release):
        dirs[:] = [d for d in dirs if d not in ('.git', 'tests', 'res')]
        for name in files:
            if name.endswith('.java'):
                full = Path(folder, name)
                m = re.search(r'^package\s+([\w.]+)\s*;', full.read_text(errors='replace'), re.M)
                key = f'{m[1].replace(".", "/")}/{name}' if m else name
                rel = full.relative_to(AOSP / release).as_posix()
                if key not in out or len(rel) < len(out[key]):
                    out[key] = rel
    return out


def code(text):
    return re.sub(r'/\*.*?\*/|//[^\n]*', '', text, flags=re.S)


def lacking(text, key, files, modules):
    """The AOSP files that the source text of class file key names and our tree lacks: {key: (folder, path there)}"""
    text, out = code(text), {}
    for name in re.findall(r'^\s*import\s+(?:static\s+)?([\w.]+)', text, re.M):
        parts = name.split('.')
        keys = ('/'.join(parts[:i]) + '.java' for i in range(2, len(parts) + 1))
        out |= {k: None for k in keys if k in files or k in modules}
    folder = os.path.dirname(key)
    out |= {k: None for w in set(re.findall(r'\b[A-Z]\w+', text)) if (k := f'{folder}/{w}.java') in files or k in modules}
    # a release's own annotations are older than the modules' ones
    return {k: (MODULES, modules[k]) if k in modules and ('/annotation' in k or k not in files) else (None, files[k])
            for k in out if not any((ATL / root / k).exists() for root in ROOTS)}


def origin(folder):
    """(what names the project before a path, the tag) of a folder of out/aosp"""
    return ("frameworks/libs/modules-utils's ", RELEASES[0]) if folder == MODULES else ('', folder)


def marked(text, aosp, release):
    """AOSP's text with the line that names its origin in the license comment; None without that comment."""
    m = re.match(r'\s*/\*.*?\n([ *]*?)\*/', text, re.S)
    if not m or 'Apache License' not in m[0]:
        return None
    star = '**' if '\n** ' in m[0] else ' *'
    at = m.start(1)
    project, tag = origin(release)
    return f'{text[:at]}{star}\n{star} From {project}{aosp} at {tag}, unmodified.\n{text[at:]}'


class Tree:
    """Copies of the Java source roots that the trials write to."""

    def __init__(self, work):
        self.work = Path(work)
        for root in ROOTS:
            shutil.copytree(ATL / root, self.work / root)

    def put(self, path, text):
        (self.work / path).parent.mkdir(parents=True, exist_ok=True)
        (self.work / path).write_text(text)

    def reset(self, path):
        if (ATL / path).exists():
            shutil.copyfile(ATL / path, self.work / path)
        else:
            (self.work / path).unlink()

    def compile(self, only=None, against=None):
        """(classes or None, {path: [message, ...]}) of the whole tree, or of the files only over a folder of classes."""
        out, empty = self.work / 'classes', self.work / 'empty'
        shutil.rmtree(out, ignore_errors=True)
        out.mkdir()
        empty.mkdir(exist_ok=True)
        sources = [str(self.work / p) for p in only] if only else [
            str(p) for root in ROOTS for p in sorted((self.work / root).rglob('*.java'))]
        listing = self.work / 'sources'
        listing.write_text('\n'.join(sources))
        done = subprocess.run([JAVAC, '-J-XX:TieredStopAtLevel=1', '-J-XX:+UseSerialGC',
                               '-source', '8', '-target', '8', '-encoding', 'UTF-8', '-g', '-nowarn',
                               '-Xmaxerrs', '100000', '-XDshouldStopPolicyIfError=FLOW', '-proc:none',
                               '-bootclasspath', ':'.join(map(str, BOOT)), '-extdirs', '',
                               '-classpath', str(against or empty), '-sourcepath', str(empty), '-d', str(out),
                               f'@{listing}'],
                              capture_output=True, text=True, env=os.environ | {'LC_ALL': 'C.UTF-8'})
        if done.returncode == 0:
            return {c.name: c for c in map(cf.parse, (p.read_bytes() for p in out.rglob('*.class')))}, {}
        errors, last = defaultdict(list), None
        for line in done.stderr.splitlines():
            m = ERROR.match(line)
            if m:
                last = errors[Path(m[1]).relative_to(self.work).as_posix()]
                last.append(m[3])
            elif last and re.match(r'\s+(symbol|location):', line):
                last[-1] += ' ' + ' '.join(line.split())
        if not errors:
            raise SystemExit(f'javac failed without an error line:\n{done.stderr[-2000:]}')
        return None, errors


def native_names():
    out = set()
    for path in (ATL / 'src').rglob('*'):
        if path.suffix in ('.c', '.m', '.cpp'):
            # an overloaded native's name ends with its parameters after two underscores
            out |= {n for m in re.findall(r'\bJava_\w+', path.read_text(errors='replace')) for n in (m, m.split('__')[0])}
    return out


def symbol(cls, name):
    return 'Java_' + ''.join(ch if ch.isalnum() and ch.isascii() else {'/': '_', '_': '_1'}.get(ch, f'_0{ord(ch):04x}')
                             for ch in f'{cls}/{name}')


def natives(classes, prefixes):
    out = defaultdict(set)
    for name, c in classes.items():
        prefix = name.split('$', 1)[0]
        if prefix in prefixes:
            out[prefix] |= {(name, m.name, m.desc) for m in c.methods if m.flags & cf.NATIVE}
    return out


def aosp_only_rule(row, path, texts):
    """Whether a difference takes nothing from an app: AOSP's class is final or abstract, or no release offers it."""
    name, kind, what = row[0].rsplit('/', 1)[-1], *row[1:]
    if kind in ('constant', 'throws') or what.endswith(('now final', 'now abstract')):
        return True
    if kind != 'member':
        return False
    member, desc = what.split(' ')
    simple = re.split(r'[$]', name)[-1]
    if member == '<init>':
        return desc == '()V' and not re.search(rf'\b(public|protected)\s+{simple}\s*\(\s*\)', texts[path])
    return not re.search(rf'\b{re.escape(member)}\b', texts[path])


def unfit(old, new, paths, defined, texts, dropped=None):
    """{path: why the new class can't stand in for the old one}. dropped, if given, gets {path: what may go}."""
    of = {tail(p)[:-len('.java')]: p for p in paths}
    rows = defaultdict(list)
    for r in apidiff.diff(old, new, lambda n: n.split('$', 1)[0] in of):
        path, text = of[r[0].split('$', 1)[0]], ' '.join((r[0].rsplit('/', 1)[-1], *r[1:]))
        if not aosp_only_rule(r, path, texts):
            rows[path].append(text)
        elif dropped is not None:
            dropped.setdefault(path, []).append(text)
    out = {p: 'members: ' + '; '.join(r) for p, r in rows.items()}
    before, after = natives(old, of), natives(new, of)
    for prefix, p in of.items():
        lost, added = before[prefix] - after[prefix], after[prefix] - before[prefix]
        missing = sorted(n for c, n, _ in added if symbol(c, n) not in defined)
        if p not in out and lost:
            out[p] = 'drops natives: ' + ' '.join(sorted(n for _, n, _ in lost))
        elif p not in out and missing:
            out[p] = 'undefined natives: ' + ' '.join(missing)
    return out


def blamed(errors, trial):
    """The files of the trial to take out: the ones that don't compile, else the ones other files' errors name."""
    own = {p: '; '.join(dict.fromkeys(errors[p]))[:600] for p in errors if p in trial}
    if own:
        return own
    out = {}
    for path, messages in errors.items():
        text = ' '.join(messages)
        words = set(re.findall(r'\w+', text))
        near = set(re.findall(r'\w+', (ATL / path).read_text(errors='replace'))) if (ATL / path).exists() else set()
        able = [p for p in trial if '/annotation' not in p]
        named = [p for p in able if Path(p).stem in words] or [p for p in able if Path(p).stem in near]
        for p in named:
            out.setdefault(p, f'breaks {path}: {messages[0][:200]}')
    return out or {p: 'breaks ' + ' '.join(errors) for p in trial}


def settle(tree, trial, world, against=None):
    """Takes files out of the trial until the rest compiles and fits. -> {path: why it was taken out}
    With against, only the trial's own files are compiled, over those classes."""
    old, defined, texts = world
    out = {}
    while trial:
        classes, errors = tree.compile(list(trial) if against else None, against)
        bad = blamed(errors, trial) if errors else unfit(old, old | classes, trial, defined, texts)
        if not bad:
            break
        for path, why in bad.items():
            del trial[path]
            out[path] = why
            tree.reset(path)
    return out


def reached(paths, trial):
    """The files of the trial that the given ones name, directly or not, with themselves."""
    seen, queue = set(), list(paths)
    while queue:
        p = queue.pop()
        if p not in seen:
            seen.add(p)
            queue += [q for q in trial[p][3] if q in trial]
    return seen


def alone(release, targets, world, base, work):
    """What fits when nothing but the release's own files is new, and why the rest doesn't.
    The trial: {path: (folder, path there, text, the added files it names)}"""
    files, modules, trial, reasons = index(release), index(MODULES), {}, {}
    side = Tree(Path(work, release))

    def add(path, folder, aosp, chase):
        text = marked((AOSP / folder / aosp).read_text(errors='replace'), aosp, folder)
        if text is None:
            reasons[path] = 'no license comment to mark'
            return
        wants = {}
        for key, (where, there) in lacking(text, tail(path), files, modules).items():
            root = 'src/test-runner' if there.startswith('test-') else 'src/api-impl'
            wants[f'{root}/{key}'] = (where or release, there)
        trial[path] = (folder, aosp, text, list(wants))
        side.put(path, text)
        for helper, (where, there) in wants.items():
            if (chase or '/annotation' in helper) and helper not in trial and helper not in reasons:
                add(helper, where, there, False)

    for p in targets:
        if tail(p) in files:
            add(p, release, files[tail(p)], True)
    return trial, reasons | settle(side, trial, world, base)


def plan(targets, say=print):
    old = {n: c for jar in JARS.values() for n, c in cf.read_jar(jar).items()}
    texts = {p: '\n'.join(code(f.read_text(errors='replace')) for r in RELEASES for root in SOURCES
                          if (f := AOSP / r / root / tail(p)).exists()) for p in targets}
    texts = defaultdict(str, texts)
    world = old, native_names(), texts
    chosen, why, dropped = {}, defaultdict(dict), {}
    with (tempfile.TemporaryDirectory(prefix='aosp-swap-') as work,
          ProcessPoolExecutor(len(RELEASES), get_context('fork')) as pool):
        tree = Tree(Path(work, 'tree'))
        _, errors = tree.compile()
        if errors:
            raise SystemExit(f'the tree does not compile unchanged: {dict(errors)}')
        base = Path(work, 'base')
        (tree.work / 'classes').rename(base)
        for release, (found, reasons) in zip(RELEASES, pool.map(alone, RELEASES, *map(
                repeat, (targets, world, base, work)))):
            for p, reason in reasons.items():
                why[p][release] = reason
            left = [p for p in targets if p in found and p not in chosen]
            trial = {p: found[p] for p in reached(left, found) if p not in chosen}
            for p, (_, _, text, _) in trial.items():
                tree.put(p, text)
            for p, reason in settle(tree, trial, world).items():
                why[p][release] = reason
            chosen.update(trial)
            say(f'{release}: {sum(p in trial for p in left)} fit, {sum(p not in trial for p in left)} break others')
        needed = reached([p for p in targets if p in chosen], chosen)
        for p in [p for p in chosen if p not in needed]:
            tree.reset(p)
            del chosen[p]
        final, errors = tree.compile()
        left = errors or unfit(old, final, chosen, world[1], texts, dropped)
        if left:
            raise SystemExit(f'the final set does not fit: {dict(left)}')
    return chosen, why, dropped


def read_plan(path):
    with open(path) as f:
        return list(csv.DictReader(f, delimiter='\t', quoting=csv.QUOTE_NONE))


def rows(table):
    """licensing/AOSP.md rows: one per folder and release. Paths are relative to src/api-impl/android/."""
    groups = defaultdict(list)
    for r in table:
        here = os.path.relpath(os.path.dirname(r['path']), 'src/api-impl/android')
        groups[here, os.path.dirname(r['aosp']), r['tag']].append(Path(r['path']).stem)
    for (here, there, folder), names in sorted(groups.items()):
        project, tag = origin(folder)
        what = f"`platform/{project[:-3]}`'s " if project else ''
        if len(names) == 1:
            yield f'| `{here}/{names[0]}.java` | {what}`{there}/{names[0]}.java` at `{tag}` | the whole file |'
        else:
            stems = ', '.join(f'`{n}`' for n in sorted(names))
            yield f'| `{here}/` {stems} | the same files in {what}`{there}/` at `{tag}` | the whole files |'


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='verb', required=True)
    for verb in ('plan', 'apply', 'undo', 'rows'):
        p = sub.add_parser(verb)
        p.add_argument('--only', default='', metavar='REGEX')
        if verb == 'plan':
            p.add_argument('--not', dest='skip', nargs='*', default=[], metavar='PATH')
            p.add_argument('--out', required=True)
        else:
            p.add_argument('plan')
    a = ap.parse_args()
    if a.verb == 'plan':
        targets = [p for files in lanes().values() for p in files
                   if p.endswith('.java') and tail(p) and re.search(a.only, p) and p not in a.skip]
        chosen, why, dropped = plan(targets, lambda *x: print(*x, flush=True))
        with open(a.out, 'w') as f:
            print(*COLUMNS, sep='\t', file=f)
            for path in [*targets, *sorted(set(chosen) - set(targets))]:
                reasons = ' || '.join(f'{r}: {w}' for r, w in why[path].items()).replace('\t', ' ')
                print(path, 'swap' if path in targets else 'helper', *chosen.get(path, ('', ''))[:2],
                      '; '.join(dropped.get(path, [])), reasons, sep='\t', file=f)
        print(f'{sum(p in chosen for p in targets)} of {len(targets)} files, {len(set(chosen) - set(targets))} helpers')
        return
    table = [r for r in read_plan(a.plan) if r['tag'] and re.search(a.only, r['path'])]
    if a.verb == 'rows':
        print('\n'.join(rows(table)))
        return
    for r in table:
        path = ATL / r['path']
        if a.verb == 'apply':
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(marked((AOSP / r['tag'] / r['aosp']).read_text(), r['aosp'], r['tag']))
        elif r['kind'] == 'swap':
            old = subprocess.run(['git', '-C', str(ATL), 'show', f'HEAD:{r["path"]}'], capture_output=True, check=True)
            path.write_bytes(old.stdout)
        print(r['path'])


if __name__ == '__main__':
    sys.exit(main())
