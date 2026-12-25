#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Copies each owner's `## Seam: <path>` sections into the users' specs, as [seams] of the run's run.toml names them.

seams.py [--check]    --check: only compares. Exit 1 on a missing or extra section, a missing spec, or with
                      --check a copy that differs.
"""
import argparse
import re
import sys
import tomllib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lanetable  # noqa: E402

HEAD = ('# Seams this lane uses\n\nWritten by the lanes that own them, frozen, the same text in both specs. '
        'Ask the integrator for a change.\n\n')


def sections(text):
    text = text.split(HEAD)[0]
    return {m[1]: m[0].strip() + '\n'
            for m in re.finditer(r'^## Seam: `?([^`\n]+?)`?\n.*?(?=^## |\Z)', text, re.M | re.S)}


def natural(name):
    return [int(p) if p.isdigit() else p for p in re.split(r'(\d+)', name)]


def seams(check):
    table = tomllib.loads((lanetable.run_dir() / 'run.toml').read_text()).get('seams', {})
    bad, own = False, {}
    for lane in sorted({s['owner'] for s in table.values()}, key=natural):
        spec = lanetable.spec(lane)
        own[lane] = sections(spec.read_text()) if spec.is_file() else {}
    for path, s in table.items():
        if path not in own[s['owner']]:
            print(f'{s["owner"]} lacks the section of {path}')
            bad = True
    for lane, found in own.items():
        for path in found:
            if table.get(path, {}).get('owner') != lane:
                print(f'{lane} has an extra seam section {path}')
                bad = True
    for lane in sorted({u for s in table.values() for u in s['users']}, key=natural):
        spec = lanetable.spec(lane)
        if not spec.is_file():
            print('no', spec.name)
            bad = True
            continue
        text = spec.read_text()
        got = [own[s['owner']][path].replace('\n', f'\n\nOwner: {s["owner"]}.\n', 1) for path, s in table.items()
               if lane in s['users'] and path in own[s['owner']]]
        new = text.split(HEAD)[0].rstrip() + '\n\n' + HEAD + '\n'.join(got)
        if new != text:
            if check:
                print(f'{lane}: copied seams differ')
                bad = True
            else:
                spec.write_text(new)
                print(f'{lane}: {len(got)} seams copied')
    print('seams:', 'problems' if bad else 'ok')
    return int(bad)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--check', action='store_true')
    return seams(ap.parse_args(argv).check)


if __name__ == '__main__':
    sys.exit(main())
