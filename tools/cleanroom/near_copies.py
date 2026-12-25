#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Source files in the folders that rooms share whose text is mostly a lane file's. Lines in many files don't
count. A hit belongs into the lane's `hidden`. Dirty side.

near_copies.py    prints: shared lines, the lane file's lines, the lane file, the near copy
"""
import argparse
import collections, os, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import lanes
import lanetable
EXT = {'.c', '.h', '.java', '.m', '.S', '.cpp', '.py', '.cc', '.mk', '.build', '.md', '.txt', '.ui', '.css', '.xml'}
norm = lambda t: {re.sub(r'\s+', '', l) for l in t.splitlines() if len(re.sub(r'\W+', '', l)) > 12}
def scan():
    want = {}
    for lane, files in lanetable.lanes().items():
        for c in files:
            f = lanetable.lane_repo(lane) / c
            if f.is_file() and f.suffix in EXT:
                want[str(f.relative_to(lanetable.REAL))] = norm(f.read_text(errors='replace'))
    idx = collections.defaultdict(set)
    for k, n in want.items():
        for l in n: idx[l].add(k)
    seen = collections.defaultdict(set)
    for base in lanes.SHARED:
        if base in ('out/aosp', '.venv'): continue
        for d, ds, fs in os.walk(base):
            if '.git' in ds: ds.remove('.git'); print('git:', d)
            for f in fs:
                p = Path(d, f)
                if p.suffix not in EXT or p.is_symlink(): continue
                try: t = norm(p.read_text(errors='replace'))
                except OSError: continue
                for l in t & idx.keys(): seen[l].add(str(p))
    count = collections.Counter()
    for l, ps in seen.items():
        if len(ps) <= 8 and len(idx[l]) <= 3:
            for p in ps:
                for k in idx[l]: count[k, p] += 1
    for (k, p), v in count.most_common():
        if v >= 5 and v / len(want[k]) > .15: print(v, len(want[k]), k, p)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.parse_args(argv)
    os.chdir(lanetable.REAL)  # SHARED holds paths from the checkout's root
    scan()


if __name__ == '__main__':
    sys.exit(main())
