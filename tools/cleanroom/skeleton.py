#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Skeletons of a lane's files for its room: what other files use of them, and nothing else. Dirty side.

skeleton.py --lane LANE --out DIR    writes them under DIR, as paths of the lane's repo; prints what it kept by exception.
- Java: the public and protected members, and the other ones a file outside the lane uses, with throwing
  bodies, sorted by name. Read from the class files of the last build, never from the source.
- C headers: the prototypes, types and macros a file outside the lane uses. A macro with parameters keeps
  its name and parameters only; a struct others only point to becomes a forward declaration.
- Other text files: empty, so that the build finds them. Binary files: left out.
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import classfile as cf  # noqa: E402
from lanetable import ART, ATL, OJLUNI, REAL, lane_repo, lane_targets  # noqa: E402

BUILD = REAL / 'out/linux/build/dine-atl/src'
# source root -> the jar built from it
JARS = {'src/api-impl': BUILD / 'api-impl/hax.jar', 'src/test-runner': BUILD / 'test-runner/test_runner.jar',
        'src/ghax': BUILD / 'ghax/ghax.jar', 'src/gstub': BUILD / 'gstub/gstub.jar'}
BOOT = [REAL / 'out/linux/prefix/lib/java' / f'{n}_classes.jar' for n in ('core-all', 'core-junit', 'junit-runner')]
# The same for lane A. core-all has libcore's other source roots too: their files get a wrong path here, which nobody reads.
ART_BUILD = {'atl': ART, 'jars': {OJLUNI: BOOT[0]}, 'boot': [], 'others': (ATL / 'src', ATL / 'tests', REAL / 'native')}
JNI_LIST = 'src/jni_calls/jni_calls.list'
THROW = 'throw new RuntimeException("not written yet");'
LAMBDA_PROXY = f'{OJLUNI}/java/lang/invoke/LambdaProxy.java'
LAMBDA_PROXY_TEXT = f"""package java.lang.invoke;

final class LambdaProxy {{
    static CallSite makeCallSite(MethodHandles.Lookup caller, String samName,
            MethodType invokedType, MethodHandle implMethod, Class<?>[] markers)
            throws LambdaConversionException {{
        {THROW}
    }}
}}
"""

PRIMITIVES = {'Z': 'boolean', 'B': 'byte', 'C': 'char', 'S': 'short', 'I': 'int', 'J': 'long', 'F': 'float',
              'D': 'double', 'V': 'void'}
ZERO = {'boolean': 'false', 'char': "'\\0'", 'byte': '(byte) 0', 'short': '(short) 0', 'int': '0', 'long': '0L',
        'float': '0f', 'double': '0d'}
BOXES = {'boolean': 'Boolean', 'char': 'Character', 'byte': 'Byte', 'short': 'Short', 'int': 'Integer',
         'long': 'Long', 'float': 'Float', 'double': 'Double'}
MEMBER_ANNOTATIONS = {'Ljava/lang/Deprecated;', 'Ljava/lang/SafeVarargs;', 'Ldalvik/annotation/optimization/FastNative;',
                      'Ldalvik/annotation/optimization/CriticalNative;'}
CLASS_ANNOTATIONS = {'Ljava/lang/Deprecated;', 'Ljava/lang/annotation/Retention;', 'Ljava/lang/annotation/Target;',
                     'Ljava/lang/annotation/Documented;', 'Ljava/lang/annotation/Inherited;',
                     'Ljava/lang/annotation/Repeatable;'}


def descriptor_types(desc):
    """The parameter and return descriptors of a method descriptor, or a field's one."""
    return re.findall(r'\[*(?:[ZBCSIJFDV]|L[^;]+;)', desc)


def package(name):
    return name.rpartition('/')[0]


