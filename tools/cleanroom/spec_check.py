#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Checks of the lane specs: old lines, private names, 6 words in a row of an old comment or string, unknown
tickets and files, files the spec doesn't name. Dirty side.

spec_check.py [LANE...]    by default every lane that has a spec; each is checked against the old lines and names
                           of ALL lanes. Exit 1 on a finding.
The old lines, names and wording are made once per list of lanes and files, under out/cleanroom/<run>/: delete
spec_check-*.pickle there to make them again.
"""
import argparse
import hashlib
import json
import os
import pickle
import re
import sys
from multiprocessing import get_context
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fingerprints as fp  # noqa: E402
import lanetable  # noqa: E402
import private_names  # noqa: E402
from cleanroom import variants  # noqa: E402
from lanetable import AOSP, ATL, REAL  # noqa: E402

N = 6
RELEASES = ('android-17.0.0_r2', 'android-security-10.0.0_r75', 'android-7.1.2_r39', 'android-4.4.4_r2')
AOSP_DIRS = ('core/java', 'core/jni', 'graphics/java', 'media/java', 'opengl/java', 'native', 'location/java')
PROSE = re.compile(r'/\*.*?\*/|(?:^[^\S\n]*//[^\n]*\n)+|//[^\n]*|"(?:\\.|[^"\\\n])*"', re.S | re.M)
WANT = set()  # shared with the forked workers


def words_of(t):
    return re.findall(r'[a-z0-9_]+', t.lower())


def grams(t):
    w = words_of(t)
    return {' '.join(w[i:i + N]) for i in range(len(w) - N + 1)}


def prose(t):
    return [' '.join(re.sub(r'^\s*(?:\*|//+)', ' ', x, flags=re.M).split()) for x in PROSE.findall(t)]


def _others(files):
    out = set()
    for q in files:
        if not os.path.exists(q):
            continue
        tx = Path(q).read_text(errors='replace')
        out |= grams(tx if q.endswith('.md') else ' '.join(prose(tx))) & WANT
    return out


def old_lines_and_names(table):
    repos = {}
    for lane, files in table.items():
        repos.setdefault(lanetable.lane_repo(lane), []).extend(files)
    # a lane without files still has the range's lines
    if any(not files for files in table.values()):
        repos.setdefault(ATL, [])
    old = set()
    for repo, files in repos.items():
        old |= set().union(*fp.lane_lines(files, repo))
    names = {lane: set(private_names.names(lane, own_spec=False)) if files else set() for lane, files in table.items()}
    return old, names


def wording(table):
    """lane -> runs of words of its old comments and strings that no other file has"""
    targets = {str(lanetable.lane_repo(lane) / t) for lane, files in table.items() for t in files}
    found = {lane: set().union(*(grams(x) for t in files
                                 for x in prose((lanetable.lane_repo(lane) / t).read_text(errors='replace'))))
             for lane, files in table.items()}
    WANT.update(*found.values())
    bases = [ATL / 'src', ATL / 'tests', ATL / 'doc', REAL / 'notes', REAL / 'native', REAL / 'apps', REAL / 'docs']
    bases += [AOSP / v / d for v in RELEASES for d in AOSP_DIRS]
    files = []
    for base in bases:
        for folder, dirs, names in os.walk(base):
            dirs[:] = [d for d in dirs if d not in ('.git', '.build', 'rewrite')]
            files += [f for n in names if n.endswith(('.java', '.c', '.h', '.m', '.md', '.cpp', '.swift'))
                      and (f := os.path.join(folder, n)) not in targets]
    with get_context('fork').Pool(8) as pool:
        other = set().union(*pool.imap_unordered(_others, [files[k::64] for k in range(64)]))
    return {lane: g - other for lane, g in found.items()}


def cached(name, make, table):
    key = json.dumps([lanetable.upstream_range(), sorted((lanetable.lane_rel(x), x, sorted(f)) for x, f in table.items())])
    folder = REAL / 'out/cleanroom' / lanetable.run_dir().name
    path = folder / f'spec_check-{name}-{hashlib.sha256(key.encode()).hexdigest()[:12]}.pickle'
    if path.is_file():
        return pickle.loads(path.read_bytes())
    value = make(table)
    folder.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(f'.tmp{os.getpid()}')
    tmp.write_bytes(pickle.dumps(value))
    tmp.replace(path)
    return value


def headings(*notes):
    text = ''.join((REAL / 'notes' / f'{n}.md').read_text() for n in notes)
    return set(re.findall(r'^#{2,5} ((?:ART|ATL|DINE|TOOL)-\d+)', text, re.M))


def check(want):
    table = lanetable.lanes()
    want = want or [x for x in table if lanetable.spec(x).is_file()]
    for lane in want:
        if lane not in table or not lanetable.spec(lane).is_file():
            raise SystemExit(f'no spec {lanetable.spec(lane)} of a lane of the run')
    old, names = cached('old', old_lines_and_names, table)
    plain = max((s for s in old if re.fullmatch(r'[\w ().,=;]*[\w).=;]', s)), key=len, default='')
    if old and not variants(f'- `{plain}`') & old:
        raise SystemExit('positive control failed: an old line in a text is not found')
    shingles = cached('wording', wording, table)
    every_word = set().union(*shingles.values())
    ids, todo = headings('bug-tracker'), headings('general-todo')
    done = headings('done/bug-tracker', 'done/general-todo')
    every_name = set().union(*names.values())
    bad = 0
    for lane in want:
        text = lanetable.spec(lane).read_text()
        out = []
        for i, line in enumerate(text.splitlines(), 1):
            if variants(line) & old:
                out.append(f'{i}: OLD LINE')
            if '\u2014' in line or '\u2013' in line:
                out.append(f'{i}: long dash')
            if len(line) > 120 and not line.startswith('|'):
                out.append(f'{i}: {len(line)} columns')
            for ns, t in re.findall(r':=([\w-]+)::([\w-]+)=:', line):
                if ns in ('bug-tracker', 'general-todo') and t not in (ids if ns == 'bug-tracker' else todo):
                    why = 'is done' if t in done else 'wrong namespace' if t in ids | todo else 'unknown'
                    out.append(f'{i}: {ns}::{t} {why}')
            if re.search(r'(?<![:\w-])(?:ART|ATL|DINE|TOOL)-\d+(?!=)', line):
                out.append(f'{i}: bare ticket id')
            for m in re.findall(r'\.(?:java|c|h|m|py):\d+', line):
                out.append(f'{i}: line number {m}')
        flat = [(w, i) for i, line in enumerate(text.splitlines(), 1) for w in words_of(line)]
        hit = [i for i in range(len(flat) - N + 1) if ' '.join(w for w, _ in flat[i:i + N]) in every_word]
        for i in hit:
            if i - 1 not in hit:
                out.append(f'{flat[i][1]}: wording of an old comment or string: "{" ".join(w for w, _ in flat[i:i + N])}"')
        words = set(re.findall(r'\w+', text))
        mine = names[lane]
        if words & mine:
            out.append('own private names: ' + ' '.join(sorted(words & mine)))
        if words & (every_name - mine):
            out.append('other lanes\' private names: ' + ' '.join(sorted(words & (every_name - mine))))
        miss = [t for t in table[lane] if t not in text]
        if miss:
            out.append(f'{len(miss)} files not named by full path: ' + ' '.join(miss))
        roots = (REAL, ATL, lanetable.lane_repo(lane))
        for p in sorted(set(re.findall(r'`((?:dine-atl/)?(?:src|tests|doc|tools|notes|native|apps|docs)/[\w./-]+\.\w+)`', text))):
            if not any((b / p).exists() for b in roots):
                out.append(f'no such file: {p}')
        print(f'{lane}: {len(text.splitlines())} lines, {len(text.split())} words, {len(out)} findings',
              *('  ' + o for o in out), sep='\n')
        bad |= bool(out)
    return int(bad)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('lane', nargs='*')
    return check(ap.parse_args(argv).lane)


if __name__ == '__main__':
    sys.exit(main())
