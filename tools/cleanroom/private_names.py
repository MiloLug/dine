#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Names of the rewrite targets that the room's notes must not show (dirty side, for room.py's redaction):
private and package-private members, public and protected members AOSP's counterpart lacks, C statics
and meson variables; minus every word of the interface specs, the behaviour spec and the clean plan."""
import json, re, subprocess, sys, zipfile
from pathlib import Path
R = Path('/static/projects/mine/dine')
JAR = R / 'out/linux/build/dine-atl/src/api-impl/hax.jar'
AOSP = R / 'out/aosp'
areas = json.load(open(R / 'out/cleanroom/areas.json'))
targets = [t for a in areas for t in a['targets']]
classes = zipfile.ZipFile(JAR).namelist()
names = set()
member = re.compile(r'^\s*((?:public|protected|private|static|final|native|synchronized|abstract|transient|volatile|default|\s)*)'
                    r'[\w.$<>\[\], ?]+\s+(\w+)\s*(\(|;)')


def aosp_words(rel):
    words = set()
    for tree in AOSP.iterdir():
        for base in ('core/java', 'graphics/java', 'media/java', 'location/java'):
            f = tree / base / rel
            if f.is_file():
                words |= set(re.findall(r'\w+', f.read_text(errors='replace')))
    return words


for t in targets:
    if t.endswith('.java'):
        rel = t.split('/api-impl/', 1)[1]
        cls = rel[:-5]
        inner = [c[:-6] for c in classes if c == cls + '.class' or c.startswith(cls + '$')]
        out = subprocess.run(['javap', '-p', '-cp', str(JAR)] + [c.replace('/', '.') for c in inner],
                             capture_output=True, text=True).stdout
        aosp = aosp_words(rel)
        for line in out.splitlines():
            m = member.match(line)
            if not m:
                continue
            mods = m.group(1).split()
            if 'public' in mods or 'protected' in mods:
                if m.group(2) not in aosp:
                    names.add(m.group(2))
            else:
                names.add(m.group(2))
        for c in inner:
            leaf = c.rsplit('$', 1)[-1]
            if '$' in c and not leaf.isdigit() and leaf not in aosp:
                names.add(leaf)
    elif t.endswith('meson.build'):
        text = (R / 'dine-atl' / t).read_text(errors='replace')
        names.update(re.findall(r'^\s*(\w+)\s*\+?=', text, re.M))
    elif t.endswith(('.c', '.h', '.m')) and 'generated_headers' not in t:
        text = (R / 'dine-atl' / t).read_text(errors='replace')
        for m in re.finditer(r'^static\s+[^=;{(]*?\b(\w+)\s*(\(|=|;|\[)', text, re.M):
            names.add(m.group(1))
docs = [*(R / 'notes/GPL-purge/rewrite').glob('*.md'), R / 'notes/GPL-purge/future-dirty-ATL-upstream-spec.md',
        R / 'notes/done/ATL-clean-18-12-26.md']
listed = set(re.findall(r'\w+', ''.join(d.read_text() for d in docs)))
keep = sorted(n for n in names if len(n) >= 4 and n not in listed and '$' not in n)
print('\n'.join(keep))
print(f'{len(names)} names, {len(keep)} not in the specs', file=sys.stderr)
