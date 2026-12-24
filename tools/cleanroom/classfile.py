# SPDX-License-Identifier: MIT
"""Reads Java class files: what skeleton.py, apidiff.py and private_names.py need of them."""
import struct
import zipfile
from pathlib import Path
from typing import NamedTuple

PUBLIC, PRIVATE, PROTECTED, STATIC, FINAL = 0x1, 0x2, 0x4, 0x8, 0x10
SYNCHRONIZED, VOLATILE, BRIDGE, VARARGS, TRANSIENT = 0x20, 0x40, 0x40, 0x80, 0x80
NATIVE, INTERFACE, ABSTRACT, STRICT = 0x100, 0x200, 0x400, 0x800
SYNTHETIC, ANNOTATION, ENUM, MANDATED = 0x1000, 0x2000, 0x4000, 0x8000

_SIZES = {7: 2, 8: 2, 9: 4, 10: 4, 11: 4, 12: 4, 15: 3, 16: 2, 17: 4, 18: 4, 19: 2, 20: 2}


class Member(NamedTuple):
    name: str
    desc: str
    flags: int
    signature: str | None
    throws: tuple
    constant: object   # the ConstantValue: int, float, str; None without one
    default: object    # an annotation element's default value; None without one
    annotations: tuple


class Inner(NamedTuple):
    outer: str | None  # None for a local or anonymous class
    name: str | None   # None for an anonymous class
    flags: int


class ClassFile(NamedTuple):
    name: str
    flags: int
    parent: str | None
    interfaces: tuple
    signature: str | None
    source: str | None
    fields: tuple
    methods: tuple
    inners: dict        # binary name -> Inner, of every nested class the file names
    local: bool         # declared in a method, or anonymous
    refs: frozenset     # (class, name, descriptor) of the fields and methods the code uses
    types: frozenset    # binary names of the classes the constant pool names
    annotations: tuple


def _pool(data):
    count, = struct.unpack_from('>H', data, 8)
    pool, pos, i = [None] * count, 10, 1
    while i < count:
        tag = data[pos]
        pos += 1
        if tag == 1:
            size, = struct.unpack_from('>H', data, pos)
            raw = data[pos + 2:pos + 2 + size]
            pool[i] = (1, _mutf8(raw))
            pos += 2 + size
        elif tag in (3, 4):
            pool[i] = (tag, struct.unpack_from('>i' if tag == 3 else '>f', data, pos)[0])
            pos += 4
        elif tag in (5, 6):
            pool[i] = (tag, struct.unpack_from('>q' if tag == 5 else '>d', data, pos)[0])
            pos += 8
            i += 1
        else:
            size = _SIZES[tag]
            pool[i] = (tag, *(struct.unpack_from('>HH', data, pos) if size == 4 else
                              struct.unpack_from('>BH', data, pos) if size == 3 else
                              struct.unpack_from('>H', data, pos)))
            pos += size
        i += 1
    return pool, pos


def _mutf8(raw):
    try:
        return raw.decode('utf-8')
    except UnicodeDecodeError:
        return (raw.replace(b'\xc0\x80', b'\0').decode('utf-8', 'surrogatepass')
                .encode('utf-16', 'surrogatepass').decode('utf-16', 'surrogatepass'))