class World:
    """The classes of the build, and which members the files outside the lane use."""

    def __init__(self, targets, atl=ATL, jars=JARS, boot=BOOT):
        self.targets = set(targets)
        self.classes, self.files, self.boot = {}, {}, {}
        for root, jar in jars.items():
            for name, c in cf.read_jar(jar).items():
                self.classes[name] = c
                self.files[name] = f'{root}/{cf.source_path(c)}'
        for jar in boot:
            self.boot.update(cf.read_jar(jar))
        self.names = {name: {(m.name, m.desc) for m in c.fields + c.methods}
                      for name, c in (self.boot | self.classes).items()}
        self._ancestors = {}
        self.atl = atl
        self.used = set()       # (class, name, descriptor)
        self.used_types = set()
        self.words = {}         # package -> the words of its files outside the lane
        self.exceptions = []
        self._outside_classes()
        self._jni_list()
        self.natives, self.c_words = self._c_names()

    def get(self, name):
        return self.classes.get(name) or self.boot.get(name)

    def ancestors(self, name):
        """name's superclasses and interfaces, nearest first."""
        if name in self._ancestors:
            return self._ancestors[name]
        seen, queue = [], [name]
        while queue:
            c = self.get(queue.pop(0))
            for parent in (c.parent, *c.interfaces) if c else ():
                if parent and parent not in seen:
                    seen.append(parent)
                    queue.append(parent)
        self._ancestors[name] = seen
        return seen

    def declaring(self, name, member, desc):
        """The class that declares the member a reference through name reaches."""
        for owner in [name, *self.ancestors(name)]:
            if (member, desc) in self.names.get(owner, ()):
                return owner
        return None

    def _outside_classes(self):
        for name, c in self.classes.items():
            if self.files[name] in self.targets:
                if self.files.get(c.parent) != self.files[name]:
                    self.used |= {ref for ref in c.refs if ref[:2] == (c.parent, '<init>')}
                continue
            self.used_types |= c.types
            for m in c.fields + c.methods:
                self.used_types |= {t.lstrip('[')[1:-1] for t in descriptor_types(m.desc) if t.endswith(';')}
            for ref in c.refs:
                owner = self.declaring(*ref)
                if owner:
                    self.used.add((owner, *ref[1:]))
            for parent in self.ancestors(name):
                self.used |= {(parent, *key) for key in self.names[name] & self.names.get(parent, set())
                              if '(' in key[1]}
        # javac inlines a constant and leaves no reference to it
        packages = {package(name) for name, path in self.files.items() if path in self.targets}
        for name, path in {(package(n), p) for n, p in self.files.items() if p not in self.targets}:
            if name in packages and (self.atl / path).is_file():
                text = (self.atl / path).read_text(errors='replace')
                self.words.setdefault(name, set()).update(re.findall(r'\w+', text))

    def _jni_list(self):
        path = self.atl / JNI_LIST
        owner = None
        for line in path.read_text().splitlines() if path.is_file() else ():
            line = line.split('#')[0].rstrip()
            if not line:
                continue
            if not line[0].isspace():
                owner = self._binary_name(line.split()[0])
                if owner:
                    self.used_types.add(owner)
                continue
            words = line.split()
            field = words[0] == 'field'
            member = re.split(r'[\s(]', words[1] if field else line.strip())[0]
            # a constructor is listed under its class's simple name or new
            for cls in [owner, *self.ancestors(owner)] if owner else ():
                c = self.classes.get(cls)
                for m in (c.fields if field else c.methods) if c else ():
                    simple = cls.rsplit('/', 1)[-1].rsplit('$', 1)[-1]
                    if m.name == member or m.name == '<init>' and member in (simple, 'new', '<init>') and cls == owner:
                        self.used.add((cls, m.name, m.desc))

    def _binary_name(self, dotted):
        name = dotted.replace('.', '/')
        while name not in self.classes:
            head, sep, tail = name.rpartition('/')
            if not sep:
                return None
            name = f'{head}${tail}'
        return name

    def _c_names(self):
        """(JNI functions that C outside the lane defines, every word of that C)"""
        out = set()
        for path in (self.atl / 'src').rglob('*'):
            rel = path.relative_to(self.atl).as_posix()
            if path.suffix in ('.c', '.m', '.cpp') and rel not in self.targets:
                out |= set(re.findall(r'\w+', path.read_text(errors='replace')))
        return {w for w in out if w.startswith('Java_')}, out

    def native_elsewhere(self, cls, m):
        def mangle(text):
            return ''.join(ch if ch.isalnum() and ch.isascii() else {'/': '_', '_': '_1', ';': '_2', '[': '_3'}.get(
                ch, f'_0{ord(ch):04x}') for ch in text)
        short = f'Java_{mangle(cls)}_{mangle(m.name)}'
        return short in self.natives or f'{short}__{mangle(m.desc[1:].split(")")[0])}' in self.natives

    def wanted(self, name, m):
        """Whether the skeleton of class name holds member m."""
        if m.flags & cf.SYNTHETIC or m.name == '<clinit>':
            return False
        if (name, m.name, m.desc) in self.used or m.flags & cf.NATIVE and self.native_elsewhere(name, m):
            return True
        # the generated JNI header has private constants too
        if m.constant is not None and f"{re.sub(r'[/$]', '_', name)}_{m.name}" in self.c_words:
            return True
        if m.flags & cf.PRIVATE:
            return False
        if m.flags & (cf.PUBLIC | cf.PROTECTED):
            return True
        if m.constant is not None and m.name in self.words.get(package(name), ()):
            return True
        if m.name == '<init>' or '(' not in m.desc:
            return False
        # it implements or overrides one that others see
        for parent in self.ancestors(name):
            if (m.name, m.desc) in self.names.get(parent, ()):
                p = next(p for p in self.get(parent).methods if (p.name, p.desc) == (m.name, m.desc))
                if not p.flags & cf.PRIVATE and (self.files.get(parent) not in self.targets or self.wanted(parent, p)):
                    return True
        return False

    def headers(self):
        """Names of the JNI headers javac makes for the lane's classes."""
        return {re.sub(r'[/$]', '_', name) + '.h' for name, path in self.files.items() if path in self.targets}


