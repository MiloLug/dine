#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Paths of the lane tools, and the lanes of the active run: the folder notes/<run>/ that holds run.toml.

lanetable.py [LANE]    without LANE the run folder and each lane with its repo and file count; with LANE its
                       repo, options and files
A lane whose name starts with "probe" needs no run and has no files.
"""
import argparse
import csv
import sys
import tomllib
from pathlib import Path

REAL = Path(__file__).resolve().parents[2]
ATL = REAL / 'dine-atl'
ART = REAL / 'dine-art'
AOSP = REAL / 'out/aosp'
ROOMS = REAL.parent / 'dine-rooms'
OJLUNI = 'libcore/ojluni/src/main/java'
AUTHOR = 'Lia Va'
# blame gives a text that was replaced and put back to whoever put it back: a file that equals this commit's is
# blamed there.
BEFORE_SWAPS = '06389e3f'
# `repo` of a [lanes.X] table -> the repo's folder
FOLDERS = {'dine': '', 'dine-atl': 'dine-atl', 'dine-art': 'dine-art'}
# Lists of a [lanes.X] table, paths relative to the checkout but for web's hosts.
OPTIONS = ('absent', 'hidden', 'withheld', 'web')


def run_dir():
    found = sorted(REAL.glob('notes/*/run.toml'))
    if len(found) != 1:
        what = f'{len(found)} runs: {" ".join(str(p.parent) for p in found)}' if found else 'no run'
        raise SystemExit(f'{what} (one notes/*/run.toml is a run): see tools/cleanroom/README.md')
    return found[0].parent


def _config():
    return tomllib.loads((run_dir() / 'run.toml').read_text())


def _table(lane):
    return {} if lane.startswith('probe') else _config().get('lanes', {}).get(lane, {})


def upstream_range():
    """The upstream commits of dine-atl whose lines count as old, as git's A..B, or None."""
    return _config().get('range')


def lanes():
    """lane -> its files, as paths of its repo; none for a lane of new code only"""
    out = {}
    table = run_dir() / 'lanes.tsv'
    if table.is_file():
        with open(table) as f:
            for row in csv.DictReader(f, delimiter='\t', quoting=csv.QUOTE_NONE):
                out.setdefault(row['lane'], []).append(row['path'])
    for lane in _config().get('lanes', {}):
        out.setdefault(lane, [])
    return out


def lane_targets(lane):
    if lane.startswith('probe'):
        return []
    table = lanes()
    if lane not in table:
        raise SystemExit(f'no lane {lane} in {run_dir()}; lanes: {" ".join(table)}')
    return table[lane]


def lane_rel(lane):
    """The folder of the repo that the lane's paths are relative to: '' for dine."""
    name = _table(lane).get('repo', 'dine-atl')
    if name not in FOLDERS:
        raise SystemExit(f'lane {lane}: repo {name!r} is none of {" ".join(FOLDERS)}')
    return FOLDERS[name]


def lane_repo(lane):
    return REAL / lane_rel(lane)


def lane_option(lane, key):
    return list(_table(lane).get(key, []))


def spec(lane):
    return run_dir() / 'rewrite' / f'{lane}.md'


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('lane', nargs='?')
    lane = ap.parse_args(argv).lane
    if lane is None:
        print(run_dir())
        for name, files in lanes().items():
            print(f'{name}\t{lane_rel(name) or "dine"}\t{len(files)} files')
        return
    files = lane_targets(lane)
    print(f'repo: {lane_rel(lane) or "dine"}')
    for key in OPTIONS:
        print(f'{key}: {" ".join(lane_option(lane, key))}')
    print(*files, sep='\n', end='\n' if files else '')


if __name__ == '__main__':
    sys.exit(main())
