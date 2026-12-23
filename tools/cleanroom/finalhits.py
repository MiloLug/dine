#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Dirty side: match the final text of changed files against every old and upstream line, and sort the
lines new since BASE into AOSP, room history, spec name and other. Usage: finalhits.py BASE REV SPEC..."""
import os
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, '/static/projects/mine/dine/tools/cleanroom')
from cleanroom import FP_MIN, HIDDEN_MIN, Room, line_hashes  # noqa: E402

ATL = '/static/projects/mine/dine-clean/dine-atl'
AOSP = '/static/projects/mine/dine/out/aosp'
base, rev, specs = sys.argv[1], sys.argv[2], sys.argv[3:]
raw = Room(Path('/static/projects/mine/dine-clean'), own=False)
hid, fps = raw.hidden_lines(), raw.fingerprints()


def git(*args):
    return subprocess.run(['git', '-C', ATL, *args], capture_output=True, text=True, errors='replace')


def hit(line):
    return (hid & line_hashes(line, HIDDEN_MIN)) | (fps & line_hashes(line, FP_MIN))


ANN = re.compile(r'@\w+(?:\.\w+)*(?:\([^)]*\))?\s*')


def strip(s):
    return ' '.join(re.sub(r'\bfinal\s+', '', ANN.sub('', s)).split())


hist = set()
for line in git('log', '-p', '--no-color', '--no-ext-diff', base).stdout.split('\n'):
    if line[:1] in ('+', '-', ' '):
        hist.add(' '.join(line[1:].split()))
rows = []
for f in git('diff', '--no-renames', '--name-only', base, rev).stdout.split():
    if not f.endswith(('.java', '.c', '.h', '.py', '.xml')):
        continue
    new = git('show', f'{rev}:{f}').stdout
    old = git('show', f'{base}:{f}').stdout
    had = set()
    for line in old.split('\n'):
        had |= hit(line)
    for no, line in enumerate(new.split('\n'), 1):
        h = hit(line)
        if h and not h <= had:
            rows.append((f, no, ' '.join(line.split())))
want = {strip(s) for _, _, s in rows}
exact, flat = set(), {}
for d, ds, fs in os.walk(AOSP):
    ds[:] = [x for x in ds if x != '.git']
    for n in fs:
        if not n.endswith(('.java', '.c', '.h', '.cpp', '.xml')):
            continue
        try:
            text = open(os.path.join(d, n), errors='replace').read()
        except OSError:
            continue
        for line in text.split('\n'):
            s = strip(line)
            if s in want:
                exact.add(s)
        joined = None
        for w in want:
            if w not in flat and len(w) > 20:
                if joined is None:
                    joined = strip(text)
                if w in joined:
                    flat[w] = n
spec = '\n'.join(open(s, errors='replace').read() for s in specs)
KW = set('public protected private static final abstract native void int long boolean float double char byte '
         'short return new if else this super null true false class for while const struct'.split())


def spec_name(s):
    names = [w for w in re.findall(r'[A-Za-z_]\w*', s) if w not in KW and len(w) > 2]
    m = re.search(r'([A-Za-z_]\w*)\s*\(', s) or re.search(r'([A-Za-z_]\w*)\s*[;,=]', s)
    return bool(m and m.group(1) in names and re.search(r'\b' + m.group(1) + r'\b', spec))


out = {}
for f, no, s in rows:
    t = strip(s)
    k = ('aosp' if t in exact else 'aosp-reflowed' if t in flat else 'history' if s in hist
         else 'spec-name' if spec_name(s) else 'other')
    out.setdefault(f, {}).setdefault(k, []).append((no, s))
for f, d in sorted(out.items()):
    print(f'== {f}: ' + ', '.join(f'{k} {len(v)}' for k, v in sorted(d.items())))
    for k in ('spec-name', 'other'):
        for no, s in d.get(k, []):
            print(f'   {k} {no} {s[:140]}')
