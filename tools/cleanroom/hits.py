#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Dirty side: fingerprints.py --check for every target of C6, C7 and C8, with each hit split into
upstream or own old line, and into spec-given, AOSP after renaming, generated or other."""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

D = Path('/static/projects/mine/dine')
sys.path.insert(0, str(D / 'tools/cleanroom'))
from cleanroom import norm  # noqa: E402
import fingerprints as fpm  # noqa: E402

atl = D / 'out/cleanroom/old-atl'
areas = json.loads((D / 'out/cleanroom/areas.json').read_text())
targets = [t for a in areas for t in a['targets']]
fp = fpm.range_lines(atl, 'd658957d..2db81583')
for t in targets:
    fp |= set(fpm.blame_upstream(atl, t))
hidden = set().union(*(fpm.file_lines(atl / t, fpm.HIDDEN_MIN) for t in targets))
every = set(fp) | hidden
fpm.subtract(every, fpm.aosp_files(str(D / 'out/aosp')))
fp &= every
hidden &= every

REVS = {'C6': '7d1632dd', 'C7': '47aec72e', 'C8': None}
files = []
for a in areas:
    if a['name'] in REVS:
        rev = REVS[a['name']]
        for t in a['targets']:
            if rev:
                text = subprocess.run(['git', '-C', str(D / 'dine-atl'), 'show', f'{rev}:{t}'],
                                      capture_output=True, text=True, errors='replace', check=True).stdout
            else:
                text = (D / 'dine-atl' / t).read_text(errors='replace')
            files.append((a['name'], t, text))

ANN = re.compile(r'@\w+(?:\.\w+)*(?:\([^)]*\))?\s*')


def loose(s):
    s = re.sub(r'\bfinal\s+', '', ANN.sub('', s))
    s = re.sub(r'\bm([A-Z])', lambda m: m.group(1).lower(), s)
    return ''.join(s.split()).rstrip('{;}')


hits = []
for area, t, text in files:
    for no, line in enumerate(text.splitlines(), 1):
        n = norm(line)
        if n in fp or n in hidden:
            hits.append((area, t, no, line.strip(), n in fp))
want = {loose(h[3]) for h in hits}
found = set()
for folder, dirs, names in os.walk(D / 'out/aosp'):
    dirs[:] = [d for d in dirs if d != '.git']
    for name in names:
        if name.endswith(('.java', '.c', '.cpp', '.h', '.aidl')):
            try:
                for line in open(os.path.join(folder, name), errors='replace'):
                    s = loose(line)
                    if s in want:
                        found.add(s)
            except OSError:
                pass
rewrite = Path('/static/projects/mine/dine-clean/notes/GPL-purge/rewrite')
spec = {a: (rewrite / f'{a}.md').read_text(errors='replace') for a in REVS}
KW = set('public protected private static final abstract native void int long boolean float double char byte '
         'short return new if else this super null true false class for while const struct extern include '
         'define'.split())


def declared(s):
    m = (re.search(r'\(\*(\w+)\)\s*\(', s) or re.search(r'([A-Za-z_]\w*)\s*\(', s)
         or re.search(r'([A-Za-z_]\w*)\s*[;,=\[]', s))
    return m.group(1) if m and m.group(1) not in KW and len(m.group(1)) > 2 else None


def kind(area, t, s):
    if '/generated_headers/' in t:
        return 'generated'
    if loose(s) in found:
        return 'aosp'
    name = declared(s)
    if s in spec[area] or (name and re.search(rf'\b{name}\b', spec[area])):
        return 'spec'
    return 'other'


table, listing = {}, []
for area, t, no, s, upstream in hits:
    k = kind(area, t, s)
    row = table.setdefault((area, t), {})
    key = ('upstream' if upstream else 'own', k)
    row[key] = row.get(key, 0) + 1
    listing.append(f'{area}\t{t}\t{no}\t{key[0]}\t{k}\t{s}')
(D / 'out/cleanroom/c8/hits.tsv').write_text('\n'.join(listing) + '\n')
for area, t, _ in files:
    row = table.get((area, t), {})
    total = sum(row.values())
    up = {k: v for (o, k), v in row.items() if o == 'upstream'}
    own = {k: v for (o, k), v in row.items() if o == 'own'}
    print(f'{area} {t.split("/")[-1]:34} hits={total:4} upstream={sum(up.values()):3} {up} own={own}')
