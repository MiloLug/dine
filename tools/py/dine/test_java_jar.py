#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
import os
import re
import shutil
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path

from dine import paths

HERE = paths.ROOT / 'dine-atl/src'
BUILDER = paths.ROOT / 'dine-atl/build-aux/java_jar.py'
JDK = Path('/usr/lib/jvm/java-8-openjdk')
JAVAC = JDK / 'bin/javac'
BOOT = JDK / 'jre/lib/rt.jar'
MESON = ['meson']


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8')


def names(jar):
    with zipfile.ZipFile(jar) as archive:
        return set(archive.namelist())


def java(class_path, main):
    command = [JDK / 'bin/java', '-cp', class_path, main]
    return subprocess.run(command, check=True, capture_output=True, text=True).stdout.strip()


def read_depfile(path):
    text = path.read_text(encoding='utf-8').replace('\\\n', ' ')
    target, *inputs = [re.sub(r'\\(.)', r'\1', word).replace('$$', '$')
                       for word in re.findall(r'(?:\\.|\S)+', text)]
    return target.removesuffix(':'), inputs


def snapshot(folder):
    return {path: path.is_file() and (path.stat().st_mtime_ns, path.read_bytes())
            for path in folder.rglob('*')}


class TemporaryFolderTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix='java jar ')
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)


class BuilderTest(TemporaryFolderTest):
    def setUp(self):
        super().setUp()
        self.source = self.root / 'source'
        self.out = self.root / 'out'
        self.out.mkdir()
        self.jar = self.out / 'a.jar'
        self.depfile = self.out / 'a.d'
        self.headers = self.root / 'headers'

    def build(self, *options, source=None, jar=None, status=0, env={}):
        result = subprocess.run(
            [BUILDER, '--javac', JAVAC, '--boot-class-path', BOOT,
             '--source', source or self.source, *options,
             '--output', jar or self.jar, '--depfile', self.depfile],
            cwd=self.root, env=os.environ | env, capture_output=True, text=True)
        self.assertEqual(result.returncode, status, result.stderr)
        return result

    def test_classes_and_manifest(self):
        write(self.source / 'p/A.java',
              'package p; class A { class B {} int f(int x) { int y = x; return y; } }')
        write(self.source / 'C.java', 'class C {}')
        result = self.build()
        self.assertEqual(result.stdout + result.stderr, '')
        self.assertEqual(names(self.jar),
                         {'META-INF/MANIFEST.MF', 'p/A.class', 'p/A$B.class', 'C.class'})
        with zipfile.ZipFile(self.jar) as archive:
            self.assertIn('Manifest-Version: 1.0',
                          archive.read('META-INF/MANIFEST.MF').decode().splitlines())
            code = archive.read('p/A.class')
        self.assertEqual(int.from_bytes(code[6:8]), 52)
        for table in b'SourceFile', b'LineNumberTable', b'LocalVariableTable':
            self.assertIn(table, code)

    def test_good_run_prints_notes_at_most(self):
        write(self.source / 'A.java', '''class A {
            static void f(Object... x) {}
            static void g() { f(null); new java.util.Date(1, 1, 1); }
        }''')
        result = self.build()
        self.assertNotIn('warning', result.stdout + result.stderr)

    def test_utf8_in_any_locale(self):
        write(self.source / 'A.java', 'class A { class Größe {} }')
        self.build(env={'LC_ALL': 'C'})
        self.assertIn('A$Größe.class', names(self.jar))

    def test_same_input_same_bytes(self):
        write(self.source / 'p/A.java', 'package p; class A { Runnable r = () -> {}; }')
        write(self.source / 'B.java', 'class B {}')
        self.build(env={'TZ': 'UTC'})
        copy = self.root / 'copy'
        shutil.copytree(self.source, copy, copy_function=shutil.copyfile)
        self.build(source=copy, jar=self.out / 'b.jar', env={'TZ': 'Asia/Tokyo'})
        self.assertEqual(self.jar.read_bytes(), (self.out / 'b.jar').read_bytes())

    def test_two_sources(self):
        write(self.source / 'A.java', 'class A { p.R r; }')
        generated = self.root / 'generated'
        write(generated / 'p/R.java', 'package p; public class R {}')
        self.build('--source', generated)
        self.assertEqual(names(self.jar), {'META-INF/MANIFEST.MF', 'A.class', 'p/R.class'})
        _, inputs = read_depfile(self.depfile)
        self.assertEqual(set(inputs), {str(path) for path in (
            self.source, self.source / 'A.java', generated, generated / 'p', generated / 'p/R.java', BOOT)})

    def test_class_path(self):
        library = self.root / 'library'
        write(library / 'p/L.java', 'package p; public class L { public static int f() { return 7; } }')
        library_jar = self.out / 'library.jar'
        self.build(source=library, jar=library_jar)
        write(self.source / 'A.java', '''class A {
            public static void main(String[] a) { System.out.println(p.L.f()); }
        }''')
        self.build(status=1)
        self.build('--class-path', library_jar)
        self.assertEqual(names(self.jar), {'META-INF/MANIFEST.MF', 'A.class'})
        self.assertEqual(java(f'{self.jar}:{library_jar}', 'A'), '7')

    def test_nothing_off_the_paths_is_seen(self):
        write(self.root / 'Stray.java', 'class Stray {}')
        for name in 'Stray', 'com.sun.nio.zipfs.ZipPath':  # the latter from jre/lib/ext
            write(self.source / 'A.java', f'class A {{ {name} x; }}')
            self.build(status=1)

    def test_headers(self):
        write(self.source / 'A.java', 'class A { native void f(); }')
        write(self.source / 'B.java', 'class B { native void f(); }')
        write(self.headers / 'stale.h', '')
        write(self.headers / 'kept.c', '')
        self.build('--headers', self.headers)
        self.assertEqual({path.name for path in self.headers.iterdir()}, {'A.h', 'B.h', 'kept.c'})
        self.assertIn('Java_A_f', (self.headers / 'A.h').read_text())

        os.utime(self.headers / 'A.h', (1, 1))
        write(self.source / 'B.java', 'class B {}')
        self.build('--headers', self.headers)
        self.assertEqual({path.name for path in self.headers.iterdir()}, {'A.h', 'kept.c'})
        self.assertEqual((self.headers / 'A.h').stat().st_mtime, 1)

        write(self.source / 'A.java', 'class A { native void g(); }')
        self.build('--headers', self.headers)
        self.assertIn('Java_A_g', (self.headers / 'A.h').read_text())

    def test_constant_of_another_class(self):
        write(self.source / 'A.java', '''class A {
            public static void main(String[] a) { System.out.println(B.VALUE); }
        }''')
        for value in '1', '2':
            write(self.source / 'B.java', f'class B {{ static final int VALUE = {value}; }}')
            self.build()
            self.assertEqual(java(self.jar, 'A'), value)

    def test_compile_error_changes_nothing(self):
        write(self.source / 'A.java', 'class A { native void f(); }')
        self.build('--headers', self.headers)
        write(self.source / 'A.java', 'class A { native void g(); }')
        write(self.source / 'B.java', 'class B { Missing m; }')
        before = snapshot(self.root)
        result = self.build('--headers', self.headers, status=1)
        self.assertIn('Missing', result.stderr)
        self.assertEqual(snapshot(self.root), before)

    def test_depfile(self):
        library_jar = self.out / 'library.jar'
        write(self.root / 'library/L.java', 'class L {}')
        self.build(source=self.root / 'library', jar=library_jar)
        files = {self.source / 'A.java', self.source / 'p/q/B$ #.java'}
        write(self.source / 'A.java', 'class A {}')
        write(self.source / 'p/q/B$ #.java', 'package p.q; class B {}')
        write(self.source / 'p/notes.txt', '')
        (self.source / 'empty').mkdir()
        self.build('--class-path', f'{library_jar}:{self.root}/missing.jar')
        target, inputs = read_depfile(self.depfile)
        folders = {self.source / name for name in ('', 'p', 'p/q', 'empty')}
        self.assertEqual(target, str(self.jar))
        self.assertEqual(set(inputs), {str(path) for path in files | folders | {BOOT, library_jar}})


