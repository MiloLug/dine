#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Names of a lane's old files that its room's notes must not show: members the skeleton leaves out and
AOSP's counterpart lacks, C statics and meson variables; minus every word of the lane's spec and of the
sources its room holds. Dirty side.

private_names.py --lane LANE
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import classfile as cf  # noqa: E402
import skeleton  # noqa: E402
from lanetable import AOSP, ATL, NOTES, lane_targets, lanes  # noqa: E402

BASES = ('core/java', 'graphics/java', 'media/java', 'location/java', 'opengl/java', 'telephony/java', 'wifi/java',
         'keystore/java', 'test-runner/src', 'test-base/src', 'test-mock/src')


def aosp_words(rel):
    words = set()
    for tree in AOSP.iterdir():
        for base in BASES:
            f = tree / base / rel
            if f.is_file():
                words |= set(re.findall(r'\w+', f.read_text(errors='replace')))
    return words


def java_names(world, path):
    f = skeleton.JavaFile(world, path)
    out = set()
    for name, c in f.classes.items():
        inner = c.inners.get(name)
        if name not in f.kept and inner and inner.name and not c.local:
            out.add(inner.name)
        kept = {(m.name, m.desc) for m in f.kept.get(name, ())}
        out |= {m.name for m in c.fields + c.methods if (m.name, m.desc) not in kept
                and not m.flags & (cf.SYNTHETIC | cf.ENUM) and m.name[0] != '<'}
        out -= {m[0] for m in kept}
    root = next(r for r in skeleton.JARS if path.startswith(r + '/'))
    return out - aosp_words(path[len(root) + 1:])


def names(targets):
    out = set()
    java = [t for t in targets if t.endswith('.java')]
    world = skeleton.World(targets) if java else None
    for t in java:
        out |= java_names(world, t)
    for t in targets:
        if t.endswith(('.c', '.h', '.m')):
            out |= {m.group(1) for m in re.finditer(r'^static\s+[^=;{(]*?\b(\w+)\s*(?:\(|=|;|\[)',
                                                    (ATL / t).read_text(errors='replace'), re.M)}
        elif t.endswith('meson.build'):
            out |= set(re.findall(r'^\s*(\w+)\s*\+?=', (ATL / t).read_text(errors='replace'), re.M))
    lane = next((name for name, files in lanes().items() if set(targets) <= set(files)), None)
    spec = NOTES / f'rewrite/{lane}.md'
    given = set(re.findall(r'\w+', spec.read_text())) if spec.is_file() else set()
    for p in (ATL / 'src').rglob('*'):
        if p.suffix in ('.java', '.c', '.h', '.m') and p.relative_to(ATL).as_posix() not in targets:
            given.update(re.findall(r'\w+', p.read_text(errors='replace')))
    return sorted(n for n in out if len(n) >= 4 and '$' not in n and n not in given)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--lane', required=True)
    print(*names(lane_targets(ap.parse_args().lane)), sep='\n')
