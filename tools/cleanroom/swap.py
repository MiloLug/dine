#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Open the next area of the clean room: tools/cleanroom/swap.py <area> [--dry-run]

Checks that every target of the later areas is unchanged, deletes this area's targets, every
compiled copy of their classes, the dine-atl builds with what they installed and the room's ART
cache, then drops their read denials. Their old lines stay redacted outside the rewritten files.
Commits nothing. Prints paths and counts only. Runs outside the Bash sandbox (excludedCommands), since it
reads the hidden targets' hashes.
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cleanroom import Room, find_room  # noqa: E402

# Build outputs that hold compiled copies of dine-atl's classes and natives.
BUILD_DIRS = ['out/linux/build/dine-atl', 'out/linux/build/dine-atl-headless', 'out/ios/build/dine-atl',
              'apps/Dine/.build']
SCAN_ROOTS = ['out', 'apps']
SKIP = {'out/aosp', 'out/xcode27', 'out/xcode27-re', 'out/ios-symbols', 'out/downloads', 'out/tools', 'out/lldb',
        'out/accord-head', 'out/ext', 'out/upstream'}
ARCHIVES = ('.jar', '.apk', '.zip')
COMPILED = ('.vdex', '.odex', '.oat', '.art')
ART_CACHE = Path.home() / '.cache/art'


def classes_of(targets):
    """Class-file name prefixes (a/b/C.class, a/b/C$Inner.class) of the Java targets."""
    out = []
    for t in targets:
        if t.endswith('.java') and '/api-impl/' in t:
            out.append(t.split('/api-impl/', 1)[1][:-len('.java')])
    return out


def matches(name, prefixes):
    if not name.endswith(('.class', '.dex')):
        return False
    stem = name[:-len('.class')] if name.endswith('.class') else name
    return any(stem == p or stem.startswith(p + '$') for p in prefixes)


def walk(root):
    for base in SCAN_ROOTS:
        for folder, dirs, files in os.walk(root / base):
            rel = Path(folder).relative_to(root).as_posix()
            dirs[:] = [d for d in dirs if f'{rel}/{d}' not in SKIP and d != '.git']
            for name in files:
                yield root / folder / name, f'{rel}/{name}'


def compiled_copies(root, prefixes):
    """Paths (file, or archive!count) that hold a compiled class of the targets."""
    found = []
    for p, rel in walk(root):
        if p.suffix == '.class':
            if any(rel.endswith('/' + pre + '.class') or ('/' + pre + '$') in rel for pre in prefixes):
                found.append(rel)
        elif p.suffix in ARCHIVES:
            try:
                with zipfile.ZipFile(p) as z:
                    hits = [n for n in z.namelist() if matches(n, prefixes)]
                    dex = not hits and _dex_has(z, prefixes)
            except (zipfile.BadZipFile, OSError):
                continue
            if hits:
                found.append(f'{rel}!{len(hits)} classes')
            elif dex:
                found.append(f'{rel}!dex')
        elif p.suffix == '.dex' and _dex_bytes_have(p.read_bytes(), prefixes):
            found.append(rel)
        elif p.suffix in COMPILED and _embedded_dex_has(p.read_bytes(), prefixes):
            found.append(rel)
    return found


def _embedded_dex_has(data, prefixes):
    """A vdex or oat file holds whole dex files after its own header."""
    off = data.find(b'dex\n0')
    while off >= 0:
        try:
            if _dex_bytes_have(data[off:], prefixes):
                return True
        except (IndexError, ValueError):
            pass
        off = data.find(b'dex\n0', off + 1)
    return False


def installed(room):
    """Files the dine-atl builds installed (meson's install logs), inside the room."""
    out = []
    for d in BUILD_DIRS:
        log = room.root / d / 'meson-logs' / 'install-log.txt'
        if log.is_file():
            for line in log.read_text().splitlines():
                if line.startswith(str(room.root) + '/'):
                    out.append(Path(line))
    return out


def art_cache(room):
    """The room's entries in ART's dex cache (names are the jar paths with / as @)."""
    key = str(room.root).strip('/').replace('/', '@') + '@'
    return [p for p in ART_CACHE.rglob('*') if p.is_file() and p.name.startswith(key)] if ART_CACHE.is_dir() else []


