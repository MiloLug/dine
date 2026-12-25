#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""A fact sheet of one lane for its spec writer: AOSP's counterparts, members other files use, natives, JNI
calls, builds, tests and tickets by name match. Dirty side.

facts.py LANE    writes out/cleanroom/<run>/facts/LANE.md and prints its path. Only lanes of dine-atl; needs the
                 three ATL builds and their class files.
"""
import argparse
import json, os, re, sys
from collections import defaultdict
from multiprocessing import get_context
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import classfile as cf
import skeleton as sk
import lanetable
from lanetable import ATL, AOSP, REAL as R
world, by_file, lane_of = None, defaultdict(list), {}

def mark(f):
    return f'{f} ({lane_of[f]})' if f in lane_of else f
def short(f):
    return mark(re.sub(r'^src/api-impl/', '', f)) if f not in lane_of else f"{re.sub(r'^src/api-impl/', '', f)} ({lane_of[f]})"

uses = defaultdict(lambda: defaultdict(set))   # target file -> member -> user files
types = defaultdict(set)
RELS, ctext, cwords, builds, jni, tests, tickets = [], {}, {}, defaultdict(set), defaultdict(list), {}, []
symdef = defaultdict(list)

def mangle(t):
    return ''.join(ch if ch.isalnum() else {'/': '_', '_': '_1', ';': '_2', '[': '_3'}.get(ch, f'_0{ord(ch):04x}') for ch in t)

def index(rel):
    java, native = {}, defaultdict(list)
    for folder, dirs, files in os.walk(AOSP / rel):
        dirs[:] = [d for d in dirs if d not in ('.git', 'res')]
        for f in files:
            p = os.path.relpath(os.path.join(folder, f), AOSP / rel)
            if f.endswith('.java') and '/tests/' not in p:
                m = re.search(r'(?:^|/)(?:java|src|javax?)/((?:android|com|java|javax|dalvik|libcore|org)/.*)$', p)
                if m: java.setdefault(m[1], p)
            elif f.endswith(('.cpp', '.c', '.h', '.cc')) and '/tests/' not in p:
                native[Path(f).stem.lower()].append(p)
    return rel, java, dict(native)

def load():
    """What every section reads."""
    global world
    world = sk.World([])
    for n, f in world.files.items():
        by_file[f].append(n)
    RELS.extend(d.name for d in AOSP.iterdir())
    for n, c in world.classes.items():
        me = world.files[n]
        for cls, name, desc in c.refs:
            owner = world.declaring(cls, name, desc)
            if owner in world.files and world.files[owner] != me:
                uses[world.files[owner]][f"{owner.rsplit('/',1)[-1]}.{name}{desc.split(')')[0]+')' if '(' in desc else ''}"].add(me)
        for p in world.ancestors(n):
            if p in world.files and world.files[p] != me:
                for m in c.methods:
                    if (m.name, m.desc) in world.names[p] and m.name[0] != '<' and not m.flags & cf.SYNTHETIC:
                        uses[world.files[p]][f"override {p.rsplit('/',1)[-1]}.{m.name}{m.desc.split(')')[0]})"].add(me)
    for n, c in world.classes.items():
        for t in c.types:
            if t in world.files and world.files[t] != world.files[n]:
                types[world.files[t]].add(world.files[n])

    for root in ('src', 'tests'):
        for p in (ATL / root).rglob('*'):
            if p.suffix in ('.c', '.h', '.m', '.mm', '.cpp', '.build', '.list') and 'generated_headers' not in p.parts and p.is_file():
                ctext[p.relative_to(ATL).as_posix()] = p.read_text(errors='replace')
    for root in ('native', 'apps', 'tools', 'tests'):
        for p in (R / root).rglob('*'):
            if p.suffix in ('.c', '.h', '.m', '.mm', '.cpp', '.swift', '.py', '.sh', '.modulemap') and '.build' not in p.parts and p.is_file():
                ctext['//' + p.relative_to(R).as_posix()] = p.read_text(errors='replace')
    cwords.update({f: set(re.findall(r'\w+', t)) for f, t in ctext.items()})
    for f, t in ctext.items():
        if f.endswith(('.c', '.m', '.cpp')):
            for s in re.findall(r'\bJava_\w+', t):
                if f not in symdef[s]: symdef[s].append(f)

    for name, d in (('gtk', 'linux/build/dine-atl'), ('headless', 'linux/build/dine-atl-headless'), ('ios', 'ios/build/dine-atl')):
        for e in json.load(open(R / f'out/{d}/compile_commands.json')):
            p = os.path.realpath(os.path.join(e['directory'], e['file']))
            if p.startswith(str(ATL)): builds[os.path.relpath(p, ATL)].add(name)

    owner = None
    for line in ctext['src/jni_calls/jni_calls.list'].splitlines():
        l = line.split('#')[0].rstrip()
        if not l: continue
        if not l[0].isspace(): owner = l.split()[0]
        else: jni[owner].append(l.strip())

    for base in (ATL / 'tests', R / 'tests'):
        for p in base.rglob('*'):
            if p.is_file() and p.suffix in ('.java', '.c', '.py', '.xml', '.m', '.txt', '.json', '.md') and '__pycache__' not in p.parts:
                tests[os.path.relpath(p, R)] = set(re.findall(r'\w+(?:\.\w+)*|\w+', t := p.read_text(errors='replace'))) | set(re.findall(r'\w+', t))
    for note in ('bug-tracker', 'general-todo'):
        for part in re.split(r'^(?=### )', (R / f'notes/{note}.md').read_text(), flags=re.M)[1:]:
            head, _, body = part.partition('\n')
            title = re.search(r'\*\*(.+?)\*\*', body, re.S)
            tickets.append((f':={note}::{head[4:].split()[0].rstrip(".:")}=:', ' '.join((title[1] if title else body[:120]).split()), part))


COMMON = {'View','Context','Activity','Log','Process','Window','Resources','Bitmap','Canvas','Color','Paint','Intent','Service','Handler','Message','Looper','Dialog','Region','Path','Matrix','Shader','Configuration','Button','Menu','Settings','Movie','Xml','Base64','Camera','Network','Uri','Location','Display','Surface','Animation','Animator','Editable','Layout','Selection','Scroller','Switch','Toast','Filter','Adapter','Cursor','defines','util','media','input','sensor','trace','bitmap','configuration','egl'}
def cites(text, target, stem):
    name = Path(target).name
    if re.search(rf'(?<![\w]){re.escape(name)}(?!\w)', text) or re.sub(r'^src/(api-impl|api-impl-jni)/', '', target) in text: return True
    if re.fullmatch(r'[a-z]+', stem): return False
    if stem in COMMON:
        return bool(re.search(rf'`{stem}(?:[.#(`]|\b\.)', text)) if stem[0].isupper() else False
    return bool(re.search(rf'(?<!\w){re.escape(stem)}(?!\w)', text))

def java_section(t, idx):
    out, names = [], sorted(by_file[t])
    key = re.sub(r'^src/[^/]+/', '', t)
    where = [r for r in RELS if key in idx[r][0]]
    out.append('- AOSP java: ' + (', '.join(f'{r}:{idx[r][0][key]}' for r in sorted(where)) or 'none'))
    outside = {m: us for m, us in uses[t].items()}
    if outside:
        out.append('- Members used by other files (lane in brackets; calls and overrides, from class files):')
        for m, us in sorted(outside.items(), key=lambda kv: (kv[0].startswith('override'), kv[0])):
            us = sorted(us); out.append(f'  - `{m}`: ' + ', '.join(short(u) for u in us[:6]) + (f' and {len(us)-6} more' if len(us) > 6 else ''))
    only = sorted(types[t] - {u for us in outside.values() for u in us})
    if only: out.append(f'- Named as a type only by {len(only)}: ' + ', '.join(short(u) for u in only[:8]) + (' ...' if len(only) > 8 else ''))
    j = []
    for n in names:
        dotted = n.replace('/', '.')
        for e in jni.get(dotted, ()): j.append((dotted, e))
    if j:
        out.append('- jni_calls.list entries:')
        for d, e in j:
            mem = re.split(r'[\s(]', e.split(None, 1)[1] if e.startswith('field') else e)[0]
            simple = d.rsplit('.', 1)[-1].replace('$', '_')
            rx = re.compile(rf'\bjc_\w*{re.escape(simple)}\w*_(?:get_|set_)?{re.escape(mem)}\w*')
            fs = [mark(f) for f, tx in ctext.items() if rx.search(tx)]
            out.append(f'  - {d} `{e}`: ' + (', '.join(sorted(fs)) or 'no caller matched, check'))
    nat = []
    for n in names:
        for m in world.classes[n].methods:
            if m.flags & cf.NATIVE:
                s = f'Java_{mangle(n)}_{mangle(m.name)}'
                fs = symdef.get(s) or symdef.get(f"{s}__{mangle(m.desc[1:].split(')')[0])}") or []
                nat.append((f"{n.rsplit('/',1)[-1]}.{m.name}", tuple(sorted(f'{mark(f)} [{"+".join(sorted(builds[f])) or "not in compile_commands"}]' for f in fs)) or ('NOT DEFINED IN C',)))
    if nat:
        g = defaultdict(list)
        for a, b in nat: g[b].append(a)
        out.append('- Natives:')
        out += [f'  - {len(v)} in {", ".join(k)}: ' + ', '.join(v[:40]) + (' ...' if len(v) > 40 else '') for k, v in g.items()]
    return out, Path(t).stem

def c_section(t, idx):
    out = []
    stem = Path(t).stem.lower(); text = ctext.get(t, (ATL / t).read_text(errors='replace'))
    hits = [f'{r}:{p}' for r in sorted(RELS) for p in idx[r][1].get(stem, [])[:3]]
    out.append('- AOSP native file of the same name: ' + (', '.join(hits[:14]) or 'none; look for the JNI name in core/jni and native/android'))
    out.append('- Compiled in: ' + ('+'.join(sorted(builds[t])) or 'n/a'))
    syms = sorted(set(re.findall(r'\bJava_\w+', text)))
    if syms: out.append(f'- JNI symbols ({len(syms)}): ' + ', '.join(syms[:60]) + (' ...' if len(syms) > 60 else ''))
    if t.endswith('.h'):
        inc = [mark(f) for f, tx in ctext.items() if re.search(rf'#\s*(?:include|import)\s*["<](?:[\w./]*/)?{re.escape(Path(t).name)}[">]', tx)]
        out.append(f'- Included by {len(inc)}: ' + ', '.join(sorted(inc)[:40]))
        names = set()
        for ch in sk.chunks(text): names |= {re.sub(r'\\(.)', r'\1', n) for n in sk.declared(ch)}
    else:
        body = sk.uncomment(text)
        names = set(re.findall(r'^(?!static\b|typedef\b|return\b|else\b)[A-Za-z_][\w \t*]*?\b(\w+)\s*\([^;{}]*\)\s*\{', body, re.M))
        names |= set(re.findall(r'^(?!static\b|extern\b|typedef\b|return\b)[A-Za-z_][\w \t*]*?\b(\w+)\s*(?:\[[^\]]*\])?\s*(?:=[^=]|;)', body, re.M))
    names = {n for n in names if re.fullmatch(r'\w+', n) and not n.startswith('Java_')}
    if names:
        out.append('- External names and the files that use them:')
        for n in sorted(names):
            fs = [mark(f) for f, w in cwords.items() if f != t and n in w and not (t.endswith('.h') and f == t[:-2] + '.c')]
            out.append(f'  - `{n}`: ' + (', '.join(sorted(fs)[:7]) + (f' and {len(fs)-7} more' if len(fs) > 7 else '') or 'no other file'))
    return out, Path(t).stem

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('lane')
    lane = ap.parse_args(argv).lane
    targets = lanetable.lane_targets(lane)
    if lanetable.lane_rel(lane) != 'dine-atl':
        raise SystemExit(f'{lane}: fact sheets are made for lanes of dine-atl only')
    for name, files in lanetable.lanes().items():
        if lanetable.lane_rel(name) == 'dine-atl':
            lane_of.update({p: name for p in files})
    load()
    with get_context('fork').Pool(13) as pool:
        idx = {r: (j, n) for r, j, n in pool.map(index, RELS)}
    OUT = R / 'out/cleanroom' / lanetable.run_dir().name / 'facts'
    OUT.mkdir(parents=True, exist_ok=True)
    doc, tick = [f'# Facts of lane {lane}, made by a script', ''], defaultdict(list)
    for t in targets:
        src = t.endswith(('.c', '.h', '.m'))
        lines, stem = java_section(t, idx) if by_file.get(t) else c_section(t, idx) if src else ([], Path(t).stem)
        tw = [f for f, w in tests.items() if stem in w and not (stem in COMMON and stem[0].islower())]
        g = defaultdict(list)
        for f in tw: g[str(Path(f).parent)].append(Path(f).name)
        if tw: lines.append(f'- Named in tests ({len(tw)} files): ' + '; '.join(f'{d}: {", ".join(sorted(v)[:8])}{" ..." if len(v) > 8 else ""}' for d, v in sorted(g.items())))
        mine = [k for k, title, part in tickets if cites(part, t, stem)]
        for k in mine: tick[k].append(Path(t).name)
        if mine: lines.append('- Tickets that may cite it: ' + ' '.join(mine))
        doc += [f'## `{t}`', *lines, '']
    doc += ['# Tickets', '']
    titles = {k: ti for k, ti, _ in tickets}
    doc += [f'- {k} {titles[k][:220]} | {", ".join(sorted(set(v))[:8])}' for k, v in tick.items()]
    (OUT / f'{lane}.md').write_text('\n'.join(doc) + '\n')
    print(OUT / f'{lane}.md', len(targets), 'files', sum(map(len, doc)), 'chars', len(tick), 'tickets')


if __name__ == '__main__':
    sys.exit(main())
