# SPDX-License-Identifier: MIT
"""Paths of the lane tools and the lanes of notes/GPL-purge/lanes.tsv."""
import csv
from pathlib import Path

REAL = Path(__file__).resolve().parents[2]
ATL = REAL / 'dine-atl'
ART = REAL / 'dine-art'
AOSP = REAL / 'out/aosp'
ROOMS = REAL.parent / 'dine-rooms'
NOTES = REAL / 'notes/GPL-purge'
RANGE = 'd658957d..2db81583'  # upstream commits after our last merge
# blame gives a text that was replaced and put back to whoever put it back: a file that equals this commit's is
# blamed there. inventory.py has the same constant.
BEFORE_SWAPS = '06389e3f'
# Lane A, in dine-art: the files of art_standalone's own (rewrite/A.md). lanes.tsv covers dine-atl only.
ART_LANE = 'A'
OJLUNI = 'libcore/ojluni/src/main/java'
ART_FILES = ['libandroidfw/androidfw_c_api.cpp', 'libandroidfw/include/androidfw/androidfw_c_api.h',
             f'{OJLUNI}/java/lang/invoke/LambdaProxy.java', 'Makefile', 'art-standalone.pc.in', '.gitlab-ci.yml']

# Lane W, in dine-atl: files of ours that hold upstream's code in part (rewrite/W.md); lanes.tsv lists only upstream's.
OWN_LANE = 'W'
OWN_FILES = [
    'src/api-impl-jni/graphics/android_atl_ATLCanvas.c',
    'src/backends/device/desktop-linux/sensors.c',
    'src/backends/gfx/cairo/painter.c',
    'src/backends/gfx/coregraphics/draw.c',
    'src/backends/shell/desktop-linux/open.c',
    'src/backends/shell/desktop-linux/pick.c',
    'src/backends/shell/desktop-linux/share.c',
    'src/backends/system/desktop-linux/keystore.c',
    'src/backends/ui/uikit/view.m',
    'src/shared/input.c',
    'src/shared/keys.h',
    'src/shared/ninepatch.c',
    'src/shared/region.c',
    'src/shared/region.h',
]


def lane_repo(lane):
    """The repo that a lane's paths are relative to."""
    return ART if lane == ART_LANE else ATL


def lanes():
    """lane -> its files, as paths of dine-atl"""
    out = {}
    with open(NOTES / 'lanes.tsv') as f:
        for row in csv.DictReader(f, delimiter='\t', quoting=csv.QUOTE_NONE):
            out.setdefault(row['lane'], []).append(row['path'])
    return out


def lane_targets(lane):
    if lane == ART_LANE:
        return ART_FILES
    if lane == OWN_LANE:
        return OWN_FILES
    table = lanes()
    if lane not in table:
        raise SystemExit(f'no lane {lane} in lanes.tsv; lanes: {" ".join(table)}')
    return table[lane]
