# SPDX-License-Identifier: MIT
"""Paths of the lane tools and the lanes of notes/GPL-purge/lanes.tsv."""
import csv
from pathlib import Path

REAL = Path(__file__).resolve().parents[2]
ATL = REAL / 'dine-atl'
AOSP = REAL / 'out/aosp'
ROOMS = REAL.parent / 'dine-rooms'
NOTES = REAL / 'notes/GPL-purge'
RANGE = 'd658957d..2db81583'  # upstream commits after our last merge
# blame gives a text that was replaced and put back to whoever put it back: a file that equals this commit's is
# blamed there. inventory.py has the same constant.
BEFORE_SWAPS = '06389e3f'


def lanes():
    """lane -> its files, as paths of dine-atl"""
    out = {}
    with open(NOTES / 'lanes.tsv') as f:
        for row in csv.DictReader(f, delimiter='\t', quoting=csv.QUOTE_NONE):
            out.setdefault(row['lane'], []).append(row['path'])
    return out


def lane_targets(lane):
    table = lanes()
    if lane not in table:
        raise SystemExit(f'no lane {lane} in lanes.tsv; lanes: {" ".join(table)}')
    return table[lane]
