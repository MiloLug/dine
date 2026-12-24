#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Make the clean room's line-hash sets. Runs on the dirty side, in the real checkout.

fingerprints.py --room ROOM --areas AREAS.json --aosp DIR --out DIR [--range A..B] [--check FILE... [--check-only]]
Writes OUT/fingerprints, OUT/hidden/<area> and OUT/hashes.json; prints counts only.
- fingerprints: lines the range adds and upstream lines of the targets (blame author not AUTHOR),
  minus declarations, lines found in any AOSP file and lines of the room's tracked files.
- hidden/<area>: every line of the area's targets, minus AOSP lines and the room's tracked lines.
--check prints, per FILE, the line numbers that match either set before the room's tracked lines
are taken out (a leak check for text the room will hold).
"""
import argparse
import hashlib
import json
import multiprocessing
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cleanroom import FP_MIN, HIDDEN_MIN, digest, norm  # noqa: E402
from lanetable import AOSP, ATL, RANGE  # noqa: E402

AUTHOR = 'Lia Va'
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
        if line.startswith('+') and not line.startswith('+++'):
            s = fp_candidate(line[1:])
            if s:
                out.add(s)
    return out


def blame_upstream(atl, path):
    out, author = set(), None
    for line in git(atl, 'blame', '-M', '-C', '-C', '--line-porcelain', 'HEAD', '--', path).splitlines():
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
    """Remove from wanted (a set of normalized lines) every line found in files; returns how many."""
    before = len(wanted)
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
    return before - len(wanted)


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


def lane_sets(targets, repos, out):
    """What the audit of a lane's room looks for: OUT/hidden, the lines of the lane's old files, and
    OUT/fingerprints, its upstream lines and those of the range; both without AOSP's lines and the room's own."""
    fps = range_lines(ATL, RANGE)
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        fps |= set().union(*pool.map(lambda t: blame_upstream(ATL, t), targets))
    hidden = set().union(*(file_lines(ATL / t, HIDDEN_MIN) for t in targets))
    every = fps | hidden
    every -= in_aosp(every, AOSP)
    raw = set(every)
    for repo in repos:
        for path in tracked(repo):
            if path.endswith('.md'):  # other files' code may share lines with the lane's; a note may not
                n = sum(not is_decl(s) for s in file_lines(path, FP_MIN) & hidden & every)
                if n:
                    print(f'{path}: {n} line(s) of the old files')
    subtract(every, [p for repo in repos for p in tracked(repo)])
    write_set(out / 'hidden', hidden & every)
    write_set(out / 'fingerprints', fps & every)
    write_set(out / 'written', (hidden | fps) & raw)
    print(f'line sets: hidden {len(hidden & every)}, fingerprints {len(fps & every)}, written {len(raw)}')


def aosp_files(root):
    for folder, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d != '.git']
        for name in files:
            if name.endswith(TEXT):
                yield os.path.join(folder, name)


def tracked(repo, skip=()):
    for rel in git(repo, 'ls-files', '-z').split('\0'):
        if rel and rel not in skip and rel.endswith(TEXT + ('CLAUDE.md', 'README', 'Makefile')):
            yield os.path.join(repo, rel)


def room_files(room, targets):
    room = Path(room)
    yield from tracked(room)
    yield from tracked(room / 'dine-atl', skip=set(targets))
    yield from tracked(room / 'dine-art')


def write_set(path, lines):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(''.join(sorted(digest(s) + '\n' for s in lines)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--room', required=True)
    ap.add_argument('--areas', required=True)
    ap.add_argument('--aosp', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--atl', default='dine-atl', help='dirty dine-atl checkout with the range and blame')
    ap.add_argument('--range', default='d658957d..2db81583')
    ap.add_argument('--control', default='src/api-impl/android/view/View.java')
    ap.add_argument('--check', nargs='*', default=[])
    ap.add_argument('--check-only', action='store_true', help='stop after --check; writes nothing')
    a = ap.parse_args()
    atl = Path(a.atl).resolve()
    areas = json.loads(Path(a.areas).read_text())
    targets = [t for ar in areas for t in ar['targets']]

    fp = range_lines(atl, a.range)
    print(f'range lines: {len(fp)}', flush=True)
    control = set()
    for t in targets:
        lines = blame_upstream(atl, t)
        if t == a.control:
            control = set(lines)
        fp |= lines
    hidden = {ar['name']: set().union(*(file_lines(atl / t, HIDDEN_MIN) for t in ar['targets']))
              for ar in areas}
    print(f'with target upstream lines: {len(fp)}; hidden lines: {sum(map(len, hidden.values()))}', flush=True)

    every = set(fp).union(*hidden.values())
    gone = subtract(every, aosp_files(a.aosp))
    fp &= every
    for name in hidden:
        hidden[name] &= every
    print(f'not in AOSP: fingerprints {len(fp)}, hidden {sum(map(len, hidden.values()))} ({gone} AOSP lines out)',
          flush=True)

    raw_fp, raw_hidden = set(fp), set().union(*hidden.values())
    for f in a.check:
        lines = Path(f).read_text(errors='replace').splitlines()
        bad = [i for i, line in enumerate(lines, 1) if norm(line) in raw_fp or norm(line) in raw_hidden]
        print(f'check {f}: {len(bad)} line(s){": " + ",".join(map(str, bad)) if bad else ""}')
    if a.check_only:
        return 0

    every = set(fp).union(*hidden.values())
    gone = subtract(every, room_files(a.room, targets))
    fp &= every
    for name in hidden:
        hidden[name] &= every
    kept = len(control & fp)
    print(f'final: fingerprints {len(fp)}, hidden {sum(map(len, hidden.values()))} ({gone} room lines out); '
          f'control {a.control}: {kept}')
    if not kept:
        print('positive control failed: no fingerprint from the control file', file=sys.stderr)
        return 1

    out = Path(a.out)
    write_set(out / 'fingerprints', fp)
    for name, lines in hidden.items():
        write_set(out / 'hidden' / name, lines)
    hashes = {t: hashlib.sha256((atl / t).read_bytes()).hexdigest() for t in targets}
    (out / 'hashes.json').write_text(json.dumps(hashes, indent=1, sort_keys=True) + '\n')
    return 0


if __name__ == '__main__':
    sys.exit(main())
