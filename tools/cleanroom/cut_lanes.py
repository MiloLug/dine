#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Gives every upstream file of inventory.py's dine-atl-files.tsv a lane: lanes.tsv beside the run's run.toml.

cut_lanes.py INVENTORY_TSV
A file's lane is the one of the first [[rules]] table of run.toml whose `pattern` (a regex, from the path's start)
matches it. Files under tests/ are left out. Writes nothing when a file matches no rule (exit 1) or when
lanes.tsv is there already.
"""
import argparse
import collections
import csv
import re
import sys
import tomllib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lanetable  # noqa: E402

TARGET = {'aosp_with_upstream_lines', 'aosp_unmatched', 'upstream_file_aosp_original', 'upstream_only',
          'upstream_binary', 'upstream_doc'}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('inventory', type=Path)
    source = ap.parse_args(argv).inventory
    folder = lanetable.run_dir()
    table = folder / 'lanes.tsv'
    if table.exists():
        raise SystemExit(f'{table} exists')
    rules = tomllib.loads((folder / 'run.toml').read_text()).get('rules', [])
    rules = [(r['lane'], re.compile(r['pattern'])) for r in rules]
    order = list(dict.fromkeys(lane for lane, _ in rules))
    with open(source) as f:
        rows = [r for r in csv.DictReader(f, delimiter='\t', quoting=csv.QUOTE_NONE)
                if r['category'] in TARGET and not r['path'].startswith('tests/')]
    out, missing = [], []
    for r in rows:
        lane = next((name for name, pattern in rules if pattern.match(r['path'])), None)
        if lane:
            out.append((lane, r['path'], r['category'], int(r['upstream_not_in_aosp'])))
        else:
            missing.append(r['path'])
    totals = collections.defaultdict(lambda: [0, 0, 0])
    for lane, _, _, lines in out:
        totals[lane][0] += 1
        totals[lane][1] += lines
        totals[lane][2] += lines <= 5
    for lane in (name for name in order if name in totals):
        print(f'{lane}\t{totals[lane][0]}\t{totals[lane][1]:,}\t{totals[lane][2]} with 5 lines or fewer')
    print(f'files {len(out)}, lines {sum(o[3] for o in out):,}')
    for path in missing:
        print('no lane:', path)
    if not missing:
        with open(table, 'w') as f:
            f.write('lane\tpath\tcategory\tlines\n')
            for row in sorted(out, key=lambda o: (order.index(o[0]), o[1])):
                f.write('\t'.join(map(str, row)) + '\n')
    return bool(missing)


if __name__ == '__main__':
    sys.exit(main())
