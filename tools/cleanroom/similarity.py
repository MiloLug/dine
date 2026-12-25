#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Compares new files with every upstream line of dine-atl and sorts the lines they share. Dirty side.

similarity.py [--art] --base REV [--spec FILE]... [--root DIR] FILE...    FILEs are paths of dine-atl, read under DIR
The upstream lines are those of the tree at REV, the commit the rooms started from, that a commit by somebody
else added (every line `git blame` gives to others is one), and those the upstream range adds. A shared line counts from 30 characters on, or from 12 when it is in the old version
of the same file. With --art (lane A) the FILEs are paths of dine-art, and the upstream lines are those that a commit
by somebody else ever added to the lane's files; libandroidfw's other files count as AOSP. Classes, the first that fits:
  generated    the file is made by a tool
  aosp         an AOSP file has the line, annotations and `final` aside
  declaration  a declaration, an import or an include
  spec         a spec names what the line declares or calls
  ours         a commit of ours added the line too
  other
aosp, spec and declaration are accepted; the user decides on ours and other. Exit 1 when there are any.
"""
import argparse
import collections
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cleanroom import FP_MIN, HIDDEN_MIN, norm  # noqa: E402
from fingerprints import AUTHOR, TEXT, file_lines, git, in_aosp, is_decl  # noqa: E402
from lanetable import AOSP, ART, ART_FILES, ATL, RANGE, REAL  # noqa: E402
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
    for line in git(ATL, 'diff', '-U0', '--no-color', '--no-ext-diff', *RANGE.split('..')).splitlines():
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


def compare(files, root, rev, specs, aosp=AOSP, art=False):
    """[(file, line number, class, line)]"""
    repo = ART if art else ATL
    up, ours = _added(rev, repo, ART_FILES) if art else base_lines(rev)
    hits = []
    for path in files:
        old = subprocess.run(['git', '-C', str(repo), 'show', f'{rev}:{path}'], capture_output=True, text=True,
                             errors='replace').stdout
        old = {norm(s) for s in old.splitlines()}
        for no, raw in enumerate((root / path).read_text(errors='replace').splitlines(), 1):
            line = norm(raw)
            if len(line) >= HIDDEN_MIN and line in up and (len(line) >= FP_MIN or line in old):
                hits.append((path, no, line))
    wanted = {h[2] for h in hits} | {loose(h[2]) for h in hits}
    known = in_aosp(wanted, aosp) if wanted else set()
    if art:
        for p in (ART / 'libandroidfw').rglob('*'):
            if p.suffix in ('.h', '.cpp') and str(p.relative_to(ART)) not in ART_FILES:
                known |= wanted & file_lines(p, HIDDEN_MIN)
    spec = '\n'.join(Path(s).read_text() for s in specs)
    return [(path, no, classify(path, line, known, spec, ours), line) for path, no, line in hits]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--base', required=True)
    ap.add_argument('--spec', action='append', default=[])
    ap.add_argument('--root', type=Path)
    ap.add_argument('--art', action='store_true')
    ap.add_argument('files', nargs='+')
    a = ap.parse_args()
    rows = compare(a.files, a.root or (ART if a.art else ATL), a.base, a.spec, art=a.art)
    for path in a.files:
        counts = collections.Counter(kind for p, _, kind, _ in rows if p == path)
        print(f'{path}: {sum(counts.values())} shared' + ''.join(f', {k} {n}' for k, n in sorted(counts.items())))
    asked = [r for r in rows if r[2] in ASK]
    for path, no, kind, line in asked + [r for r in rows if r[2] in ('spec', 'declaration')]:
        print(f'  {kind}\t{path}:{no}\t{line[:160]}')
    return bool(asked)


if __name__ == '__main__':
    sys.exit(main())
