#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Compares a lane's new files with every upstream line and sorts the lines they share. Dirty side.

similarity.py --lane LANE [FILE...]    FILEs are paths of the lane's repo, read in its room; by default every
                                       file the room changed or added, in any repo
The upstream lines of a dine-atl or dine file are those of dine-atl's tree at the commit the room started from
that a commit by somebody else added (every line `git blame` gives to others is one), and those the run's range
adds. Those of a dine-art file are what a commit by somebody else ever added to the lane's files (for a lane of
another repo, to the files compared), and libandroidfw's other files count as AOSP. A shared line counts from 30
characters on, or from 12 when it is in the old version of the same file. Classes, the first that fits:
  generated    the file is made by a tool
  aosp         an AOSP file has the line, annotations and `final` aside
  declaration  a declaration, an import or an include
  spec         the lane's spec names what the line declares or calls
  ours         a commit of ours added the line too
  other
aosp, spec and declaration are accepted; the user decides on ours and other. Exit 1 when there are any.
"""
import argparse
import collections
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lanes  # noqa: E402
import lanetable  # noqa: E402
import place  # noqa: E402
from cleanroom import FP_MIN, HIDDEN_MIN, norm  # noqa: E402
from fingerprints import TEXT, file_lines, git, in_aosp, is_decl  # noqa: E402
from lanetable import AOSP, ART, ATL, AUTHOR, REAL, upstream_range  # noqa: E402
from room import extract  # noqa: E402

CACHE = REAL / 'out/cleanroom/similarity'
ANNOTATION = re.compile(r'@\w+(?:\.\w+)*(?:\([^)]*\))?\s*')
KEYWORDS = set('public protected private static final abstract native void int long boolean float double char byte short '
               'return new if else this super null true false class for while const struct extern include define '
               'switch case sizeof throw'.split())
ASK = ('ours', 'other')


def loose(line):
    return norm(re.sub(r'\bfinal\s+', '', ANNOTATION.sub('', line)))


def _added(rev, repo, files=()):
    """(lines that commits by others add, lines that ours add) in rev's history of files, by default all."""
    up, own = set(), set()
    out = up
    with subprocess.Popen(['git', '-C', str(repo), 'log', '-p', '--no-color', '--no-ext-diff', '--no-renames', '-U0',
                             '--format=%x00%an', rev, '--', *files], stdout=subprocess.PIPE, text=True, errors='replace') as proc:
        for line in proc.stdout:
            if line.startswith('\0'):
                out = own if line[1:].strip() == AUTHOR else up
            elif line.startswith('+') and not line.startswith('+++ '):
                s = norm(line[1:])
                if len(s) >= HIDDEN_MIN:
                    out.add(s)
    if proc.returncode:
        raise SystemExit(f'git log {rev} failed')
    return up, own


def base_lines(rev):
    """(upstream lines, our lines) of dine-atl at rev; made once per commit."""
    sha = git(ATL, 'rev-parse', rev).strip()
    files = [CACHE / f'{sha}.{kind}' for kind in ('upstream', 'ours')]
    if not all(f.is_file() for f in files):
        with tempfile.TemporaryDirectory() as tree:
            extract(ATL, sha, Path(tree))
            now = set().union(*(file_lines(p, HIDDEN_MIN) for p in Path(tree).rglob('*') if p.suffix in TEXT))
        CACHE.mkdir(parents=True, exist_ok=True)
        for f, lines in zip(files, _added(sha, ATL)):
            f.write_text('\n'.join(sorted(lines & now)))
    up, own = (set(f.read_text().split('\n')) for f in files)
    rng = upstream_range()
    for line in git(ATL, 'diff', '-U0', '--no-color', '--no-ext-diff', *rng.split('..')).splitlines() if rng else ():
        if line.startswith('+') and not line.startswith('+++ ') and len(norm(line[1:])) >= HIDDEN_MIN:
            up.add(norm(line[1:]))
    return up, own


def declares(line):
    """A declaration that computes nothing: no bare call, and no initial value but one literal or name."""
    if not is_decl(line) or re.match(r'[\w.]+\s*\([^{]*$', line):
        return False
    _, equals, value = line.partition('=')
    return not equals or bool(re.fullmatch(r'\s*(?:-?[\w.]+|"[^"]*"|\'[^\']+\')\s*;\s*', value))