def parse(data):
    pool, pos = _pool(data)

    def utf(i):
        return pool[i][1] if i else None

    def cls(i):
        return utf(pool[i][1]) if i else None

    def attributes(pos):
        out = {}
        count, = struct.unpack_from('>H', data, pos)
        pos += 2
        for _ in range(count):
            name, size = struct.unpack_from('>HI', data, pos)
            out[utf(name)] = data[pos + 6:pos + 6 + size]
            pos += 6 + size
        return out, pos

    def signature(attrs):
        raw = attrs.get('Signature')
        return utf(struct.unpack('>H', raw)[0]) if raw else None

    def annotations(attrs):
        out = []
        for key in ('RuntimeVisibleAnnotations', 'RuntimeInvisibleAnnotations'):
            raw = attrs.get(key)
            if raw:
                at = 2
                for _ in range(struct.unpack_from('>H', raw)[0]):
                    text, at = _annotation(raw, at, pool, utf)
                    out.append(text)
        return tuple(out)

    def members(pos):
        out = []
        count, = struct.unpack_from('>H', data, pos)
        pos += 2
        for _ in range(count):
            flags, name, desc = struct.unpack_from('>HHH', data, pos)
            attrs, pos = attributes(pos + 6)
            constant = None
            if 'ConstantValue' in attrs:
                entry = pool[struct.unpack('>H', attrs['ConstantValue'])[0]]
                constant = utf(entry[1]) if entry[0] == 8 else entry[1]
            throws = ()
            if 'Exceptions' in attrs:
                raw = attrs['Exceptions']
                throws = tuple(cls(i) for i in struct.unpack_from(f'>{len(raw) // 2 - 1}H', raw, 2))
            if 'Synthetic' in attrs:
                flags |= SYNTHETIC
            default = _element(attrs['AnnotationDefault'], 0, pool, utf)[0] if 'AnnotationDefault' in attrs else None
            out.append(Member(utf(name), utf(desc), flags, signature(attrs), throws, constant, default,
                              annotations(attrs)))
        return tuple(out), pos

    flags, this, parent, count = struct.unpack_from('>HHHH', data, pos)
    pos += 8
    interfaces = tuple(cls(i) for i in struct.unpack_from(f'>{count}H', data, pos))
    fields, pos = members(pos + 2 * count)
    methods, pos = members(pos)
    attrs, _ = attributes(pos)
    inners = {}
    raw = attrs.get('InnerClasses', b'\0\0')
    for i in range(struct.unpack_from('>H', raw)[0]):
        inner, outer, name, inner_flags = struct.unpack_from('>HHHH', raw, 2 + 8 * i)
        inners[cls(inner)] = Inner(cls(outer), utf(name), inner_flags)
    refs, types = set(), set()
    for entry in pool:
        if entry and entry[0] in (9, 10, 11):
            name, desc = pool[entry[2]][1:]
            refs.add((cls(entry[1]), utf(name), utf(desc)))
        elif entry and entry[0] == 7:
            types.add(utf(entry[1]).lstrip('[').removeprefix('L').removesuffix(';'))
    this = cls(this)
    own = inners.get(this)
    if 'Synthetic' in attrs:
        flags |= SYNTHETIC
    source = utf(struct.unpack('>H', attrs['SourceFile'])[0]) if 'SourceFile' in attrs else None
    return ClassFile(this, flags, cls(parent), interfaces, signature(attrs), source, fields, methods, inners,
                     'EnclosingMethod' in attrs or bool(own and (own.outer is None or own.name is None)),
                     frozenset(refs), frozenset(types), annotations(attrs))


def _annotation(raw, at, pool, utf):
    """('Lpkg/Name;', {element: value}) at raw[at:], and where it ends."""
    kind, count = struct.unpack_from('>HH', raw, at)
    at += 4
    values = {}
    for _ in range(count):
        name, = struct.unpack_from('>H', raw, at)
        values[utf(name)], at = _element(raw, at + 2, pool, utf)
    return (utf(kind), tuple(values.items())), at


def _element(raw, at, pool, utf):
    tag = chr(raw[at])
    at += 1
    if tag == 'e':
        kind, name = struct.unpack_from('>HH', raw, at)
        return ('enum', utf(kind), utf(name)), at + 4
    if tag == '@':
        return _annotation(raw, at, pool, utf)
    if tag == '[':
        count, = struct.unpack_from('>H', raw, at)
        at, items = at + 2, []
        for _ in range(count):
            item, at = _element(raw, at, pool, utf)
            items.append(item)
        return tuple(items), at
    index, = struct.unpack_from('>H', raw, at)
    return pool[index][1], at + 2


def read_jar(path):
    """binary name -> ClassFile"""
    with zipfile.ZipFile(path) as z:
        return {c.name: c for c in (parse(z.read(n)) for n in z.namelist() if n.endswith('.class'))}


def top_level(classes, name):
    """The top-level class that holds name, over every nesting."""
    while True:
        c = classes.get(name)
        inner = c.inners.get(name) if c else None
        if c is None or not (inner or c.local):
            return name
        name = inner.outer if inner and inner.outer else name.rsplit('$', 1)[0]


def source_path(c):
    """The class's source file under its source root."""
    return str(Path(c.name).parent / (c.source or ''))