def dex_classes(data):
    """Descriptors of the classes a dex file defines (class_defs), not the ones it only references."""
    if data[:4] != b'dex\n' or len(data) < 0x70:
        return set()
    u32 = lambda off: int.from_bytes(data[off:off + 4], 'little')  # noqa: E731
    string_ids, type_ids = u32(0x3C), u32(0x44)
    defs_size, defs_off = u32(0x60), u32(0x64)
    out = set()
    for i in range(defs_size):
        type_idx = u32(defs_off + 32 * i)
        string_idx = u32(type_ids + 4 * type_idx)
        off = u32(string_ids + 4 * string_idx)
        while data[off] & 0x80:  # uleb128 length
            off += 1
        off += 1
        end = data.index(b'\0', off)
        out.add(data[off:end].decode('utf-8', 'replace'))
    return out


def _dex_bytes_have(data, prefixes):
    wanted = {'L' + p + ';' for p in prefixes}
    return any(d in wanted or d.split('$', 1)[0] + ';' in wanted for d in dex_classes(data))


def _dex_has(z, prefixes):
    return any(_dex_bytes_have(z.read(n), prefixes) for n in z.namelist() if n.endswith('.dex'))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def edit_settings(room, gone):
    """Lift the read denials of gone from every settings file that carries the guards."""
    rules = {f'Read(/{room.root}/{t})' for t in gone}
    paths = {str(room.root / t) for t in gone}
    for path in [room.root / '.claude/settings.local.json', room.dir / 'flag-settings.json',
                 *(Path(p) for p in room.config.get('run_settings', []))]:
        if not path.exists():
            continue
        s = json.loads(path.read_text())
        s['permissions']['deny'] = [r for r in s['permissions']['deny'] if r not in rules]
        fs = s['sandbox']['filesystem']
        fs['denyRead'] = [p for p in fs['denyRead'] if p not in paths]
        path.write_text(json.dumps(s, indent=2) + '\n')


def edit_exclude(room, gone):
    path = room.root / 'dine-atl' / '.git' / 'info' / 'exclude'
    drop = {'/' + t for t in gone}
    lines = path.read_text().splitlines()
    path.write_text(''.join(line + '\n' for line in lines if line not in drop))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('area')
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    room = Room(find_room(__file__))
    names = room.area_names()
    pending = [ar['name'] for ar in room.unswapped()]
    if a.area not in names:
        print(f'unknown area {a.area}; areas: {" ".join(names)}', file=sys.stderr)
        return 1
    if not pending or pending[0] != a.area:
        print(f'{a.area} is not the next area; next: {pending[0] if pending else "none"}', file=sys.stderr)
        return 1
    area = next(ar for ar in room.areas if ar['name'] == a.area)
    hashes = json.loads((room.dir / 'hashes.json').read_text())

    bad = []
    for ar in room.unswapped()[1:]:
        for t in ar['targets']:
            p = room.root / 'dine-atl' / t
            if not p.is_file() or sha(p) != hashes[t]:
                bad.append(t)
    if bad:
        print(f'later targets changed or missing ({len(bad)}):', *bad, sep='\n  ', file=sys.stderr)
        return 1
    print(f'later targets unchanged: {sum(len(ar["targets"]) for ar in room.unswapped()[1:])}')

    prefixes = classes_of(area['targets'])
    before = compiled_copies(room.root, prefixes)
    print(f'compiled copies of {len(prefixes)} classes before: {len(before)}', *before, sep='\n  ')
    tracked = set(subprocess.run(['git', '-C', str(room.root), 'ls-files'], capture_output=True, text=True).stdout.split())
    bad = [rel for rel in before if rel.split('!', 1)[0] in tracked]
    if bad:
        print('refusing: compiled copies in tracked files:', *bad, sep='\n  ', file=sys.stderr)
        return 1
    if a.dry_run:
        return 0

    for t in area['targets']:
        (room.root / 'dine-atl' / t).unlink(missing_ok=True)
    for f in installed(room) + art_cache(room):
        f.unlink(missing_ok=True)
    for d in BUILD_DIRS:
        shutil.rmtree(room.root / d, ignore_errors=True)
    for rel in before:
        (room.root / rel.split('!', 1)[0]).unlink(missing_ok=True)
    after = compiled_copies(room.root, prefixes)
    print(f'compiled copies after: {len(after)}', *after, sep='\n  ')
    if after:
        return 1

    full = ['dine-atl/' + t for t in area['targets']]
    edit_settings(room, full)
    edit_exclude(room, area['targets'])
    room.state['swapped'].append(a.area)
    (room.dir / 'state.json').write_text(json.dumps(room.state, indent=1) + '\n')
    st = subprocess.run(['git', '-C', str(room.root / 'dine-atl'), 'status', '--short'], capture_output=True,
                        text=True).stdout
    print(f'{a.area} open: {len(full)} targets deleted; dine-atl status lines: {len(st.splitlines())}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