class JavaFile:
    """One source file of the lane, written from its class files."""

    def __init__(self, world, path):
        self.w, self.path = world, path
        self.classes = {n: c for n, c in world.classes.items() if world.files[n] == path}
        self.package = package(next(iter(self.classes)))
        self.kept = {}
        self._keep()
        self.children = {n: [] for n in self.kept}
        for n in self.kept:
            outer = self._outer(n)
            if outer:
                self.children[outer].append(n)
        self._names()

    def _outer(self, name):
        inner = self.classes[name].inners.get(name)
        return inner.outer if inner else None

    def flags(self, name):
        """The declared modifiers: a nested class's own flags lack private, protected and static."""
        c = self.classes[name]
        inner = c.inners.get(name)
        return inner.flags if inner else c.flags

    def _members(self, name):
        c = self.classes[name]
        keep = [m for m in c.fields + c.methods if self.w.wanted(name, m)]
        if c.flags & cf.ENUM:
            keep = [m for m in keep if m.name != '<init>' and not (m.flags & cf.ENUM)
                    and (m.name, m.desc.split(')')[0]) not in (('values', '('), ('valueOf', '(Ljava/lang/String;'))]
        return keep

    def _keep(self):
        stem = Path(self.path).stem
        queue = []
        for name, c in self.classes.items():
            flags, simple = self.flags(name), name.rsplit('/', 1)[-1]
            if c.local or c.flags & cf.SYNTHETIC:
                continue
            hidden = not flags & (cf.PUBLIC | cf.PROTECTED)
            if simple == stem or not hidden or name in self.w.used_types and not flags & cf.PRIVATE:
                queue.append(name)
        nested_out = [n for n in queue if self._outer(n) and self._hidden_outer(n, queue)]
        queue = [n for n in queue if n not in nested_out]
        first = set(queue)
        while queue:
            name = queue.pop()
            if name in self.kept:
                continue
            if name not in first:
                self.w.exceptions.append(f'{self.path}: {name} is kept, a kept declaration names it')
            c = self.classes[name]
            self.kept[name] = self._members(name)
            named = {c.parent, *c.interfaces, self._outer(name)} | self._types(c.signature)
            for m in self.kept[name]:
                named |= {t.lstrip('[')[1:-1] for t in descriptor_types(m.desc) if t.endswith(';')}
                named |= {*m.throws} | self._types(m.signature)
            queue += [n for n in named if n in self.classes and n not in self.kept and not self.classes[n].local]

    def _hidden_outer(self, name, queue):
        """A public class nested in one that is left out."""
        outer = self._outer(name)
        while outer:
            if outer not in queue:
                return True
            outer = self._outer(outer)
        return False

    @staticmethod
    def _types(signature):
        """Binary names in a generic signature; an Outer<..>.Inner form gives only Outer."""
        return set(re.findall(r'L([\w/$-]+)', signature or ''))

    def _names(self):
        """Which classes the file can import: not those a nested or inherited class hides."""
        self.hidden = {n.rsplit('/', 1)[-1].rsplit('$', 1)[-1] for n in self.classes}
        for name in self.classes:
            for parent in self.w.ancestors(name):
                c = self.w.get(parent)
                if c:
                    self.hidden |= {i.name for i in c.inners.values() if i.name and i.outer in (parent, None)}
                for m in re.finditer(r'(?:^<|;)(\w+):', (c.signature or '') if c else ''):
                    self.hidden.add(m.group(1))
        self.imports = {}

    # types

    def type_name(self, binary):
        nest, top = [], binary
        while True:
            c = self.w.get(top)
            inner = c.inners.get(top) if c else None
            if not inner or not inner.outer:
                break
            nest.insert(0, inner.name)
            top = inner.outer
        simple = top.rsplit('/', 1)[-1]
        own = self.classes.get(top)
        if own is None:
            taken = self.imports.setdefault(simple, top)
            neighbour = f'{self.package}/{simple}'
            if (simple in self.hidden or taken != top or package(top) != self.package and self.w.get(neighbour)):
                if taken == top:
                    del self.imports[simple]
                simple = top.replace('/', '.')
        return '.'.join([simple, *nest])

    def type(self, text):
        """A descriptor or signature type as Java."""
        out, pos = self._type(text, 0)
        assert pos == len(text), text
        return out

    def _type(self, s, i):
        if s[i] == '[':
            inner, i = self._type(s, i + 1)
            return inner + '[]', i
        if s[i] == 'T':
            end = s.index(';', i)
            return s[i + 1:end], end + 1
        if s[i] != 'L':
            return PRIMITIVES[s[i]], i + 1
        m = re.compile(r'[\w/$-]+').match(s, i + 1)
        binary, i = m.group(0), m.end()
        name, args = self.type_name(binary), ''
        while True:
            if s[i] == '<':
                items, i = [], i + 1
                while s[i] != '>':
                    if s[i] == '*':
                        items.append('?')
                        i += 1
                        continue
                    wild = {'+': '? extends ', '-': '? super '}.get(s[i], '')
                    item, i = self._type(s, i + bool(wild))
                    items.append(wild + item)
                args += f'<{", ".join(items)}>'
                i += 1
            elif s[i] == '.':
                m = re.compile(r'[\w$-]+').match(s, i + 1)
                args += '.' + m.group(0)
                i = m.end()
            else:
                return name + args, i + 1

    def _type_params(self, s):
        """(<T extends X> or empty, rest of the signature)"""
        if not s.startswith('<'):
            return '', s
        i, out = 1, []
        while s[i] != '>':
            end = s.index(':', i)
            name, bounds, i = s[i:end], [], end
            while s[i] == ':':
                i += 1
                if s[i] == ':':
                    continue
                bound, i = self._type(s, i)
                bounds.append(bound)
            bounds = [b for b in bounds if b != 'Object']
            out.append(name + (' extends ' + ' & '.join(bounds) if bounds else ''))
        return f'<{", ".join(out)}>', s[i + 1:]

    # declarations

    def literal(self, m):
        kind, v = self.type(m.desc), m.constant
        if kind == 'boolean':
            return 'true' if v else 'false'
        if kind in ('String', 'java.lang.String'):
            return '"' + ''.join(self._char(ch, '"') for ch in v) + '"'
        if kind == 'char':
            return "'" + self._char(chr(v), "'") + "'"
        if kind in ('float', 'double'):
            box = BOXES[kind]
            if v != v:
                return f'{box}.NaN'
            if v in (float('inf'), float('-inf')):
                return f'{box}.{"POSITIVE" if v > 0 else "NEGATIVE"}_INFINITY'
            return f'{v!r}{"f" if kind == "float" else "d"}'
        return f'{v}L' if kind == 'long' else str(v)

    @staticmethod
    def _char(ch, quote):
        if ch in (quote, '\\'):
            return '\\' + ch
        if ' ' <= ch <= '~':
            return ch
        plain = {'\n': '\\n', '\t': '\\t', '\r': '\\r', '\0': '\\0'}.get(ch)
        if plain:
            return plain
        raw = ch.encode('utf-16-be', 'surrogatepass')
        return ''.join(f'\\u{raw[i]:02x}{raw[i + 1]:02x}' for i in range(0, len(raw), 2))

    def annotation_value(self, v):
        if isinstance(v, tuple) and v[:1] == ('enum',):
            return f'{self.type(v[1])}.{v[2]}'
        if isinstance(v, tuple):
            return '{' + ', '.join(map(self.annotation_value, v)) + '}'
        if isinstance(v, str):
            return self.type(v) + '.class' if re.fullmatch(r'\[*L[\w/$]+;', v) else \
                '"' + ''.join(self._char(ch, '"') for ch in v) + '"'
        return str(v)

    def annotations(self, found, wanted, pad):
        out = []
        for name, values in found:
            if name in wanted:
                args = ', '.join(f'{k} = {self.annotation_value(v)}' for k, v in values)
                out.append(f'{pad}@{self.type(name)}{f"({args})" if args else ""}\n')
        return ''.join(out)

    @staticmethod
    def modifiers(flags, drop=0):
        flags &= ~drop
        table = [(cf.PUBLIC, 'public'), (cf.PROTECTED, 'protected'), (cf.PRIVATE, 'private'),
                 (cf.ABSTRACT, 'abstract'), (cf.STATIC, 'static'), (cf.FINAL, 'final'), (cf.NATIVE, 'native')]
        return ''.join(word + ' ' for bit, word in table if flags & bit)

    def field(self, cls, m, pad):
        interface = self.classes[cls].flags & cf.INTERFACE
        value = ''
        if m.constant is not None:
            value = f' = {self.literal(m)}'
        elif m.flags & cf.FINAL and (m.flags & cf.STATIC or self.classes[cls].flags & cf.ENUM):
            kind = self.type(m.desc)
            # not a constant expression: javac must not inline it
            value = f' = {BOXES[kind]}.valueOf({ZERO[kind]})' if kind in BOXES else ' = null'
        words = '' if interface else self.modifiers(m.flags, cf.NATIVE | cf.ABSTRACT)
        return (self.annotations(m.annotations, MEMBER_ANNOTATIONS, pad)
                + f'{pad}{words}{self.type(m.signature or m.desc)} {m.name}{value};\n')

    def _is_inner(self, name):
        """A nested class with an outer instance."""
        c = self.w.get(name)
        inner = c.inners.get(name) if c else None
        return bool(inner and inner.outer and not inner.flags & (cf.STATIC | cf.INTERFACE | cf.ENUM))

    def _params(self, cls, m):
        """(type parameters, parameter types, return type, thrown types) as Java."""
        generic, text = self._type_params(m.signature or m.desc)
        i, params = 1, []
        while text[i] != ')':
            one, i = self._type(text, i)
            params.append(one)
        result, i = self._type(text, i + 1)
        throws = []
        while i < len(text):
            one, i = self._type(text, i + 1)
            throws.append(one)
        if m.name == '<init>' and self._is_inner(cls) and len(params) == len(descriptor_types(m.desc)) - 1 \
                and not m.signature:
            params = params[1:]
        return generic, params, result, throws or [self.type_name(t) for t in m.throws]

    def constructor_call(self, cls):
        """super(...) for a parent without a constructor that takes nothing."""
        parent = self.classes[cls].parent
        c = self.w.get(parent)
        if parent in self.kept:
            constructors = [m for m in self.kept[parent] if m.name == '<init>']
            if not constructors:
                return ''
        elif c is None:
            return ''
        else:
            targeted = self.w.files.get(parent) in self.w.targets
            other = JavaFile(self.w, self.w.files[parent]) if targeted else None
            near = package(parent) == self.package
            constructors = [m for m in (other.kept.get(parent, []) if other else c.methods) if m.name == '<init>'
                            and not m.flags & (cf.PRIVATE | cf.SYNTHETIC)
                            and (near or m.flags & (cf.PUBLIC | cf.PROTECTED))]
        skip = self._is_inner(parent)

        def arguments(m):
            return descriptor_types(m.desc.split(')')[0][1:])[skip:]
        best = min(constructors, key=lambda m: (bool(m.throws), len(arguments(m))), default=None)
        if best is None or not arguments(best):
            return ''
        values = []
        for t in arguments(best):
            kind = self.type(t)
            values.append(ZERO.get(kind) or f'({kind}) null')
        return f'super({", ".join(values)}); '

    def method(self, cls, m, pad):
        interface = self.classes[cls].flags & cf.INTERFACE
        generic, params, result, throws = self._params(cls, m)
        if m.flags & cf.VARARGS and params:
            params[-1] = params[-1].removesuffix('[]') + '...'
        args = ', '.join(f'{p} p{i}' for i, p in enumerate(params))
        head = self.annotations(m.annotations, MEMBER_ANNOTATIONS, pad)
        enum = self.classes[cls].flags & cf.ENUM
        words = self.modifiers(m.flags, cf.ABSTRACT if enum else 0)
        if interface:
            words = 'static ' if m.flags & cf.STATIC else '' if m.flags & cf.ABSTRACT else 'default '
        words += generic + ' ' if generic else ''
        tail = f' throws {", ".join(throws)}' if throws else ''
        if m.name == '<init>':
            simple = cls.rsplit('/', 1)[-1].rsplit('$', 1)[-1]
            return f'{head}{pad}{words}{simple}({args}){tail} {{ {self.constructor_call(cls)}{THROW} }}\n'
        if self.classes[cls].flags & cf.ANNOTATION:
            default = f' default {self.annotation_value(m.default)}' if m.default is not None else ''
            return f'{head}{pad}{result} {m.name}(){default};\n'
        body = ';' if m.flags & (cf.ABSTRACT | cf.NATIVE) and not enum else f' {{ {THROW} }}'
        return f'{head}{pad}{words}{result} {m.name}({args}){tail}{body}\n'

    def body(self, name, pad=''):
        c, flags = self.classes[name], self.flags(name)
        simple = name.rsplit('/', 1)[-1].rsplit('$', 1)[-1] if self._outer(name) else name.rsplit('/', 1)[-1]
        generic, rest = self._type_params(c.signature or '')
        supers, i = [], 0
        while i < len(rest):
            one, i = self._type(rest, i)
            supers.append(one)
        supers = supers or [self.type_name(n) for n in (c.parent, *c.interfaces)]
        parent, interfaces = supers[0], supers[1:]
        outer = self._outer(name)
        drop = cf.NATIVE
        if outer and self.classes[outer].flags & cf.INTERFACE:
            drop |= cf.PUBLIC | cf.STATIC
        if not outer:
            drop |= cf.STATIC
        if c.flags & cf.ANNOTATION:
            kind, drop, tail = '@interface', drop | cf.ABSTRACT | cf.STATIC, ''
        elif c.flags & cf.INTERFACE:
            kind, drop = 'interface', drop | cf.ABSTRACT | cf.STATIC
            tail = f' extends {", ".join(interfaces)}' if interfaces else ''
        else:
            enum = c.flags & cf.ENUM
            kind = 'enum' if enum else 'class'
            drop |= cf.ABSTRACT | cf.FINAL | cf.STATIC if enum else 0
            tail = '' if enum or c.parent == 'java/lang/Object' else f' extends {parent}'
            tail += f' implements {", ".join(interfaces)}' if interfaces else ''
        out = [self.annotations(c.annotations, CLASS_ANNOTATIONS, pad),
               f'{pad}{self.modifiers(flags, drop)}{kind} {simple}{generic}{tail} {{\n']
        inside = pad + '    '
        if c.flags & cf.ENUM:
            out.append(inside + ', '.join(m.name for m in c.fields if m.flags & cf.ENUM) + ';\n')
        members = self.kept[name]
        fields = sorted((m for m in members if '(' not in m.desc), key=lambda m: (not m.flags & cf.STATIC, m.name))
        methods = sorted((m for m in members if '(' in m.desc), key=lambda m: (m.name != '<init>', m.name, m.desc))
        out += [self.field(name, m, inside) for m in fields]
        if not c.flags & (cf.INTERFACE | cf.ENUM) and not any(m.name == '<init>' for m in methods):
            out.append(f'{inside}private {simple}() {{ {self.constructor_call(name)}{THROW} }}\n')
        out += [self.method(name, m, inside) for m in methods]
        out += ['\n' + self.body(child, inside) for child in sorted(self.children[name])]
        return ''.join(out) + f'{pad}}}\n'

    def text(self):
        tops = sorted(n for n in self.kept if not self._outer(n))
        body = '\n'.join(self.body(n) for n in tops)
        lines = sorted(f'import {top.replace("/", ".")};' for simple, top in self.imports.items()
                       if package(top) not in ('java/lang', self.package))
        head = f'package {self.package.replace("/", ".")};\n\n'
        return head + ('\n'.join(lines) + '\n\n' if lines else '') + body


