#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Public and protected members of View, ViewGroup and their named nested classes that the old build
declares and the new one lacks, by javap descriptor. Usage: apidiff.py OLD_DIR NEW_DIR"""
import re
import subprocess
import sys
from pathlib import Path

old_dir, new_dir = sys.argv[1:3]
MEMBER = re.compile(r'^  (\S.*);$')
DESC = re.compile(r'^    descriptor: (.*)$')


def classes(root):
    out = []
    for p in sorted(Path(root, 'android/view').glob('View*.class')):
        name = p.stem
        top = name.split('$')[0]
        if top not in ('View', 'ViewGroup'):
            continue
        if any(part[:1].isdigit() for part in name.split('$')[1:]):
            continue
        out.append('android.view.' + name)
    return out


def members(root, cls):
    text = subprocess.run(['javap', '-protected', '-s', '-cp', root, cls], capture_output=True, text=True).stdout
    lines = text.splitlines()
    head = next((l for l in lines if l.startswith(('public ', 'protected ', 'class ', 'abstract ', 'final ',
                                                   'interface ', 'static '))), '')
    found = {}
    for i, l in enumerate(lines):
        m = MEMBER.match(l)
        if m and i + 1 < len(lines):
            d = DESC.match(lines[i + 1])
            if d:
                sig = m.group(1)
                name = re.search(r'([\w$]+)\(', sig) or re.search(r'([\w$]+)$', sig)
                key = (name.group(1) if name else sig, d.group(1))
                found[key] = sig
    return head, found


report = []
for cls in sorted(set(classes(old_dir))):
    head, old = members(old_dir, cls)
    if not head.startswith(('public', 'protected')):
        continue
    if not Path(new_dir, cls.replace('.', '/') + '.class').exists():
        report.append((cls, 'CLASS', head))
        continue
    _, new = members(new_dir, cls)
    inherited = {}
    if cls == 'android.view.ViewGroup':
        _, inherited = members(new_dir, 'android.view.View')
    for key, sig in sorted(old.items()):
        if key in new or key in inherited:
            continue
        report.append((cls, 'FIELD' if '(' not in sig else 'METHOD', sig))
for cls, kind, sig in report:
    print(f'{cls}\t{kind}\t{sig}')
