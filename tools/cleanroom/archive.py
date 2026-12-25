#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Keeps all that shows what a lane's author had, was told and wrote. Runs on the dirty side, before destroy.

archive.py LANE    into out/cleanroom/<run>/LANE/, which must not exist; compares the copy. Exit 1 when something
                   that was to be kept is missing or differs. Deletes nothing.
The CLI's account files (.claude.json, remote*, policy*) stay out.
"""
import argparse
import filecmp
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lanes  # noqa: E402
import lanetable  # noqa: E402
import place  # noqa: E402
from lanetable import REAL  # noqa: E402

# (in the state dir, in the archive, must be there)
KEPT = (('claude/projects', 'projects', True), ('sets', 'sets', True), ('state.json', 'state.json', True),
        ('results', 'results', True), ('messages', 'messages', True), ('tools', 'config/tools', True),
        ('claude/settings.json', 'config/settings.json', True), ('claude/rules', 'config/rules', True),
        ('claude/agents', 'config/agents', True), ('claude/skills', 'config/skills', True),
        ('claude/file-history', 'file-history', False), ('overlay', 'overlay', False))


def same(a, b):
    """Every file of a is in b with the same bytes; symlinks by their target."""
    if a.is_symlink():
        return b.is_symlink() and a.readlink() == b.readlink()
    if a.is_dir():
        return all(same(p, b / p.name) for p in a.iterdir() if p.name != '__pycache__')
    return b.is_file() and filecmp.cmp(a, b, shallow=False)


def archive(lane):
    info = lanes.read_state(lane)
    room, state = lanes.paths(lane)
    dest = REAL / 'out/cleanroom' / lanetable.run_dir().name / lane
    if dest.exists():
        raise SystemExit(f'{dest} exists: move it away first')
    dest.mkdir(parents=True)
    bad = []
    for name, kept, needed in KEPT:
        source, target = state / name, dest / kept
        if not source.exists():
            bad += [f'not there: {source}'] if needed else []
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        if source.is_dir():
            shutil.copytree(source, target, symlinks=True, ignore=shutil.ignore_patterns('__pycache__'))
        else:
            shutil.copy2(source, target)
        if not same(source, target):
            bad.append(f'the copy differs: {target}')
    result = room / 'out/result.md'
    # the room is the author's to write: a symlink there could name any file of this disk
    if result.is_file() and result.resolve() == room.resolve() / 'out/result.md':
        shutil.copy2(result, dest / 'result.md')
    else:
        bad.append(f'not there as a file: {result}')
    out = ['files of the lane, replaced by skeletons, or by the overlay where it has them:',
           *(f'  {t}' for t in info['targets'])]
    for key, what in (('absent', 'files that the room lacks'), ('hidden', 'folders that are empty in the room'),
                      ('withheld', 'build outputs that the room lacks')):
        out += [f'{what}:', *(f'  {p}' for p in info['options'][key])]
    (dest / 'left-out.txt').write_text('\n'.join(out) + '\n')
    # the tree the author started from, one commit per repo
    subprocess.run(['tar', '--zstd', '-cf', str(dest / 'room-base-git.tar.zst'), '-C', str(state), 'git'], check=True)
    (dest / 'written').mkdir()
    for repo in lanes.REPOS:
        place.room_git(lane, repo, 'add', '-A')  # the copy's index only
        patch = place.room_git(lane, repo, 'diff', '--cached', '--no-color', '--binary', '--no-ext-diff', 'HEAD')
        (dest / 'written' / f'{repo or "dine"}.patch').write_bytes(patch)
    print(dest, *bad, sep='\n')
    return int(bool(bad))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('lane')
    return archive(ap.parse_args(argv).lane)


if __name__ == '__main__':
    sys.exit(main())