def in_spec(line, spec):
    """Every name of the line is in the spec, and every number but 0 and 1."""
    names = {n for n in re.findall(r'[A-Za-z_]\w*', re.sub(r'"[^"]*"', '', line)) if len(n) > 2} - KEYWORDS
    numbers = set(re.findall(r'\b\d\w*', line)) - {'0', '1'}
    return bool(names) and names | numbers <= set(re.findall(r'\w+', spec))


def classify(path, line, aosp, spec, ours):
    if '/generated_headers/' in path:
        return 'generated'
    if line in aosp or loose(line) in aosp:
        return 'aosp'
    if declares(line):
        return 'declaration'
    if in_spec(line, spec):
        return 'spec'
    return 'ours' if line in ours else 'other'


def commit(repo, rev):
    """rev, when repo has such a commit."""
    if subprocess.run(['git', '-C', str(repo), 'rev-parse', '-q', '--verify', f'{rev}^{{commit}}'],
                      capture_output=True).returncode:
        raise SystemExit(f'{rev} is no commit of {repo}')
    return rev


def compare(files, root, base, specs, aosp=AOSP, lane_files=()):
    """[(file, line number, class, line)]. files: [(repo folder, path)], read under root/folder; base: folder ->
    the commit the old version is of; lane_files: the lane's, when it is of dine-art."""
    repos = {'': REAL, 'dine-atl': ATL, 'dine-art': ART}
    art_files = list(lane_files) or [path for rel, path in files if rel == 'dine-art']
    upstream, hits, shown = {}, [], {}
    for rel, path in files:
        sha = commit(repos[rel], base[rel])
        kind = 'art' if rel == 'dine-art' else 'atl'
        if kind not in upstream:
            upstream[kind] = _added(sha, ART, art_files) if kind == 'art' else base_lines(commit(ATL, base['dine-atl']))
        up, ours = upstream[kind]
        old = subprocess.run(['git', '-C', str(repos[rel]), 'show', f'{sha}:{path}'], capture_output=True, text=True,
                             errors='replace').stdout
        old = {norm(s) for s in old.splitlines()}
        name = os.path.join(rel, path)
        shown[name] = kind
        for no, raw in enumerate((root / rel / path).read_text(errors='replace').splitlines(), 1):
            line = norm(raw)
            if len(line) >= HIDDEN_MIN and line in up and (len(line) >= FP_MIN or line in old):
                hits.append((name, no, line))
    wanted = {h[2] for h in hits} | {loose(h[2]) for h in hits}
    known = in_aosp(wanted, aosp) if wanted else set()
    art_known = set(known)
    if 'art' in upstream:
        for p in (ART / 'libandroidfw').rglob('*'):
            if p.suffix in ('.h', '.cpp') and str(p.relative_to(ART)) not in art_files:
                art_known |= wanted & file_lines(p, HIDDEN_MIN)
    spec = '\n'.join(Path(s).read_text() for s in specs)
    return [(name, no, classify(name, line, art_known if shown[name] == 'art' else known, spec,
                                upstream[shown[name]][1]), line) for name, no, line in hits]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--lane', required=True)
    ap.add_argument('files', nargs='*')
    a = ap.parse_args()
    info = lanes.read_state(a.lane)
    rel = info['repo']
    files = [(rel, f) for f in a.files] or [
        (repo, path) for repo in lanes.REPOS for status, path in place.changes(a.lane, repo)
        if status != 'D' and place.kind(status, path, repo, info['targets'], rel) in ('lane', 'new', 'edit')]
    spec = lanetable.spec(a.lane)
    rows = compare(files, lanes.paths(a.lane)[0], info['base'], [spec] if spec.is_file() else [],
                   lane_files=info['targets'] if rel == 'dine-art' else ())
    for repo, path in files:
        name = os.path.join(repo, path)
        counts = collections.Counter(kind for p, _, kind, _ in rows if p == name)
        print(f'{name}: {sum(counts.values())} shared' + ''.join(f', {k} {n}' for k, n in sorted(counts.items())))
    asked = [r for r in rows if r[2] in ASK]
    for path, no, kind, line in asked + [r for r in rows if r[2] in ('spec', 'declaration')]:
        print(f'  {kind}\t{path}:{no}\t{line[:160]}')
    return bool(asked)


if __name__ == '__main__':
    sys.exit(main())