# C headers

COMMENT = re.compile(r'/\*.*?\*/|//[^\n]*|("(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\')', re.S)
C_LIKE = ('.c', '.h', '.m', '.mm', '.cpp', '.cc', '.swift', '.modulemap')
C_WORDS = set('struct enum union typedef static inline extern const volatile unsigned signed void int char long short '
              'float double bool _Bool'.split())


def uncomment(text):
    return COMMENT.sub(lambda m: m.group(1) or ' ', text)


def chunks(text):
    """A header's top-level pieces: directives, declarations, macro calls."""
    text = uncomment(text)
    out, pos, n = [], 0, len(text)
    while pos < n:
        if text[pos].isspace():
            pos += 1
            continue
        if text[pos] == '#':
            end = re.compile(r'(?:\\\n|[^\n])*').match(text, pos).end()
            line = text[pos:end].strip()
            if re.match(r'#\s*ifdef\s+__cplusplus', line):
                end = text.index('#endif', end) + len('#endif')
                line = text[pos:end]
            out.append(line)
            pos = end
            continue
        depth, end = 0, pos
        while end < n:
            ch = text[end]
            depth += (ch in '({[') - (ch in ')}]')
            end += 1
            if depth:
                continue
            piece = text[pos:end]
            if ch == ';':
                break
            if ch == '}' and re.match(r'[^{;=]*\)\s*\{', piece):  # a function body
                break
            if ch == ')' and re.fullmatch(r'[A-Z_][A-Z0-9_]*\s*\(.*\)', piece, re.S) and re.match(r'\s*\n', text[end:]):
                break  # a macro call that declares
        out.append(text[pos:end].strip())
        pos = end
    return out


