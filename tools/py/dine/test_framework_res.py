#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
import os
import shlex
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from dine import paths

STEP = paths.ROOT / 'dine-atl/build-aux/framework_res.py'
MESON_BUILD = paths.ROOT / 'dine-atl/res/framework-res/meson.build'
MANIFEST = '''<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="android">
    <permission android:name="android.permission.TEST" />
</manifest>
'''
# minSdkVersion, targetSdkVersion: the manifest's uses-sdk needs their ids.
VALUES = '''<resources>
    <public type="attr" name="name" id="0x01010003" />
    <public type="attr" name="minSdkVersion" id="0x0101020c" />
    <public type="attr" name="targetSdkVersion" id="0x01010270" />
    <attr name="name" format="string" />
    <attr name="minSdkVersion" format="integer|string" />
    <attr name="targetSdkVersion" format="integer|string" />
    <public type="string" name="shown" id="0x01040000" />
    <string name="shown">a</string>
    <string name="symbol">b</string>
    <string name="hidden">c</string>
    <java-symbol type="string" name="symbol" />
</resources>
'''


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8')


class StepTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix='framework res ')
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.source = self.root / 'res'
        write(self.source / 'AndroidManifest.xml', MANIFEST)
        write(self.source / 'res/values/values.xml', VALUES)
        write(self.source / 'assets/a.txt', 'a')
        self.ids = self.source / 'ids.txt'
        write(self.ids, '')
        self.run_step('--update-ids')

    def run_step(self, *options, status=0):
        result = subprocess.run([STEP, '--source', self.source, *options], capture_output=True, text=True)
        self.assertEqual(result.returncode, status, result.stderr)
        return result

    def build(self, name='out', status=0):
        out = self.root / name
        out.mkdir(exist_ok=True)
        result = self.run_step('--output', out / 'a.apk', '--java', out / 'java',
                               '--depfile', out / 'a.d', status=status)
        return out, result

    def change(self, path, old, new):
        text = path.read_text()
        self.assertIn(old, text)
        path.write_text(text.replace(old, new))

    def test_classes(self):
        out, result = self.build()
        self.assertEqual(result.stdout + result.stderr, '')
        self.assertEqual({str(path.relative_to(out / 'java')) for path in (out / 'java').rglob('*.java')},
                         {'android/R.java', 'android/Manifest.java', 'com/android/internal/R.java'})
        public = (out / 'java/android/R.java').read_text()
        private = (out / 'java/com/android/internal/R.java').read_text()
        self.assertEqual([name in public for name in ('shown', 'symbol', 'hidden')], [True, False, False])
        self.assertEqual([name in private for name in ('shown', 'symbol', 'hidden')], [True, True, False])

    def test_same_input_same_bytes(self):
        first, _ = self.build()
        moved = self.root / 'moved'
        for path in sorted(self.source.rglob('*'), reverse=True):
            if path.is_file():
                write(moved / path.relative_to(self.source), path.read_text())
        self.source = moved
        second, _ = self.build('second')
        for name in 'a.apk', 'java/android/R.java', 'java/com/android/internal/R.java':
            self.assertEqual((first / name).read_bytes(), (second / name).read_bytes())

    def check_guard(self, *lines):
        """A failed build names lines and changes no output; the command it gives mends ids.txt."""
        before = {path: path.stat().st_mtime_ns for path in (self.root / 'out').rglob('*')}
        _, result = self.build(status=1)
        for line in lines:
            self.assertIn(line, result.stderr)
        self.assertEqual({path: path.stat().st_mtime_ns for path in (self.root / 'out').rglob('*')}, before)
        subprocess.run(shlex.split(result.stderr.splitlines()[-1].partition('anew: ')[2]), check=True)
        self.build()

    def test_changed_id(self):
        self.build()
        ids = self.ids.read_text()
        self.change(self.ids, 'string/shown = 0x01040000', 'string/shown = 0x01040009')
        self.check_guard('only in the list:    android:string/shown = 0x01040009',
                         'only in the package: android:string/shown = 0x01040000')
        self.assertEqual(self.ids.read_text(), ids)

    def test_new_public_takes_the_id_of_another(self):
        self.build()
        taken = 'android:string/hidden = 0x01040001'
        self.assertIn(taken, self.ids.read_text())
        self.change(self.source / 'res/values/values.xml', '<string name="hidden"',
                    '<public type="string" name="added" id="0x01040001" /><string name="added">d</string>'
                    '<string name="hidden"')
        self.check_guard('only in the list:    ' + taken, 'only in the package: android:string/added = 0x01040001',
                         'only in the package: android:string/hidden = ')

    def test_new_resource(self):
        self.build()
        ids = self.ids.read_text().splitlines()
        self.change(self.source / 'res/values/values.xml', '<string name="hidden"',
                    '<string name="added">d</string><string name="hidden"')
        self.check_guard('only in the package: android:string/added = 0x01040003')
        self.assertEqual(set(self.ids.read_text().splitlines()) - set(ids), {'android:string/added = 0x01040003'})
        self.assertLess(set(ids), set(self.ids.read_text().splitlines()))

    def test_stale_line(self):
        self.build()
        ids = self.ids.read_text()
        self.change(self.source / 'res/values/values.xml', '<string name="hidden">c</string>', '')
        self.check_guard('only in the list:    android:string/hidden = 0x01040001')
        self.assertEqual(self.ids.read_text(), ids.replace('android:string/hidden = 0x01040001\n', ''))

    def test_malformed_line(self):
        self.build()
        text = self.ids.read_text()
        for line in '<<<<<<< HEAD', '':
            write(self.ids, f'{line}\n{text}')
            _, result = self.build(status=1)
            self.assertIn('ids.txt:1: ', result.stderr)
            self.assertNotIn('Traceback', result.stderr)

    def ninja(self):
        result = subprocess.run(['ninja', '-C', self.root / 'build'], check=True, capture_output=True, text=True)
        return result.stdout

    def test_ninja(self):
        shutil.copy(MESON_BUILD, self.source)
        # The step's file names its script from dine-atl/res/framework-res.
        project = self.root / 'project'
        shutil.copytree(self.source, project / 'res/framework-res')
        (project / 'build-aux').symlink_to(STEP.parent)
        write(project / 'meson.build', "project('test')\ndex_dir = 'dex'\nsubdir('res/framework-res')\n")
        subprocess.run(['meson', 'setup', self.root / 'build', project], check=True, stdout=subprocess.DEVNULL)
        apk = self.root / 'build/res/framework-res/framework-res.apk'
        manifest = self.root / 'build/res/framework-res/java/android/Manifest.java'
        resources = project / 'res/framework-res'

        def rebuild():
            self.assertNotIn('no work to do', self.ninja())
            self.assertIn('no work to do', self.ninja())

        rebuild()
        self.assertTrue(apk.exists())
        self.change(resources / 'AndroidManifest.xml', 'permission.TEST', 'permission.OTHER')
        rebuild()
        self.assertIn('OTHER', manifest.read_text())
        write(resources / 'assets/more/b.txt', 'b')
        rebuild()
        self.assertIn(b'assets/more/b.txt', apk.read_bytes())
        (resources / 'assets/more/b.txt').unlink()
        rebuild()
        self.assertNotIn(b'assets/more/b.txt', apk.read_bytes())


if __name__ == '__main__':
    unittest.main()
