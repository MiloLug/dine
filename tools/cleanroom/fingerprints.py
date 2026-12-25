#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""The old lines a lane's room must not show, by hash. Dirty side.

fingerprints.py --lane LANE FILE...
Prints the numbers of the lines of each FILE (a spec, a message to an author) that the lane's old files or upstream
have and AOSP doesn't; exit 1 when there are any. lanes.py create writes the same lines as the audit's sets.
A lane with no old lines at all passes.
"""
import argparse
import multiprocessing
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cleanroom import FP_MIN, HIDDEN_MIN, digest, norm, variants  # noqa: E402
from lanetable import AOSP, ART, ATL, AUTHOR, BEFORE_SWAPS, lane_repo, lane_targets, upstream_range  # noqa: E402

TEXT = ('.java', '.c', '.h', '.cpp', '.cc', '.m', '.mm', '.aidl', '.xml', '.py', '.sh', '.mk', '.bp',
        '.md', '.txt', '.build', '.list', '.json', '.kt', '.swift', '.in', '.S', '.s', '.gradle', '.cfg')
KEYWORDS = r'(?:return|if|else|while|for|switch|case|do|goto|sizeof|throw|new|delete|assert|yield)\b'
MODS = r'(?:(?:public|protected|private|static|final|abstract|native|synchronized|default|strictfp|' \
       r'transient|volatile|inline|extern|const|unsigned|signed|struct|enum|JNIEXPORT|JNICALL)\s+)*'
PARAM = r'\s*(?:(?:final|const|struct|unsigned|signed)\s+)*[\w.<>\[\]?$]+(?:\s*\*+\s*|\s+)\*?\w+(?:\[\])?\s*'
DECL = [
    re.compile(r'^(?:@\w+(?:\([^)]*\))?\s+)*' + MODS + r'(?:<[^>]+>\s+)?(?:[\w.<>\[\],?$]+(?:\s*\*+\s*|\s+))*'
               r'\*?\w+\s*\((?:\s*|\s*void\s*|' + PARAM + r'(?:,' + PARAM + r')*(?:,\s*\.\.\.)?)\)\s*'
               r'(?:throws\s+[\w.,\s]+)?\s*[{;]?\s*$'),
    re.compile(r'^(?:@\w+(?:\([^)]*\))?\s+)*' + MODS + r'[\w.<>\[\],?$]+(?:\s*\*+\s*|\s+)\w+(?:\[\])?'
               r'(?:\s*=\s*[^;(]{0,60})?;\s*$'),
    re.compile(r'^(?:@\w+(?:\([^)]*\))?\s+)*' + MODS + r'(?:class|interface|enum|@interface)\s+\w+[^;]*$'),
    re.compile(r'^(?:import|package)\s'),
    re.compile(r'^#\s*(?:include|import)\b'),
]


def is_decl(line):
    if re.match(KEYWORDS, line):
        return False
    return any(rx.match(line) for rx in DECL)


def git(repo, *args):
    return subprocess.run(['git', '-C', str(repo), *args], capture_output=True, text=True,
                          errors='replace', check=True).stdout


def fp_candidate(line):
    s = norm(line)
    return s if len(s) >= FP_MIN and not is_decl(s) else None


def range_lines(atl, rng):
    a, b = rng.split('..')
    out = set()
    for line in git(atl, 'diff', '-U0', '--no-color', '--no-ext-diff', a, b).splitlines():
        if line.startswith('+') and not line.startswith('+++ '):
            s = fp_candidate(line[1:])
            if s:
                out.add(s)
    return out


def blame_upstream(atl, path):
    out, author = set(), None
    same = atl == ATL and git(atl, 'ls-tree', 'HEAD', '--', path) == git(atl, 'ls-tree', BEFORE_SWAPS, '--', path)
    rev = BEFORE_SWAPS if same else 'HEAD'
    for line in git(atl, 'blame', '-M', '-C', '-C', '--line-porcelain', rev, '--', path).splitlines():
        if line.startswith('author '):
            author = line[len('author '):]
        elif line.startswith('\t') and author != AUTHOR:
            s = fp_candidate(line[1:])
            if s:
                out.add(s)
    return out


def file_lines(path, minimum):
    try:
        with open(path, errors='replace') as f:
            return {s for s in map(norm, f) if len(s) >= minimum}
    except (IsADirectoryError, FileNotFoundError, PermissionError):
        return set()


def subtract(wanted, files):
    """Remove from wanted (a set of normalized lines) every line found in files."""
    for path in files:
        if not wanted:
            break
        try:
            with open(path, errors='replace') as f:
                for line in f:
                    s = norm(line)
                    if s in wanted:
                        wanted.discard(s)
        except (IsADirectoryError, FileNotFoundError, PermissionError, OSError):
            pass


def _present(job):
    wanted, files = job
    found = set()
    for path in files:
        try:
            with open(path, errors='replace') as f:
                found.update(s for s in map(norm, f) if s in wanted)
        except OSError:
            pass
    return found


def in_aosp(wanted, root):
    """The lines of wanted that some AOSP file holds."""
    files = list(aosp_files(root))
    jobs = os.cpu_count() or 4
    with multiprocessing.get_context('fork').Pool(jobs) as pool:
        return set().union(*pool.imap_unordered(_present, [(wanted, files[i::jobs * 4]) for i in range(jobs * 4)]))


def lane_lines(targets, repo=None):
    """(the lines of the lane's old files, its upstream lines and those of the range), both without AOSP's lines.
    repo: the one the targets are of; None -> dine-atl."""
    repo = repo or ATL
    # a lane of dine-art has upstream lines of its own files; without files only the range is left
    rng = upstream_range() if repo != ART or not targets else None
    fps = range_lines(ATL, rng) if rng else set()
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        fps |= set().union(*pool.map(lambda t: blame_upstream(repo, t), targets))
    hidden = set().union(*(file_lines(repo / t, HIDDEN_MIN) for t in targets))
    known = in_aosp(fps | hidden, AOSP)
    # a file marked with its license shares that line with half of the tree
    known |= {s for s in fps | hidden if 'SPDX-License-Identifier' in s}
    return hidden - known, fps - known


def lane_sets(targets, repos, out, repo=None, given=''):
    """What the audit of a lane's room looks for: OUT/hidden and OUT/fingerprints, the two sets of lane_lines
    without the room's own lines, and OUT/written, both with them; given: text of the lane's files that its author has."""
    hidden, fps = lane_lines(targets, repo)
    every = hidden | fps
    raw = every - set(map(norm, given.split('\n')))
    for folder in repos:
        for path in tracked(folder):
            if path.endswith('.md'):  # other files' code may share lines with the lane's; a note may not
                n = sum(not is_decl(s) for s in file_lines(path, FP_MIN) & hidden & every)
                if n:
                    print(f'{path}: {n} line(s) of the old files')
    subtract(every, [p for folder in repos for p in tracked(folder)])
    write_set(out / 'hidden', hidden & every)
    write_set(out / 'fingerprints', fps & every)
    write_set(out / 'written', raw)
    print(f'line sets: hidden {len(hidden & every)}, fingerprints {len(fps & every)}, written {len(raw)}')


def aosp_files(root):
    for folder, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d != '.git']
        for name in files:
            if name.endswith(TEXT):
                yield os.path.join(folder, name)


def tracked(repo):
    for rel in git(repo, 'ls-files', '-z').split('\0'):
        if rel.endswith(TEXT + ('CLAUDE.md', 'README', 'Makefile')):
            yield os.path.join(repo, rel)


def write_set(path, lines):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(''.join(sorted(digest(s) + '\n' for s in lines)))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--lane', required=True)
    ap.add_argument('files', nargs='+')
    a = ap.parse_args()
    hidden, fps = lane_lines(lane_targets(a.lane), lane_repo(a.lane))
    old = hidden | fps
    if not old:
        print(f'{a.lane}: no old lines')
        return 0

    def numbers(text):
        return [i for i, raw in enumerate(text.splitlines(), 1) if variants(raw) & old]
    plain = max((s for s in old if re.fullmatch(r'[\w ().,=;]*[\w).=;]', s)), key=len, default='')
    if numbers(f'intro\n- `{plain}`') != [2]:
        raise SystemExit('positive control failed: an old line in a text is not found')
    found = False
    for f in a.files:
        bad = numbers(Path(f).read_text(errors='replace'))
        found |= bool(bad)
        print(f'{f}: {len(bad)} line(s){": " + ", ".join(map(str, bad)) if bad else ""}')
    return int(found)


if __name__ == '__main__':
    sys.exit(main())