def declared(chunk):
    """The names a chunk declares, as a list of regexes over identifiers."""
    m = re.match(r'#\s*define\s+(\w+)', chunk)
    if m:
        return [re.escape(m.group(1))]
    m = re.fullmatch(r'[A-Z_][A-Z0-9_]*\s*\((.*)\)', chunk, re.S)
    if m:  # G_DECLARE_*(Type, prefix, MODULE, OBJECT, Parent)
        args = [a.strip() for a in m.group(1).split(',')]
        names = [re.escape(args[0])]
        if len(args) > 3:
            names += [re.escape(args[1]) + r'_get_type', f'{re.escape(args[2])}_(?:IS_|TYPE_)?{re.escape(args[3])}']
        return names
    head = chunk.split('{', 1)[0]
    names = re.findall(r'\b(?:struct|enum|union)\s+(\w+)', head) if '{' in chunk or re.fullmatch(
        r'(?:struct|enum|union)\s+\w+\s*;', chunk) else []
    if re.match(r'(?:typedef\s+)?enum\b', chunk) and '{' in chunk:
        body = chunk[chunk.index('{') + 1:chunk.rindex('}')]
        names += [m.group(1) for m in re.finditer(r'(?:^|,)\s*(\w+)', body)]
    if chunk.startswith('typedef'):
        m = re.search(r'\(\s*\*\s*(\w+)\s*\)\s*\(', chunk) if '{' not in chunk else None
        names.append(m.group(1) if m else re.findall(r'\w+', re.sub(r'\([^()]*\)\s*;$', ';', chunk))[-1])
    elif '{' not in chunk or _function(chunk):
        m = re.search(r'(\w+)\s*\(', head) or re.search(r'(\w+)\s*(?:\[[^\]]*\])?\s*(?:=[^;]*)?;$', chunk)
        if m:
            names.append(m.group(1))
    return [re.escape(n) for n in names]


