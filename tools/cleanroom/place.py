#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Takes a lane's work from its room into this checkout. Runs on the dirty side.

place.py LANE           lists what the room changed: the lane's files, new files, edits of other files
place.py LANE --apply   copies the lane's files and the new ones whole, applies the edits three-way
Generated JNI headers are left out: the next build writes them. Commits nothing. Exit 1 when an edit has conflicts
or a new file is here already with another text.
"""
import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lanes  # noqa: E402
from lanetable import REAL, lane_repo  # noqa: E402
from lanetable import lanes as lane_table  # noqa: E402


def room_git(lane, repo, *args):
    """git over the room's files with the copy of its repo that the author can't write."""
    room, state = lanes.paths(lane)
    return subprocess.run(['git', f'--git-dir={state / "git" / (repo or "dine")}', f'--work-tree={room / repo}', *args],
                          cwd=room / repo, check=True, capture_output=True).stdout


def changes(lane, repo):
    """[(status, path)] against the room's root commit; untracked files are A"""
    room_git(lane, repo, 'add', '-A')
    fields = room_git(lane, repo, 'diff', '--cached', '--no-renames', '--name-status', '-z', 'HEAD').decode().split('\0')
    return list(zip(fields[::2], fields[1::2]))


def kind(status, path, repo, targets, lane_repo):
    if repo == 'dine-atl' and path.startswith(lanes.HEADERS + '/'):
        return 'generated'
    if repo == lane_repo and path in targets:
        return 'lane'
    return {'A': 'new', 'D': 'deleted'}.get(status, 'edit')


def place(lane, apply):
    targets = lanes.read_state(lane)['targets']
    room, _ = lanes.paths(lane)
    owners = {path: name for name, files in lane_table().items() for path in files}
    bad = []
    for repo in lanes.REPOS:
        for status, path in changes(lane, repo):
            what = kind(status, path, repo, targets, lane_repo(lane).name)
            owner = owners.get(path) if repo == 'dine-atl' and what in ('edit', 'deleted') else None
            print(f'{what}\t{status}\t{os.path.join(repo, path)}' + (f'\tof lane {owner}' if owner else ''))
            if not apply or what == 'generated':
                continue
            source, dest = room / repo / path, REAL / repo / path
            if source.is_symlink() or not source.resolve().is_relative_to(room.resolve()):
                bad.append(f'{path}: a symlink, not taken')
            elif status == 'D':
                dest.unlink(missing_ok=True)
            elif what == 'edit':
                patch = room_git(lane, repo, 'diff', '--no-color', '--no-ext-diff', '--cached', '--binary', '--full-index', 'HEAD', '--', path)
                r = subprocess.run(['git', '-C', str(REAL / repo), 'apply', '--3way', '-'], input=patch, capture_output=True)
                if r.returncode:
                    bad.append(f'{path}: {r.stderr.decode().strip()}')
            elif what == 'new' and dest.exists() and dest.read_bytes() != source.read_bytes():
                bad.append(f'{path}: is here already with another text')
            else:
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(source, dest)  # a new mtime, or a build made since the edit counts as current
    for line in bad:
        print(line)
    return int(bool(bad))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('lane')
    ap.add_argument('--apply', action='store_true')
    a = ap.parse_args()
    return place(a.lane, a.apply)


if __name__ == '__main__':
    sys.exit(main())
