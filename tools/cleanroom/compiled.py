# SPDX-License-Identifier: MIT
"""Finds compiled copies of source files: classes in class, jar, apk and dex files, C functions in objects,
archives and libraries."""
import io
import os
import re
import zipfile
from pathlib import Path

ARCHIVES = ('.jar', '.apk', '.zip')
# Files that hold whole dex files after a header of their own.
EMBEDDED = ('.vdex', '.odex', '.oat', '.art')
ROOTS = ('src/api-impl/', 'src/test-runner/', 'src/ghax/', 'src/gstub/', 'libcore/ojluni/src/main/java/')
# bionic_translation's linker and libc, which every room needs, have functions of these names of their own.
NOT_OURS = {'android_log_printf', 'apply_path_overrides'}
C_FUNCTION = re.compile(r'^(?!static\b|typedef\b|return\b|else\b)[A-Za-z_][\w \t*]*?\b(\w+)\s*\([^;{]*\)\s*\{', re.M)


def class_prefixes(targets):
    """a/b/C for each Java target: its classes are a/b/C and a/b/C$..."""
    return {t[len(root):-len('.java')] for t in targets if t.endswith('.java') for root in ROOTS if t.startswith(root)}


def c_functions(targets, atl):
    """Functions with external linkage that the C targets define."""
    out = set()
    for t in targets:
        if t.endswith(('.c', '.m', '.cpp')):
            out |= {n for n in C_FUNCTION.findall((atl / t).read_text(errors='replace').replace('extern "C" ', '')) if len(n) >= 8 and n not in NOT_OURS}
    return out


def dex_classes(data):
    """Descriptors of the classes a dex file defines (class_defs), not the ones it only references."""
    if data[:4] != b'dex\n' or len(data) < 0x70:
        return set()

    def u32(off):
        return int.from_bytes(data[off:off + 4], 'little')
    string_ids, type_ids, size, defs = u32(0x3C), u32(0x44), u32(0x60), u32(0x64)
    out = set()
    for i in range(size):
        off = u32(string_ids + 4 * u32(type_ids + 4 * u32(defs + 32 * i)))
        while data[off] & 0x80:  # uleb128 length
            off += 1
        out.add(data[off + 1:data.index(b'\0', off + 1)].decode('utf-8', 'replace'))
    return out


def _dex_has(data, prefixes):
    return any(d[1:-1].split('$', 1)[0] in prefixes for d in dex_classes(data))


def _embedded_dex_has(data, prefixes):
    off = data.find(b'dex\n0')
    while off >= 0:
        try:
            if _dex_has(data[off:], prefixes):
                return True
        except (IndexError, ValueError):
            pass
        off = data.find(b'dex\n0', off + 1)
    return False


def _archive_has(file, prefixes):
    """An archive that can't be read counts as a finding: nothing shows that it is clean."""
    try:
        with zipfile.ZipFile(file) as z:
            for n in z.namelist():
                if n.endswith('.class') and n.removesuffix('.class').split('$', 1)[0] in prefixes:
                    return True
                if n.endswith('.dex') and _dex_has(z.read(n), prefixes):
                    return True
                if n.endswith(ARCHIVES) and _archive_has(io.BytesIO(z.read(n)), prefixes):
                    return True
        return False
    except (zipfile.BadZipFile, RuntimeError, NotImplementedError):
        return True


def _holds(path, prefixes, functions):
    if path.suffix == '.class':
        name = path.as_posix().removesuffix('.class').split('$', 1)[0]
        return any(name.endswith('/' + p) for p in prefixes)
    if path.suffix in ARCHIVES:
        return _archive_has(path, prefixes)
    data = path.read_bytes()
    if data[:4] == b'dex\n':
        return _dex_has(data, prefixes)
    if path.suffix in EMBEDDED:
        return _embedded_dex_has(data, prefixes)
    if data[:4] in (b'\x7fELF', b'\xcf\xfa\xed\xfe') or data[:8] == b'!<arch>\n':
        # whole symbol-table strings; Mach-O puts an underscore first
        names = {f.encode() for f in functions}
        return not (names | {b'_' + n for n in names}).isdisjoint(data.split(b'\0'))
    return False


def copies(root, targets, atl, skip=()):
    """Files under root, outside skip, that hold compiled code of the targets."""
    prefixes, functions = class_prefixes(targets), c_functions(targets, atl)
    skip = {os.path.join(root, s) for s in skip}
    out = []
    for folder, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d != '.git' and os.path.join(folder, d) not in skip]
        for name in files:
            path = Path(folder, name)
            if path.is_file() and not path.is_symlink() and _holds(path, prefixes, functions):
                out.append(str(path))
    return sorted(out)