def _function(chunk):
    return bool(re.match(r'[^{;=]*\)\s*\{', chunk)) and not chunk.startswith('typedef')


_FIELD = re.compile(r'\(\s*\*\s*(\w+)\s*\)|(\w+)\s*(?:\[[^\]]*\]\s*)?(?::\s*\d+\s*)?[;,]')


def _members(chunk):
    if not re.match(r'(?:typedef\s+)?(?:struct|union)\b[^;{]*\{', chunk):
        return None
    return set(_FIELD.findall(chunk[chunk.index('{') + 1:chunk.rindex('}')]))


def _single(field):
    """'int a, *b;' as 'int a;' and 'int *b;'."""
    m = re.fullmatch(r'([\w\s]*\w)\s*(\b\w+|\*[\s*]*\w+)((?:\s*,\s*\**\s*\w+)+);', field)
    if not m:
        return [field]
    return [f'{m.group(1).strip()} {d.strip()};' for d in (m.group(2) + m.group(3)).split(',')]


def _object_struct(chunk, uses):
    """The instance struct of a G_DECLARE_*_TYPE with its parent and the fields uses reads; None when there is none."""
    head, body = chunk[:chunk.index('{')].rstrip(), chunk[chunk.index('{') + 1:chunk.rindex('}')]
    first, *rest = [' '.join(f.split()) + ';' for f in body.split(';') if f.strip()]
    rest = [one for f in rest for one in _single(f)]
    kind = re.search(r'struct\s+_?(\w+)', head).group(1)
    variables = set(re.findall(rf'\b(?:struct\s+_)?{kind}\s*\*\s*(\w+)', uses))
    cast = re.sub(r'(?<!^)(?=[A-Z])', '_', kind).upper() + r'\s*\((?:[^()]|\([^()]*\))*\)'
    read = set(re.findall(rf'(?:\b(?:{"|".join(sorted(variables)) or "(?!)"})|{cast})\s*->\s*(\w+)', uses))
    fields = [f for f in rest if any((a or b) in read for a, b in _FIELD.findall(f))]
    return f'{head} {{ {" ".join([first, *fields])} }};' if fields else None


