#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Public and protected members that classes of an old jar offer and those of a new one lack.

apidiff.py OLD.jar NEW.jar (--lane LANE | --classes REGEX)
A member the new class inherits is not missing. Also prints narrower access, a changed static, a new final or
abstract, thrown types that changed and classes that lost a parent. Exit 1 when it finds any.
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import classfile as cf  # noqa: E402
from compiled import class_prefixes  # noqa: E402
from lanetable import lane_targets  # noqa: E402

VISIBLE = cf.PUBLIC | cf.PROTECTED


def visible(classes, name):
    """Public or protected in every class it is nested in."""
    while name in classes:
        inner = classes[name].inners.get(name)
        if classes[name].local or not (inner.flags if inner else classes[name].flags) & VISIBLE:
            return False
        if not inner:
            return True
        name = inner.outer
    return False


def lineage(classes, name):
    out, queue = [], [name]
    while queue:
        c = classes.get(queue.pop(0))
        for parent in (c.parent, *c.interfaces) if c else ():
            if parent and parent not in out:
                out.append(parent)
                queue.append(parent)
    return out


def members(c):
    return {(m.name, m.desc): m for m in c.fields + c.methods if m.flags & VISIBLE and not m.flags & cf.SYNTHETIC}


def flags(classes, name):
    inner = classes[name].inners.get(name)
    return inner.flags if inner else classes[name].flags


def stricter(old, new):
    """What the flags take away from a caller or a subclass."""
    if old & cf.PUBLIC and not new & cf.PUBLIC:
        return 'not public'
    if old & VISIBLE and not new & VISIBLE:
        return 'neither public nor protected'
    if old & cf.ENUM:  # final or not by its constants' bodies; nobody can extend it
        return None
    return next((word for bit, word in ((cf.FINAL, 'final'), (cf.ABSTRACT, 'abstract')) if new & ~old & bit), None)


def diff(old, new, wanted):
    out = []
    for name in sorted(n for n in old if wanted(n) and visible(old, n)):
        if name not in new:
            out.append((name, 'class', 'missing'))
            continue
        now = stricter(flags(old, name), flags(new, name))
        if now:
            out.append((name, 'class', f'now {now}'))
        lost = set(lineage(old, name)) - set(lineage(new, name))
        out += [(name, 'parent', p) for p in sorted(lost)]
        offered = {}
        for parent in reversed(lineage(new, name)):
            if parent in new:
                offered |= {k: m for k, m in members(new[parent]).items() if k[0] != '<init>'}
        offered |= members(new[name])
        for key, m in sorted(members(old[name]).items()):
            if key not in offered:
                out.append((name, 'member', ' '.join(key)))
            elif (m.flags ^ offered[key].flags) & cf.STATIC:
                out.append((name, 'static', ' '.join(key)))
            elif stricter(m.flags, offered[key].flags):
                out.append((name, 'access', f'{" ".join(key)}: now {stricter(m.flags, offered[key].flags)}'))
            elif m.constant != offered[key].constant:
                out.append((name, 'constant', f'{key[0]}: {m.constant!r}, now {offered[key].constant!r}'))
            elif set(m.throws) != set(offered[key].throws):
                out.append((name, 'throws', ' '.join(key)))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('old')
    ap.add_argument('new')
    which = ap.add_mutually_exclusive_group(required=True)
    which.add_argument('--lane')
    which.add_argument('--classes')
    a = ap.parse_args()
    if a.lane:
        prefixes = class_prefixes(lane_targets(a.lane))
        found = diff(cf.read_jar(a.old), cf.read_jar(a.new), lambda n: n.split('$', 1)[0] in prefixes)
    else:
        rx = re.compile(a.classes)
        found = diff(cf.read_jar(a.old), cf.read_jar(a.new), rx.search)
    for row in found:
        print(*row, sep='\t')
    return bool(found)


if __name__ == '__main__':
    sys.exit(main())
