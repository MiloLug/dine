#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Places a lane in a checkout that changed since its room was made, without the index. Runs on the dirty side.

merge.py LANE [EXCLUDE_FILE]    EXCLUDE_FILE: paths of the checkout to leave out, one per line
Lane files and new files are copied, edits merged with the room's root commit as base, test lists (*.tests.txt)
by their entries. Prints what it did not take; a conflict stays marked in the file.
Not for a later turn of a lane that is placed already: README.md, "Second turns and conflicts".
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lanes  # noqa: E402
import place  # noqa: E402
from lanetable import REAL  # noqa: E402


def entries(base, ours, theirs):
    """A list with what both sides added and without what theirs removed, kept grouped by suite."""
    b, o, t = (x.split('\n') for x in (base, ours, theirs))
    add, rem = set(t) - set(b), set(b) - set(t)
    out = [x for x in o if x and x not in rem]
    out += sorted(add - set(out))

    def suite(x):
        return x.split('#')[0].rsplit('.', 1)[0] if '#' in x else x.split(':')[0]
    order = list(dict.fromkeys(map(suite, out)))
    if '#' in ''.join(out):
        out.sort(key=lambda x: (order.index(suite(x)), x))
    return '\n'.join(out) + '\n'


def merge(lane, skip):
    info = lanes.read_state(lane)
    targets, rel = info['targets'], info['repo']
    room, _ = lanes.paths(lane)
    n = dict(copied=0, merged=0, deleted=0)
    for repo in lanes.REPOS:
        for status, path in place.changes(lane, repo):
            full = os.path.join(repo, path)
            src, dst = room / full, REAL / full
            what = place.kind(status, path, repo, targets, rel)
            if what == 'generated' or full in skip:
                continue
            if status == 'D':
                if dst.exists():
                    dst.unlink()
                    n['deleted'] += 1
                continue
            assert not src.is_symlink() and src.resolve().is_relative_to(room.resolve()), full
            dst.parent.mkdir(parents=True, exist_ok=True)
            if what != 'edit':
                if what == 'new' and dst.exists() and dst.read_bytes() != src.read_bytes():
                    print('is here with another text:', full)
                    continue
                shutil.copy(src, dst)
                n['copied'] += 1
                continue
            base = place.room_git(lane, repo, 'show', 'HEAD:' + path)
            ours, theirs = dst.read_bytes(), src.read_bytes()
            n['merged'] += 1
            if ours == base:
                shutil.copy(src, dst)
            elif path.endswith('.tests.txt'):
                dst.write_text(entries(base.decode(), ours.decode(), theirs.decode()))
            else:
                with tempfile.TemporaryDirectory() as t:
                    for name, data in zip('bot', (base, ours, theirs)):
                        Path(t, name).write_bytes(data)
                    r = subprocess.run(['git', 'merge-file', '-p', '-L', 'here', '-L', 'base', '-L', lane,
                                        f'{t}/o', f'{t}/b', f'{t}/t'], capture_output=True)
                dst.write_bytes(r.stdout)
                print(('CONFLICT ' if r.returncode else 'merged both: ') + full)
    print(lane, n)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('lane')
    ap.add_argument('exclude', nargs='?', type=Path)
    a = ap.parse_args(argv)
    merge(a.lane, set(a.exclude.read_text().split('\n')) if a.exclude else set())


if __name__ == '__main__':
    sys.exit(main())