def _shape(chunk, uses):
    """A kept chunk as the room gets it."""
    m = re.match(r'(#\s*define\s+\w+\([^)]*\))', chunk)
    if m:
        name = re.search(r'define\s+(\w+)', chunk).group(1)
        return f'{m.group(1)} _Pragma("GCC error \\"{name} is not written yet\\"")'
    if _function(chunk):
        return chunk[:chunk.index('{')].rstrip() + ' { __builtin_trap(); }'
    fields = _members(chunk)
    if fields is not None:
        fields = {a or b for a, b in fields}
        tag = re.match(r'(?:typedef\s+)?((?:struct|union)\s+\w+)', chunk)
        names = '|'.join(declared(chunk))
        whole = any(re.search(rf'(?:->|\.)\s*{f}\b', uses) for f in fields) or \
            re.search(rf'\b(?:{names})\b(?!\s*(?:\*|;|\w*\s*\())', uses)
        if tag and not whole:
            tail = chunk[chunk.rindex('}') + 1:].strip()
            return f'typedef {tag.group(1)} {tail}' if chunk.startswith('typedef') else f'{tag.group(1)};'
    return re.sub(r'[ \t]+\n', '\n', chunk)


class CWorld:
    def __init__(self, targets, atl=ATL, others=(REAL / 'native', REAL / 'apps')):
        self.atl, self.targets, self.text = atl, set(targets), {}
        for root in (atl / 'src', atl / 'tests', *others):
            for p in root.rglob('*') if root.is_dir() else ():
                if p.suffix in C_LIKE and '.build' not in p.parts and 'generated_headers' not in p.parts and p.is_file():
                    rel = p.relative_to(atl).as_posix() if p.is_relative_to(atl) else str(p)
                    self.text[rel] = uncomment(p.read_text(errors='replace'))
        self.includes = {rel: {Path(i).name for i in re.findall(r'#\s*(?:include|import)\s*["<]([^">]+)[">]', t)}
                         for rel, t in self.text.items()}

    def users(self, header):
        """Text of the files outside the lane that include header, directly or through another."""
        names, seen = {Path(header).name}, set()
        while True:
            more = {rel for rel, inc in self.includes.items() if rel not in seen and inc & names}
            if not more:
                break
            seen |= more
            names |= {Path(rel).name for rel in more if rel.endswith('.h')}
        return '\n'.join(self.text[rel] for rel in sorted(seen) if rel not in self.targets and rel != header)

    def header(self, path):
        parts = chunks((self.atl / path).read_text(errors='replace'))
        uses = self.users(path)
        words = set(re.findall(r'\w+', uses))
        keep = [bool(re.match(r'#\s*(?:if|ifdef|ifndef|elif|else|endif|include|import|pragma|undef)\b', p)) for p in parts]
        guard = re.match(r'#\s*ifndef\s+(\w+)', parts[0]) if parts else None
        if guard and len(parts) > 1 and re.match(rf'#\s*define\s+{guard.group(1)}\s*$', parts[1]):
            keep[1] = True
        shaped = {}
        objects = {m.group(1) for p in parts if (m := re.match(r'G_DECLARE_\w+\s*\(\s*(\w+)', p))}
        for i, part in enumerate(parts):
            m = re.match(r'struct\s+_(\w+)\s*\{', part)
            if m and m.group(1) in objects:
                shaped[i] = _object_struct(part, uses)
                keep[i] = shaped[i] is not None
                words |= set(re.findall(r'\w+', shaped[i] or '')) - C_WORDS
        while True:
            grown = False
            for i, part in enumerate(parts):
                if not keep[i] and any(re.fullmatch('|'.join(declared(part)) or r'(?!)', w) for w in words):
                    keep[i] = grown = True
                    shaped[i] = _shape(part, uses)
                    words |= set(re.findall(r'\w+', shaped[i])) - C_WORDS
            if not grown:
                break
        out = [shaped.get(i, part) for i, part in enumerate(parts) if keep[i]]
        return '\n'.join(out) + '\n' if out else ''