class MesonTest(TemporaryFolderTest):
    def ninja(self, *targets):
        return subprocess.run(['ninja', '-C', self.root / 'build', *targets],
                              check=True, stdout=subprocess.PIPE, text=True).stdout

    def rebuild(self):
        self.assertNotIn('no work to do', self.ninja('ghax/ghax.jar'))
        self.assertIn('no work to do', self.ninja('ghax/ghax.jar'))

    def test_two_jars(self):
        write(self.root / 'meson.build', f'''project('test')
java_jar = [find_program('{BUILDER}'), '--javac', '{JAVAC}', '--boot-class-path', '{BOOT}']
jni_headers = meson.current_source_dir() / 'headers'
framework_java = meson.current_source_dir() / 'generated'
subdir('api-impl')
subdir('ghax')
''')
        for folder in 'api-impl', 'ghax':
            (self.root / folder).mkdir()
            shutil.copy(HERE / folder / 'meson.build', self.root / folder)
        hax = self.root / 'build/api-impl/hax.jar'
        ghax = self.root / 'build/ghax/ghax.jar'
        base = 'package p; public class Base { public static final int VALUE = %d; native void f(); }'
        write(self.root / 'api-impl/p/Base.java', base % 1)
        (self.root / 'generated').mkdir()
        write(self.root / 'ghax/User.java', '''class User {
            public static void main(String[] a) { System.out.println(p.Base.VALUE); }
        }''')
        subprocess.run([*MESON, 'setup', self.root / 'build', self.root],
                       check=True, stdout=subprocess.DEVNULL)
        self.ninja()
        self.assertFalse(hax.exists() or ghax.exists())

        self.rebuild()
        self.assertEqual(java(f'{ghax}:{hax}', 'User'), '1')
        self.assertTrue((self.root / 'headers/p_Base.h').exists())

        write(self.root / 'api-impl/p/Base.java', base % 2)
        self.rebuild()
        self.assertEqual(java(f'{ghax}:{hax}', 'User'), '2')

        generated = self.root / 'generated/q/R.java'
        write(generated, 'package q; class R { static final int VALUE = 2; }')
        self.rebuild()
        with zipfile.ZipFile(hax) as archive:
            before = archive.read('q/R.class')
        write(generated, 'package q; class R { static final int VALUE = 3; }')
        self.rebuild()
        with zipfile.ZipFile(hax) as archive:
            self.assertNotEqual(archive.read('q/R.class'), before)
        generated.unlink()
        self.rebuild()
        self.assertNotIn('q/R.class', names(hax))

        added = self.root / 'ghax/Added.java'
        write(added, 'class Added {}')
        self.rebuild()
        self.assertIn('Added.class', names(ghax))

        added.unlink()
        self.rebuild()
        self.assertNotIn('Added.class', names(ghax))


if __name__ == '__main__':
    unittest.main()