def generate(targets, atl=ATL, jars=JARS, boot=BOOT, others=(REAL / 'native', REAL / 'apps')):
    """({path: skeleton text, or None for a binary file}, exceptions kept, JNI header names of the lane's classes)"""
    out = {}
    java = [t for t in targets if t.endswith('.java')]
    world = World(targets, atl, jars, boot) if java else None
    c_world = CWorld(targets, atl, others) if any(t.endswith('.h') for t in targets) else None
    built = set(world.files.values()) if world else ()
    for t in targets:
        if t in built:
            out[t] = JavaFile(world, t).text()
        elif t.endswith('.java'):
            raise SystemExit(f'{t}: no class of it in the build; run tools/dine linux build atl')
        elif t.endswith('.h'):
            out[t] = c_world.header(t)
        else:
            out[t] = None if b'\0' in (atl / t).read_bytes()[:8000] else ''
    exceptions = sorted(set(world.exceptions)) if world else []
    return out, exceptions, world.headers() if world else set()


def of_lane(lane):
    if lane_repo(lane) != ART:
        return generate(lane_targets(lane))
    files, kept, headers = generate(lane_targets(lane), **ART_BUILD)
    # by hand: only what LambdaMetafactory calls
    files[LAMBDA_PROXY] = LAMBDA_PROXY_TEXT
    return files, kept, headers


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--lane', required=True)
    ap.add_argument('--out', required=True, type=Path)
    a = ap.parse_args()
    files, exceptions, _ = of_lane(a.lane)
    for path, text in files.items():
        if text is not None:
            (a.out / path).parent.mkdir(parents=True, exist_ok=True)
            (a.out / path).write_text(text)
    print(*exceptions, f'{len(files)} files, {sum(t is None for t in files.values())} binary left out', sep='\n')


if __name__ == '__main__':
    main()
