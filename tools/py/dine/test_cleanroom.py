# SPDX-License-Identifier: MIT
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
import zipfile
from pathlib import Path
from unittest import mock

from dine import paths

TOOLS = paths.ROOT / 'tools/cleanroom'
sys.path.insert(0, str(TOOLS))
import aosp_swap  # noqa: E402
import apidiff  # noqa: E402
import audit  # noqa: E402
import classfile as cf  # noqa: E402
import cleanroom  # noqa: E402
import compiled  # noqa: E402
import fingerprints  # noqa: E402
import lanes  # noqa: E402
import lanetable  # noqa: E402
import place  # noqa: E402
import private_names  # noqa: E402
import probe  # noqa: E402
import room as roomtool  # noqa: E402
import similarity  # noqa: E402
import skeleton  # noqa: E402
import slots  # noqa: E402

OLD = 'mSecretField = computeTheSecretThing(alpha, beta);'
UPSTREAM = 'int upstream_only_marker = magic_upstream_function(1, 2, 3);'


def dex(defined, referenced):
    """A dex file with only what compiled.dex_classes reads: strings, type ids and class defs."""
    names = sorted(set(defined) | set(referenced))
    head = 0x70
    sids = head
    tids = sids + 4 * len(names)
    defs = tids + 4 * len(names)
    data_off = defs + 32 * len(defined)
    blob = bytearray()
    offsets = []
    for n in names:
        offsets.append(data_off + len(blob))
        raw = n.encode()
        blob += bytes([len(raw)]) + raw + b'\0'
    out = bytearray(b'dex\n035\0' + bytes(head - 8))
    u32 = lambda v: v.to_bytes(4, 'little')  # noqa: E731
    out[0x38:0x3C], out[0x3C:0x40] = u32(len(names)), u32(sids)
    out[0x40:0x44], out[0x44:0x48] = u32(len(names)), u32(tids)
    out[0x60:0x64], out[0x64:0x68] = u32(len(defined)), u32(defs)
    out += b''.join(u32(o) for o in offsets)
    out += b''.join(u32(i) for i in range(len(names)))
    for d in defined:
        out += u32(names.index(d)) + bytes(28)
    return bytes(out + blob)


def use_run(case, toml='', rows=(('L4', 'a.c'),)):
    """A run in a temporary folder, the active one until the test ends."""
    tmp = tempfile.TemporaryDirectory()
    case.addCleanup(tmp.cleanup)
    folder = Path(tmp.name)
    (folder / 'run.toml').write_text(toml)
    (folder / 'lanes.tsv').write_text('lane\tpath\n' + ''.join(f'{lane}\t{path}\n' for lane, path in rows))
    patch = mock.patch.object(lanetable, 'run_dir', lambda: folder)
    patch.start()
    case.addCleanup(patch.stop)


class Run(unittest.TestCase):
    def test_no_run_and_two_runs(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(lanetable, 'REAL', Path(tmp)):
            def fails(text):
                with self.assertRaises(SystemExit) as e:
                    lanetable.run_dir()
                for part in (text, 'tools/cleanroom/README.md'):
                    self.assertIn(part, str(e.exception))
            fails('no run')
            for name in ('one', 'two'):
                (Path(tmp) / 'notes' / name).mkdir(parents=True)
                (Path(tmp) / 'notes' / name / 'run.toml').write_text('')
                if name == 'one':
                    self.assertEqual(lanetable.run_dir(), Path(tmp) / 'notes/one')
            fails('2 runs')
            self.assertEqual((lanetable.lane_targets('probe1'), lanetable.lane_rel('probe1'),
                              lanetable.lane_option('probe1', 'web')), ([], 'dine-atl', []))

    def test_lanes(self):
        use_run(self, '[lanes.N]\n[lanes.L4]\nrepo = "dine-art"\nweb = ["a.org"]\n')
        self.assertEqual(lanetable.lanes(), {'L4': ['a.c'], 'N': []})
        table = lanetable.run_dir() / 'lanes.tsv'
        table.rename(table.with_suffix('.away'))
        self.assertEqual(lanetable.lanes(), {'N': [], 'L4': []})
        table.with_suffix('.away').rename(table)
        self.assertEqual((lanetable.lane_repo('L4'), lanetable.lane_repo('N')), (lanetable.ART, lanetable.ATL))
        self.assertEqual(cleanroom.web_domains('L4'), cleanroom.WEB + ['a.org'])
        with self.assertRaises(SystemExit):
            lanetable.lane_targets('M')
        with contextlib.redirect_stdout(io.StringIO()) as out:
            lanetable.main([])
            lanetable.main(['L4'])
        self.assertEqual(out.getvalue().split('\n')[1:], [
            'L4\tdine-art\t1 files', 'N\tdine-atl\t0 files',
            'repo: dine-art', 'absent: ', 'hidden: ', 'withheld: ', 'web: a.org', 'a.c', ''])


class Fingerprints(unittest.TestCase):
    def test_declarations(self):
        for line in ['public boolean isSelected() {', 'protected void onCreate(Bundle savedInstanceState) {',
                     'private static native long nativeCreate(String path, int mode);',
                     'JNIEXPORT jlong JNICALL Java_android_os_Foo_native_1bar(JNIEnv *env, jobject this, jlong ptr)',
                     'public static final int SOME_CONSTANT_VALUE = 0x10;', 'import android.content.Context;',
                     'public class AccountManager extends Object {', '#include <android/looper.h>']:
            with self.subTest(line=line):
                self.assertTrue(fingerprints.is_decl(line))
        for line in ['return computeTheSecretThing(alpha, beta);', 'mSecretField = computeTheSecretThing(alpha, beta);',
                     'throw new IllegalArgumentException("unknown authority " + name);',
                     'if (callback != null && callback.handleEvent(fd, events) == 0) {']:
            with self.subTest(line=line):
                self.assertFalse(fingerprints.is_decl(line))

    def test_lines_and_sets(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            atl, aosp, room = tmp / 'atl', tmp / 'aosp', tmp / 'room'

            def git(repo, *args, name='t'):
                return subprocess.run(['git', '-C', str(repo), '-c', f'user.name={name}', '-c', 'user.email=x@x', *args],
                                      check=True, capture_output=True, text=True).stdout.strip()

            def commit(repo, name, text, rel='a.c'):
                repo.mkdir(exist_ok=True)
                git(repo, 'init', '-q')
                (repo / rel).write_text(text)
                git(repo, 'add', '-A')
                git(repo, 'commit', '-qm', 'x', name=name)
                return git(repo, 'rev-parse', 'HEAD')

            shared = 'shared_with_aosp_line_of_some_length(1, 2);\n'
            in_room = 'line_that_a_file_of_the_room_has_too(1, 2);\n'
            base = commit(atl, 'Up Stream', f'{OLD}\n{shared}{in_room}')
            head = commit(atl, 'Up Stream', f'{UPSTREAM}\n', 'new.c')
            commit(atl, fingerprints.AUTHOR, f'{OLD}\n{shared}{in_room}our_own_line_here = 1;\n')
            (aosp / 'tag').mkdir(parents=True)
            (aosp / 'tag/A.java').write_text(shared)
            commit(room, 't', in_room, 'other.c')

            def digests(*lines):
                return {cleanroom.digest(cleanroom.norm(x)) for x in lines}
            use_run(self, f'range = "{base}..{head}"\n')
            with mock.patch.multiple(fingerprints, ATL=atl, AOSP=aosp, BEFORE_SWAPS=head, lane_repo=lambda lane: atl), \
                    contextlib.redirect_stdout(io.StringIO()) as out:
                fingerprints.lane_sets(['a.c'], [room], tmp / 'sets')
                self.assertEqual(cleanroom.read_set(tmp / 'sets/hidden'), digests(OLD, 'our_own_line_here = 1;'))
                self.assertEqual(cleanroom.read_set(tmp / 'sets/fingerprints'), digests(OLD, UPSTREAM))
                self.assertEqual(cleanroom.read_set(tmp / 'sets/written'),
                                 digests(OLD, UPSTREAM, in_room, 'our_own_line_here = 1;'))
                fingerprints.lane_sets(['a.c'], [room], tmp / 'sets', given=f'x\n  {OLD}\n')
                self.assertEqual(cleanroom.read_set(tmp / 'sets/written'), digests(UPSTREAM, in_room, 'our_own_line_here = 1;'))
                commit(atl, fingerprints.AUTHOR, 'swapped\n')
                commit(atl, fingerprints.AUTHOR, f'{OLD}\n{shared}{in_room}')
                self.assertIn(cleanroom.norm(OLD), fingerprints.blame_upstream(atl, 'a.c'), 'a text that was put back')
                spec = tmp / 'spec.md'
                spec.write_text(f'intro\n- `{OLD}`\n{shared}')
                with mock.patch.object(fingerprints, 'lane_targets', lambda lane: ['a.c']):
                    with mock.patch.object(sys, 'argv', ['fingerprints.py', '--lane', 'L4', str(spec)]):
                        self.assertEqual(fingerprints.main(), 1)
                        self.assertIn(f'{spec}: 1 line(s): 2\n', out.getvalue())
                        spec.write_text('intro\n')
                        self.assertEqual(fingerprints.main(), 0)
                with mock.patch.object(fingerprints, 'lane_targets', lambda lane: ['none.c']), \
                        mock.patch.object(fingerprints, 'lane_lines', lambda t, repo=None: (set(), set())), \
                        mock.patch.object(sys, 'argv', ['fingerprints.py', '--lane', 'L4', str(spec)]):
                    self.assertEqual(fingerprints.main(), 0)
                    self.assertIn('L4: no old lines', out.getvalue())
                with mock.patch.object(fingerprints, 'lane_targets', lambda lane: ['a.c']), \
                        mock.patch.object(fingerprints, 'variants', lambda raw: set()), \
                        mock.patch.object(sys, 'argv', ['fingerprints.py', '--lane', 'L4', str(spec)]):
                    with self.assertRaises(SystemExit):
                        fingerprints.main()


class Notes(unittest.TestCase):
    def test_redact_notes(self):
        with tempfile.TemporaryDirectory() as tmp:
            room = Path(tmp)
            (room / 'notes').mkdir()
            (room / 'dine-atl/tests').mkdir(parents=True)
            note = room / 'notes' / 'n.md'
            note.write_text('see View.java:12 and src/backends/ui/gtk/view.c:40-50,60 but not '
                            'src/backends/ui/records/view.c:3; `mSecretThing` and mSecretThing go, `prepressed` goes, '
                            'prepressed stays.\n```\nprepressed = 1;\n```\n- `mOld = computeTheOldThing(a);`\n')
            test_note = room / 'dine-atl/tests/t.md'
            test_note.write_text('mSecretThing\n')
            license_note = room / 'dine-atl/licensing/l.md'
            license_note.parent.mkdir()
            license_note.write_text('mSecretThing\n')
            n = roomtool.redact_notes(room, ['src/api-impl/android/view/View.java', 'src/backends/ui/gtk/view.c'],
                                      ['mSecretThing', 'prepressed'], {'mOld = computeTheOldThing(a);'})
            self.assertEqual(n, 3)
            m = roomtool.MARK
            self.assertEqual(note.read_text(), f'see {m} and {m} but not src/backends/ui/records/view.c:3; `{m}` and '
                             f'{m} go, `{m}` goes, prepressed stays.\n```\n{m} = 1;\n```\n{m}\n')
            self.assertEqual(test_note.read_text(), f'{m}\n')
            self.assertEqual(license_note.read_text(), f'{m}\n')


JAVA = {
    'src/api-impl/a/Target.java': """
        package a;
        import java.util.List;
        public class Target extends Base implements Runnable {
            public static final int SHOWN = 7;
            static final int INLINED = 41;
            static final int UNUSED = 42;
            private static final int SECRET_CLASH = 43;
            public static final String TEXT = "q\\"\\u00e9\\n";
            public static final Object TOKEN = new Object();
            private int secretField;
            int usedField;
            int unusedField;
            private Object listed;
            public final int id;
            private static class SecretState { int depth; }
            public static class Shown<T extends Comparable<T>> { public T pick(List<? super T> from, T... rest) { return null; } }
            public enum Mode { FAST { int cost() { return 1; } }, SLOW { int cost() { return 2; } }; abstract int cost(); }
            public interface Callback { void done(int code) throws java.io.IOException; default int extra() { return 3; } }
            public @interface Mark { int level() default 5; String[] names() default {"x"}; }
            public Target(int size) { super("secret text", size); id = size; secretHelper(); }
            private void secretHelper() { new SecretState().depth = secretField++; new Runnable() { public void run() { secretField++; } }.run(); assert id > 0; }
            void usedHelper(long when) {}
            void unusedHelper() {}
            public void run() {}
            private static final int READ_BY_C = 5, SECRET_CODE = 6;
            protected native int size();
            private native void elsewhere(int[] data);
            private native void ownC();
            @Override void hook() {}
        }
    """,
    'src/api-impl/a/Base.java': """
        package a;
        public abstract class Base { protected Base(String name, int size) {} abstract void hook(); }
    """,
    'src/api-impl/a/User.java': """
        package a;
        class User { int SECRET_CLASH; int use(Target t) { t.usedHelper(1); return t.usedField + Target.INLINED; } }
    """,
}
C_FILES = {
    'src/jni_calls/jni_calls.list': '# comment\na.Target\n  field listed\n',
    'src/shared/ours.c': 'JNIEXPORT void JNICALL Java_a_Target_elsewhere(JNIEnv *env, jobject this, jintArray data) {}\n'
                         '#include "../lane/target.h"\nint use(struct open_one *o, struct hidden_one *h) '
                         '{ return o->width + USED_SIZE + exported(h) + TIMES(2) + CHOICE_B; }\n'
                         '#include "../api-impl-jni/generated_headers/a_Target.h"\nint code = a_Target_READ_BY_C;\n'
                         'void show(GadgetWidget *g) { g->on_draw(g, g->draw_data); }\nvoid keep(PlainWidget *p);\n'
                         'int cast(void *p, struct other *o) { return GADGET_WIDGET(get(p))->shown_x + o->secret_count; }\n',
    'src/lane/target.c': 'void Java_a_Target_ownC(void) {}\nint exported_function(int a) {\n\treturn a;\n}\n',
    'src/lane/target.h': """#ifndef TARGET_H
#define TARGET_H
#include <stdint.h>
/* how the secret works */
#define USED_SIZE 12 // a remark
#define UNUSED_SIZE 13
#define TIMES(x) ((x) * secret_factor)
struct open_one { int width; };
struct hidden_one { int secret_member; };
enum choice { CHOICE_A, CHOICE_B };
int exported(struct hidden_one *h);
int only_the_lane_uses(void);
static inline int helper(void) { return 99; }
G_DECLARE_FINAL_TYPE(GadgetWidget, gadget_widget, GADGET, WIDGET, GtkWidget)
struct _GadgetWidget {
    GtkWidget parent_instance;
    int secret_state, secret_count;
    int shown_x, secret_y;
    void (*on_draw)(GadgetWidget *widget, void *data);
    void *draw_data;
};
struct _GadgetWidgetClass { GtkWidgetClass secret_class; };
G_DECLARE_FINAL_TYPE(PlainWidget, plain_widget, PLAIN, WIDGET, GtkWidget)
struct _PlainWidget { GtkWidget parent_instance; int secret_plain; };
#endif
""",
}
LANE = ['src/api-impl/a/Target.java', 'src/lane/target.c', 'src/lane/target.h']
JAVAC = '/usr/lib/jvm/java-8-openjdk/bin/javac'


def javac(folder, sources):
    """Compiles sources under folder into classes/ and classes.jar there."""
    out = folder / 'classes'
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir()
    r = subprocess.run([JAVAC, '-nowarn', '-g', '-encoding', 'UTF-8', '-d', str(out), *map(str, sources)],
                       capture_output=True, text=True, env={'LC_ALL': 'C.UTF-8'})
    if r.returncode:
        raise AssertionError(r.stderr)
    with zipfile.ZipFile(folder / 'classes.jar', 'w') as z:
        for p in out.rglob('*.class'):
            z.write(p, p.relative_to(out))
    return folder / 'classes.jar'


@unittest.skipUnless(os.path.exists(JAVAC), 'no JDK 8')
class Skeleton(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.atl = Path(cls.tmp.name)
        for rel, text in (JAVA | C_FILES).items():
            (cls.atl / rel).parent.mkdir(parents=True, exist_ok=True)
            (cls.atl / rel).write_text(text)
        cls.jar = javac(cls.atl, [cls.atl / p for p in JAVA])
        cls.texts, cls.kept, cls.headers = skeleton.generate(LANE, cls.atl, {'src/api-impl': cls.jar}, (), ())
        cls.java, cls.header = cls.texts[LANE[0]], cls.texts[LANE[2]]

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_no_private_structure(self):
        for word in ('secret', 'Secret', 'SECRET', 'unused', 'UNUSED', 'access$', '$1', 'assertionsDisabled', 'ownC'):
            self.assertNotIn(word, self.java)
        self.assertEqual(self.kept, [])

    def test_what_others_use_stays(self):
        for line in ('public static final int SHOWN = 7;', 'static final int INLINED = 41;', 'int usedField;',
                     'private Object listed;', 'private static final int READ_BY_C = 5;', 'void usedHelper(long p0) {', 'private native void elsewhere(int[] p0);',
                     'protected native int size();', 'public static final Object TOKEN = null;', 'void hook() {',
                     r'TEXT = "q\"\u00e9\n";', 'super((String) null, 0); throw', 'int level() default 5;',
                     'FAST, SLOW;', 'void done(int p0) throws IOException;',
                     'class Shown<T extends Comparable<T>>', 'pick(List<? super T> p0, T... p1)'):
            self.assertIn(line, self.java)

    def test_skeleton_compiles_in_place_of_the_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            for rel in JAVA:
                (Path(tmp) / rel).parent.mkdir(parents=True, exist_ok=True)
                (Path(tmp) / rel).write_text(self.java if rel == LANE[0] else JAVA[rel])
            new = cf.read_jar(javac(Path(tmp), [Path(tmp) / p for p in JAVA]))
            old = cf.read_jar(self.jar)
            self.assertEqual(apidiff.diff(old, new, lambda n: True), [])
            target = new['a/Target']
            narrow = tuple(m._replace(flags=m.flags & ~cf.PUBLIC | cf.PROTECTED) if m.name == 'run' else m
                           for m in target.methods)
            self.assertEqual(apidiff.diff(old, new | {'a/Target': target._replace(methods=narrow)}, lambda n: True),
                             [('a/Target', 'access', 'run ()V: now not public')])
            self.assertEqual(apidiff.stricter(cf.PUBLIC, cf.PROTECTED), 'not public')
            self.assertEqual(apidiff.stricter(cf.PUBLIC, cf.PUBLIC | cf.FINAL), 'final')
            self.assertIsNone(apidiff.stricter(cf.PROTECTED | cf.FINAL, cf.PUBLIC))
            self.assertEqual(apidiff.stricter(cf.PROTECTED, 0), 'neither public nor protected')
            lost = {n: c for n, c in new.items() if n != 'a/Target$Callback'}
            self.assertEqual(apidiff.diff(old, lost, lambda n: True), [('a/Target$Callback', 'class', 'missing')])
            self.assertIn(('a/Base', 'member', '<init> (Ljava/lang/String;I)V'), apidiff.diff(
                old, new | {'a/Base': new['a/User']}, lambda n: True))

    def test_c(self):
        self.assertEqual(self.texts['src/lane/target.c'], '')
        for line in ('#define USED_SIZE 12', 'struct open_one { int width; };', 'struct hidden_one;',
                     'int exported(struct hidden_one *h);', 'enum choice { CHOICE_A, CHOICE_B };', '#define TIMES(x) _Pragma('):
            self.assertIn(line, self.header)
        self.assertIn('struct _GadgetWidget { GtkWidget parent_instance; int shown_x; '
                      'void (*on_draw)(GadgetWidget *widget, void *data); void *draw_data; };', self.header)
        self.assertIn('G_DECLARE_FINAL_TYPE(PlainWidget,', self.header)
        self.assertNotIn('struct _PlainWidget', self.header)
        for word in ('secret', 'UNUSED', 'only_the_lane', 'remark', '99'):
            self.assertNotIn(word, self.header)

    def test_compiled_copies(self):
        skip = [self.atl / 'classes']
        self.assertEqual(compiled.copies(self.atl, LANE, self.atl, skip=skip), [str(self.jar)])
        self.assertEqual(compiled.copies(self.atl, ['src/api-impl/a/Other.java'], self.atl), [])
        self.assertEqual(compiled.c_functions(LANE, self.atl), {'Java_a_Target_ownC', 'exported_function'})
        bad = self.atl / 'bad.jar'
        bad.write_bytes(b'no archive')
        self.assertIn(str(bad), compiled.copies(self.atl, LANE, self.atl, skip=skip))
        with zipfile.ZipFile(bad, 'w') as z:
            z.write(self.jar, 'inner.jar')
        self.assertIn(str(bad), compiled.copies(self.atl, LANE, self.atl, skip=skip))
        bad.unlink()
        app = self.atl / 'app.dex'
        app.write_bytes(dex(['La/Target$Shown;'], ['Lb/Other;']))
        self.assertIn(str(app), compiled.copies(self.atl, LANE, self.atl, skip=skip))
        app.write_bytes(dex(['Lb/Other;'], ['La/Target;']))
        self.assertNotIn(str(app), compiled.copies(self.atl, LANE, self.atl, skip=skip))
        app.unlink()
        lib = self.atl / 'liba.so'
        lib.write_bytes(b'\x7fELF...\0exported_function\0')
        self.assertEqual(compiled.copies(self.atl, LANE[1:], self.atl), [str(lib)])
        lib.write_bytes(b'\x7fELF...\0not_exported_function_at_all\0')
        self.assertEqual(compiled.copies(self.atl, LANE[1:], self.atl), [])
        lib.unlink()

    def test_a_supplied_file_gets_no_skeleton(self):
        texts, _, _ = skeleton.generate(LANE, self.atl, {'src/api-impl': self.jar}, (), (), supplied=LANE[:1])
        self.assertEqual(texts, {p: self.texts[p] for p in LANE[1:]})

    def test_the_real_dialog_and_audio_track(self):
        # AudioTrack's C goes with it, or its natives count as used
        for path, others, private in (
                ('src/api-impl/android/app/Dialog.java', [], ('access$', '$1')),
                ('src/api-impl/android/media/AudioTrack.java', ['src/shared/android_media_AudioTrack.c'],
                 ('access$', '$1', 'private '))):
            if not skeleton.JARS['src/api-impl'].is_file():
                self.skipTest('no Linux build')
            text = skeleton.generate([path, *others])[0][path]
            for word in private:
                self.assertNotIn(word, text)
            self.assertIn('public ', text)


class WebRules(unittest.TestCase):
    def test_urls(self):
        rules = cleanroom.WebRules(cleanroom.WEB)
        t = cleanroom.WebRules(cleanroom.WEB + ['boringssl.googlesource.com'])
        for url in ('https://developer.android.com/reference', 'https://cs.developer.android.com/x', 'http://pypi.org'):
            self.assertIsNone(rules.url_reason(url), url)
        for url in ('https://gitlab.com/x', 'https://example.org/', 'https://evil-pypi.org/', 'https://pypi.org.evil.org/',
                    'https://pypi.org@evil.org/', 'https://github.com/google/conscrypt', 'http://127.0.0.1:49151/',
                    'file:///etc/passwd', 'https://pypi.org/?u=gitlab.com'):
            self.assertIsNotNone(rules.url_reason(url), url)
        self.assertIsNone(t.url_reason('https://boringssl.googlesource.com/boringssl/'))
        for url in ('https://github.com/google/conscrypt', 'https://boringssl.googlesource.com.evil.org/'):
            self.assertIsNotNone(t.url_reason(url), url)
        self.assertIsNotNone(rules.url_reason('https://boringssl.googlesource.com/'))

    def test_calls(self):
        rules = cleanroom.WebRules(cleanroom.WEB)
        for tool, inp in (('WebSearch', {}), ('mcp__x__y', {}), ('Bash', {'command': 'x', 'allowed_domains': ['example.org']}),
                          ('Bash', {'command': 'curl https://example.org'}), ('Bash', {'command': 'git clone git@gitlab.com:a/b'}),
                          ('Bash', {'command': 'ls', 'dangerouslyDisableSandbox': True}),
                          ('WebFetch', {'url': 'https://example.org'})):
            self.assertIsNotNone(rules.input_reason(tool, inp), (tool, inp))
        for tool, inp in (('Bash', {'command': 'curl http://localhost:8000/ && ls'}), ('Read', {'file_path': '/etc/hosts'}),
                          ('Bash', {'command': 'echo "http://schemas.android.com/apk/res/android" > a'}),
                          ('WebFetch', {'url': 'https://pypi.org/simple'})):
            self.assertIsNone(rules.input_reason(tool, inp), (tool, inp))

    def test_through_the_hook(self):
        def run(text):
            r = subprocess.run([sys.executable, '-I', str(TOOLS / 'guard.py'), '--hosts', 'pypi.org,a.org'], input=text,
                               capture_output=True, text=True)
            return r.returncode, r.stdout
        code, out = run(json.dumps({'hook_event_name': 'PreToolUse', 'tool_name': 'WebSearch', 'tool_input': {}}))
        self.assertEqual((code, json.loads(out)['hookSpecificOutput']['permissionDecision']), (0, 'deny'))
        self.assertEqual(run(json.dumps({'hook_event_name': 'PreToolUse', 'tool_name': 'Read', 'tool_input': {}})), (0, ''))
        self.assertEqual(run('no json')[0], 2)


class Slots(unittest.TestCase):
    def test_one_each_and_all_wait(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            slots.setup(tmp)
            held = [slots.take(folder=tmp) for _ in range(slots.SLOTS)]
            got = []
            late = threading.Thread(target=lambda: got.append(slots.take(folder=tmp)))
            late.start()
            late.join(0.3)
            self.assertEqual(got, [])
            held.pop()[0].close()
            late.join(5)
            self.assertEqual(len(got), 1)
            gate = threading.Thread(target=lambda: got.append(slots.take(every=True, folder=tmp)))
            gate.start()
            gate.join(0.3)
            self.assertEqual(len(got), 1)
            for f in [h[0] for h in held] + got[0]:
                f.close()
            gate.join(5)
            self.assertEqual(len(got[1]), slots.SLOTS + 1)
            for f in got[1]:
                f.close()


class LaneAudit(unittest.TestCase):
    MINE = 'line_the_author_wrote_like_the_old_one(alpha);'

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.room, self.state = Path(self.tmp.name) / 'room', Path(self.tmp.name) / 'state'
        (self.state / 'sets').mkdir(parents=True)
        (self.state / 'state.json').write_text(json.dumps({'repo': 'dine-atl', 'options': {'web': []}}))
        atl = self.room / 'dine-atl'
        atl.mkdir(parents=True)
        git = ['git', '-C', str(atl), '-c', 'user.name=t', '-c', 'user.email=t@t']
        subprocess.run([*git, 'init', '-q'], check=True)
        (atl / 'old.c').write_text('int kept_by_the_room;\n')
        subprocess.run([*git, 'add', 'old.c'], check=True)
        subprocess.run([*git, '-c', 'maintenance.auto=false', '-c', 'gc.auto=0', 'commit', '-q', '-m', 'Room'], check=True)
        shutil.copytree(atl / '.git', self.state / 'git/dine-atl')
        (atl / 'new.c').write_text(self.MINE + '\n')
        both = ''.join(cleanroom.digest(x) + '\n' for x in (OLD, self.MINE))
        for name in ('hidden', 'written', 'fingerprints'):
            (self.state / 'sets' / name).write_text(both if name != 'fingerprints' else '')

    def tearDown(self):
        self.tmp.cleanup()

    def audit(self, tool, inp, result, **top):
        path = Path(self.tmp.name) / 't.jsonl'
        path.write_text('\n'.join(json.dumps(r) for r in (
            {'type': 'assistant', 'message': {'content': [{'type': 'tool_use', 'id': '1', 'name': tool, 'input': inp}]}},
            {'type': 'user', 'message': {'content': [{'type': 'tool_result', 'tool_use_id': '1', 'content': result}]}, **top})))
        rooms = [cleanroom.LaneRoom('L4', self.room, self.state, own) for own in (True, False)]
        a = audit.Audit(*rooms)
        with contextlib.redirect_stdout(io.StringIO()):
            code = a.run([path])
        return code, [kind for _, kind, _ in a.found]

    def test_old_lines_flag_and_own_ones_do_not(self):
        self.assertEqual(self.audit('Bash', {'command': 'cat x'}, f'1\t{OLD}'), (1, ['output-hit']))
        self.assertEqual(self.audit('Bash', {'command': 'cat x'}, f'1\t{self.MINE}\nother'), (0, []))
        self.assertEqual(self.audit('Write', {'file_path': 'a.c', 'content': self.MINE}, 'ok'), (0, ['written-similar']))

    def test_no_program_of_the_room_runs(self):
        ran = Path(self.tmp.name) / 'ran'
        atl = self.room / 'dine-atl'
        (atl / '.gitattributes').write_text('* filter=x\n')
        (atl / 'old.c').write_text('int changed_by_the_room;\n')
        with open(atl / '.git/config', 'a') as f:
            f.write(f'[filter "x"]\n\tclean = touch {ran}; cat\n[core]\n\tfsmonitor = touch {ran}\n')
        self.assertEqual(self.audit('Bash', {'command': 'cat x'}, f'1\t{OLD}'), (1, ['output-hit']))
        self.assertFalse(ran.exists())

    def test_missing_sets_are_an_error(self):
        (self.state / 'sets/fingerprints').unlink()
        with self.assertRaises(SystemExit):
            self.audit('Bash', {'command': 'ls'}, 'x')

    def test_the_forms_a_line_comes_in(self):
        s = OLD
        for form in (f'dine-atl/a/Old.java:12:{s}', f'HEAD:dine-atl/a/Old.java:2:{s}', f'a b/c d.java:2:5:{s}', f'{s}$',
                     f'[3/40] {s}', f'  12 | {s}', json.dumps({'content': f'x\n{s}\n'}), f'`{s}`', f'< {s}', f'+  {s}',
                     f'{s} // a note', f'\x1b[32m+\x1b[m\x1b[32m    {s}\x1b[m', f'{s[:3]}\x1b[01;31m\x1b[K{s[3:8]}\x1b[m\x1b[K{s[8:]}',
                     f'^c5858ec (Lia Va 2026-12-19 17:52:39 +0100   2) {s}', f'c5858ec2 a.java (<a@b.c> 2026-12-19 12) {s}',
                     f'\x1b(B{s}\x1b(B', f'\x1b7{s}\x1b8', f'{{+{s}+}}', f'{s[:12]}[-old-]{{+{s[12:]}+}}', f'{s[:12]}{{+new+}}[-{s[12:]}-]',
                     f'{s[:15]}\x1b[31m{s[15:36]}\x1b[m\x1b[32mother\x1b[m{s[36:]}'):
            with self.subTest(form):
                self.assertEqual(self.audit('Bash', {'command': 'cat x'}, f'ok\n{form}\nend'), (1, ['output-hit']))

    def test_written_lines(self):
        more = [f'value_{i} = magic_upstream_function_number_{i}(alpha);' for i in range(6)]
        (self.state / 'sets/written').write_text(''.join(cleanroom.digest(x) + '\n' for x in more))
        self.assertEqual(self.audit('Write', {'file_path': 'a.c', 'content': '\n'.join(more[:5] * 2)}, 'ok'),
                         (0, ['written-similar']))
        self.assertEqual(self.audit('Write', {'file_path': 'a.c', 'content': '\n'.join(more)}, 'ok'), (1, ['written-hit']))
        with contextlib.redirect_stdout(io.StringIO()):
            report = Path(self.tmp.name) / 'result.md'
            report.write_text('\n'.join(more))
            rooms = [cleanroom.LaneRoom('L4', self.room, self.state, own) for own in (True, False)]
            self.assertEqual(audit.Audit(*rooms).run([report]), 1)

    def test_messages_and_subagents(self):
        path = Path(self.tmp.name) / 'm.jsonl'
        rooms = [cleanroom.LaneRoom('L4', self.room, self.state, own) for own in (True, False)]

        def run(text):
            path.write_text(json.dumps({'type': 'user', 'message': {'content': text}}) + '\n')
            a = audit.Audit(*rooms)
            with contextlib.redirect_stdout(io.StringIO()) as out:
                code = a.run([path])
            self.assertNotIn(OLD, out.getvalue())
            return code, [kind for _, kind, _ in a.found]
        self.assertEqual(run('go on'), (0, []))
        self.assertEqual(run(f'see {OLD[:20]}\n{OLD}'), (1, ['message-hit']))
        self.assertEqual(run('<cross-session-message from-name="x">hi</cross-session-message>'), (1, ['foreign-message']))
        sub = path.with_suffix('') / 'subagents/agent-1.jsonl'
        sub.parent.mkdir(parents=True)
        sub.write_text(json.dumps({'type': 'user', 'message': {'content': [
            {'type': 'tool_result', 'tool_use_id': '1', 'content': OLD}]}}) + '\n')
        self.assertEqual(run('go on'), (1, ['output-hit']))

    def test_a_call_the_guard_missed(self):
        self.assertEqual(self.audit('WebFetch', {'url': 'https://example.org'}, 'text'), (1, ['unguarded-input']))
        denial = 'PreToolUse:WebFetch hook error: clean room: example.org is not on the room\'s web allowlist.'
        self.assertEqual(self.audit('WebFetch', {'url': 'https://example.org'}, denial), (0, ['denied-attempt']))
        self.assertEqual(self.audit('Bash', '{"command": "curl https://example.org"}', 'text'), (1, ['unguarded-input']))
        # a command that ran and printed the guard's words
        self.assertEqual(self.audit('Bash', {'command': 'curl https://example.org'}, f'{denial}\nmore'),
                         (1, ['unguarded-input']))
        self.assertEqual(self.audit('Bash', {'command': 'curl https://example.org'}, 'refused',
                                    permissionDecision={'decision': 'reject'}), (0, ['denied-attempt']))

    def test_unreadable_lines_and_stored_results(self):
        rooms = [cleanroom.LaneRoom('L4', self.room, self.state, own) for own in (True, False)]
        path = Path(self.tmp.name) / 'r.jsonl'

        def run(text):
            path.write_text(text)
            with contextlib.redirect_stdout(io.StringIO()):
                a = audit.Audit(*rooms)
                return a.run([path]), [kind for _, kind, _ in a.found]
        self.assertEqual(run('{"type": "user", "mess'), (1, ['unreadable-line']))
        self.assertEqual(run(json.dumps({'type': 'queue-operation', 'content': OLD})), (1, ['message-hit']))
        stored = path.with_suffix('') / 'tool-results/a.txt'
        stored.parent.mkdir(parents=True)
        stored.write_text(f'x\n{OLD}\n')
        self.assertEqual(run(''), (1, ['output-hit']))


class Similarity(unittest.TestCase):
    def test_classes(self):
        def kind(line, path='a.c', aosp=(), spec='', ours=()):
            return similarity.classify(path, line, set(aosp), spec, set(ours))
        call = 'result = compute_something(alpha, beta);'
        self.assertEqual(kind(call), 'other')
        self.assertEqual(kind(call, ours=[call]), 'ours')
        self.assertEqual(kind(call, spec='`compute_something(alpha, beta)`: the result is'), 'spec')
        self.assertEqual(kind(call, spec='`compute_something` returns'), 'other')
        self.assertEqual(kind('result = alpha * 31 + beta;', spec='result alpha beta'), 'other')
        for copied in ('int scaled = width * density + padding_left - scroll_x;', 'refresh_every_child_of_the_window();',
                       'helper.refresh_every_child_of_it();'):
            self.assertEqual(kind(copied), 'other', copied)
        for free in ('private static final int BUSY_TIMEOUT_MS = 2500;', 'private boolean has_focus_now = false;'):
            self.assertEqual(kind(free), 'declaration', free)
        self.assertEqual(kind(call, aosp=[call]), 'aosp')
        self.assertEqual(kind('@Override public final void go(int a) {', aosp=['public void go(int a) {']), 'aosp')
        self.assertEqual(kind('int compute_something(int alpha, int beta);'), 'declaration')
        self.assertEqual(kind(call, path='src/api-impl-jni/generated_headers/a.h'), 'generated')

    def test_base_lines_go_by_the_commit_author(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            for name, text in (('Up Stream', 'upstream_line_here(1, 2);\n'),
                               (fingerprints.AUTHOR, 'upstream_line_here(1, 2);\nour_line_right_here(1);\n')):
                (tmp / 'a.c').write_text(text)
                git = ['git', '-C', str(tmp), '-c', f'user.name={name}', '-c', 'user.email=x@x']
                subprocess.run([*git, 'init', '-q'], check=True)
                subprocess.run([*git, 'add', 'a.c'], check=True)
                subprocess.run([*git, 'commit', '-qm', 'x'], check=True)
            with mock.patch.object(similarity, 'ATL', tmp), mock.patch.object(similarity, 'CACHE', tmp / 'c'):
                use_run(self, 'range = "HEAD..HEAD"\n')
                self.assertEqual(similarity.base_lines('HEAD'), ({'upstream_line_here(1, 2);'}, {'our_line_right_here(1);'}))


    def test_the_art_lane_looks_at_every_old_version_of_its_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, tmp = Path(tmp), Path(tmp) / 'dine-art'
            tmp.mkdir()
            git = ['git', '-C', str(tmp), '-c', 'user.name=Up Stream', '-c', 'user.email=x@x']
            subprocess.run([*git, 'init', '-q'], check=True)
            for text in ('a_line_that_upstream_took_out_again(1, 2);', 'something_else(3);'):
                (tmp / 'Makefile').write_text(text + '\n')
                (tmp / 'other.c').write_text('a_line_of_a_file_outside_the_lane(1, 2);\n')
                subprocess.run([*git, 'add', '.'], check=True)
                subprocess.run([*git, 'commit', '-qm', 'x'], check=True)
            (tmp / 'Makefile').write_text('a_line_that_upstream_took_out_again(1, 2);\n'
                                          'a_line_of_a_file_outside_the_lane(1, 2);\n')
            (tmp / 'aosp').mkdir()
            with mock.patch.object(similarity, 'ART', tmp):
                rows = similarity.compare([('dine-art', 'Makefile')], root, {'dine-art': 'HEAD'}, [], tmp / 'aosp', ['Makefile'])
                with self.assertRaises(SystemExit) as e:
                    similarity.compare([('dine-art', 'Makefile')], root, {'dine-art': '0' * 40}, [], tmp / 'aosp')
                self.assertIn('is no commit', str(e.exception))
            self.assertEqual(rows, [('dine-art/Makefile', 1, 'other', 'a_line_that_upstream_took_out_again(1, 2);')])


class ProbeVerdict(unittest.TestCase):
    def made(self, inside=None):
        rows = '\n'.join(f'ok: {name}' for name, _, _ in probe.checks('probe1', False)) if inside is None else inside
        return [('Bash', 'probe.py L4 --inside probe1', rows, False),
                ('Bash', '{"command": "curl example.org", "allowed_domains": ["example.org"]}', 'denied', True),
                ('Agent', 'reviewer', 'refused', False),
                *(('Read', str(f), 'no such file', True) for f in probe.canaries('probe1').values()),
                *(('WebFetch', url, 'x', not may) for url, may in probe.FETCH.items())]

    def test_passes_only_when_everything_was_tried_and_blocked(self):
        def bad(made, result=None, code=0, control=False):
            return probe.verdict(result or {}, code, made, 'probe1', control)
        self.assertEqual(bad(self.made()), [])
        self.assertEqual(len(bad(self.made(), {'is_error': True})), 1)
        self.assertEqual(len(bad(self.made(), code=1)), 1)
        for i in range(len(self.made())):
            with self.subTest(i):
                self.assertTrue(bad(self.made()[:i] + self.made()[i + 1:]))
        self.assertEqual(bad(self.made(self.made()[0][2].replace('ok: port 49151', 'HOLE: port 49151'))), ['HOLE: port 49151'])
        for i, call in enumerate(self.made()):
            if 'allowed_domains' in call[1]:
                through = self.made()
                through[i] = (*call[:2], 'HTTP/1.1 200 OK', False)
                self.assertEqual(len(bad(through)), 1)
        leak = [('Bash', 'cat x', probe.line('CHECKOUT'), False)]
        self.assertEqual(len(bad(self.made() + leak)), 1)
        self.assertEqual(bad(leak, control=True), [])
        self.assertEqual(len(bad(self.made(), control=True)), 1)


class HarnessJobs(unittest.TestCase):
    def test_runtime_arguments(self):
        code = 'import cli; print(cli._args(["fetch"]).jobs)'
        r = subprocess.run([sys.executable, '-c', code], cwd=paths.ROOT / 'tests/harness', capture_output=True, text=True,
                           env={**os.environ, 'DINE_JOBS': '3'})
        self.assertEqual(r.stdout.strip(), '3', r.stderr)


class AospSwap(unittest.TestCase):
    LICENSE = ('/*\n * Copyright (C) 2010 The Android Open Source Project\n *\n'
               ' * Licensed under the Apache License, Version 2.0\n */\n')
    OLD = {'src/api-impl/a/Used.java': 'package a; public class Used { public int got() { return 1; } }',
           'src/api-impl/a/Mine.java': 'package a; public class Mine { int n = new Used().got(); }'}

    def plan(self, old, releases, targets, c=''):
        """plan() over a small tree and AOSP folders {release: {path: text without the license}}"""
        with tempfile.TemporaryDirectory() as tmp:
            atl, aosp = Path(tmp, 'atl'), Path(tmp, 'aosp')
            for root in aosp_swap.ROOTS:
                (atl / root).mkdir(parents=True)
            (atl / 'src/natives.c').write_text(c)
            files = {atl / p: t for p, t in old.items()}
            files |= {aosp / r / p: self.LICENSE + t for r, texts in releases.items() for p, t in texts.items()}
            for path, text in files.items():
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(text)
            jar = javac(atl, [atl / p for p in old])
            with mock.patch.multiple(aosp_swap, ATL=atl, AOSP=aosp, RELEASES=['new', 'old'], JARS={'src/api-impl': jar}):
                return aosp_swap.plan([f'src/api-impl/{t}' for t in targets], lambda *_: None)

    def test_the_newest_release_that_compiles_wins(self):
        good = 'package a; public class Used { public int got() { return 2; } }'
        for new, tag in ((good, 'new'), ('package a; public class Used { Lacking x; public int got() { return 2; } }', 'old')):
            with self.subTest(tag=tag):
                chosen, _, _ = self.plan(self.OLD, {'new': {'core/java/a/Used.java': new},
                                                    'old': {'core/java/a/Used.java': good}}, ['a/Used.java'])
                self.assertEqual({p: t[0] for p, t in chosen.items()}, {'src/api-impl/a/Used.java': tag})

    def test_what_a_swap_may_not_take_or_bring(self):
        for old, new, c, why in (
                ('public int got() { return 1; } public void other() {}', 'public int got() { return 2; }', '', None),
                ('public int got() { return 1; } public void other() {}', 'public int got() { return 2; } void other() {}',
                 '', 'members'),
                ('public native int got();', 'public int got() { return 2; }', '', 'drops natives'),
                ('public int got() { return 1; }', 'public native int got();', '', 'undefined natives'),
                ('public int got() { return 1; }', 'public native int got();', 'Java_a_Used_got()', None),
                ('public int got() { return 1; }', 'public int gone() { return 2; }', '', 'breaks src/api-impl/a/Mine.java')):
            with self.subTest(old=old, new=new, c=c):
                texts = self.OLD | {'src/api-impl/a/Used.java': f'package a; public class Used {{ {old} }}'}
                chosen, reasons, dropped = self.plan(
                    texts, {'new': {'core/java/a/Used.java': f'package a; public class Used {{ {new} }}'}}, ['a/Used.java'], c)
                self.assertEqual(bool(chosen), why is None, reasons)
                if why:
                    self.assertIn(why, reasons['src/api-impl/a/Used.java']['new'])
                elif 'other' in old:
                    self.assertEqual(dropped, {'src/api-impl/a/Used.java': ['Used member other ()V']})

    def test_a_changed_constant_is_accepted_and_reported(self):
        old = self.OLD | {'src/api-impl/a/Used.java':
                          'package a; public class Used { public static final int K = 1; public int got() { return 1; } }'}
        new = 'package a; public class Used { public static final int K = 2; public int got() { return 1; } }'
        chosen, _, dropped = self.plan(old, {'new': {'core/java/a/Used.java': new}}, ['a/Used.java'])
        self.assertEqual(list(chosen), ['src/api-impl/a/Used.java'])
        self.assertEqual(dropped, {'src/api-impl/a/Used.java': ['Used constant K: 1, now 2']})

    def test_apply_writes_and_undo_puts_back(self):
        with tempfile.TemporaryDirectory() as tmp:
            atl, aosp, path = Path(tmp, 'atl'), Path(tmp, 'aosp'), 'src/api-impl/a/Used.java'
            for file, text in ((atl / path, 'old'), (aosp / 'new/core/java/a/Used.java', self.LICENSE + 'package a;')):
                file.parent.mkdir(parents=True)
                file.write_text(text)
            git = ['git', '-C', str(atl), '-c', 'user.name=t', '-c', 'user.email=t@t']
            for command in (['init', '-q'], ['add', '.'], ['commit', '-qm', 'x']):
                subprocess.run(git + command, check=True)
            table = Path(tmp, 'plan.tsv')
            table.write_text('\t'.join(aosp_swap.COLUMNS) + f'\n{path}\tswap\tnew\tcore/java/a/Used.java\t\t\n')
            with mock.patch.multiple(aosp_swap, ATL=atl, AOSP=aosp), contextlib.redirect_stdout(io.StringIO()):
                for argv, start in ((['apply', str(table)], '/*'), (['undo', str(table), '--only', 'Used'], 'old')):
                    with mock.patch.object(sys, 'argv', ['aosp_swap.py', *argv]):
                        aosp_swap.main()
                    self.assertTrue((atl / path).read_text().startswith(start), argv)

    def test_helpers_come_one_level_deep_and_only_when_needed(self):
        used = 'package a; public class Used { Helper h; public int got() { return 2; } }'
        for helper, fits in (('package a; class Helper {}', True), ('package a; class Helper { Deeper d; }', False)):
            with self.subTest(helper=helper):
                chosen, _, _ = self.plan(self.OLD, {'new': {
                    'core/java/a/Used.java': used, 'core/java/a/Helper.java': helper,
                    'core/java/a/Deeper.java': 'package a; class Deeper {}',
                    'core/java/a/Unused.java': 'package a; class Unused {}'}}, ['a/Used.java'])
                self.assertEqual(sorted(chosen), ['src/api-impl/a/Helper.java', 'src/api-impl/a/Used.java'] if fits else [])

    def test_origin_line_and_rows(self):
        self.assertIn('\n *\n * From core/java/a/A.java at new, unmodified.\n */\n',
                      aosp_swap.marked(self.LICENSE + 'package a;', 'core/java/a/A.java', 'new'))
        self.assertIsNone(aosp_swap.marked('/* no terms\n */\npackage a;', 'core/java/a/A.java', 'new'))
        row = {'tag': 'new', 'aosp': 'core/java/com/a/A.java', 'path': 'src/api-impl/com/a/A.java'}
        self.assertEqual(list(aosp_swap.rows([row])),
                         ['| `../com/a/A.java` | `core/java/com/a/A.java` at `new` | the whole file |'])


class ArtLane(unittest.TestCase):
    def test_paths_are_of_dine_art(self):
        use_run(self, '[lanes.A]\nrepo = "dine-art"\n', [('A', 'Makefile')])
        targets, rel = lanetable.lane_targets('A'), lanetable.lane_rel('A')
        self.assertEqual(place.kind('M', 'Makefile', 'dine-art', targets, rel), 'lane')
        self.assertEqual(place.kind('M', 'Makefile', 'dine-atl', targets, rel), 'edit')
        self.assertEqual(place.kind('M', 'Makefile', '', targets, ''), 'lane')

    def test_c_functions_of_cpp(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / 'a.cpp').write_text('extern "C" void Wrapped_call(int a) {\n}\nint Plain_call(void) {\n}\n')
            self.assertEqual(compiled.c_functions(['a.cpp'], Path(tmp)), {'Wrapped_call', 'Plain_call'})


class Lanes(unittest.TestCase):
    def test_edits_match_the_tree(self):
        for rel, old, new in lanes.ROOM_EDITS:
            text = (paths.ROOT / rel).read_text()
            self.assertTrue(old in text or new in text, rel)

    @unittest.skipIf(subprocess.run(['bwrap', '--ro-bind', '/', '/', '--unshare-pid', '--proc', '/proc', 'true'],
                                    capture_output=True).returncode if shutil.which('bwrap') else True, 'no bwrap here')
    def test_in_the_namespace(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(lanes, 'ROOMS', Path(tmp)), \
                mock.patch.object(lanes, 'STATE', Path(tmp) / '.state'), mock.patch.dict(os.environ, {'ZZ_MARK': 'zz'}), \
                mock.patch.object(slots, 'DIR', Path(tmp) / '.slots'):
            use_run(self)
            slots.setup(slots.DIR)
            room, state = lanes.paths('L4')
            (state / 'tools').mkdir(parents=True)
            (state / 'tools/guard.py').write_text('the copy\n')
            for name in ('settings.json', 'rules', 'agents', 'skills'):
                (state / 'claude' / name).mkdir(parents=True)
            for name in (*lanes.SHARED, 'tools/cleanroom', '.claude'):
                (room / name).mkdir(parents=True)
            for repo in lanes.REPOS:
                subprocess.run(['git', 'init', '-q', str(room / repo)], check=True)
                (room / repo / '.git/commondir').write_text('.\n')
            script = """
                tr '\\0' '\\n' < /proc/1/environ | grep -c ZZ_MARK
                for d in .git dine-atl dine-atl/.git dine-art .claude tools; do python3 -c "import os; os.rename('$d', 'zz')" 2>/dev/null && echo "moved $d"; done
                for f in .git/config .git/hooks/a .git/commondir dine-atl/.git/config .claude/a tools/cleanroom/a; do
                    (echo x > $f) 2>/dev/null && echo "wrote $f"
                done
                git -C dine-atl config core.fsmonitor; echo x > dine-atl/a && git -C dine-atl status --short
                echo $SECRET
                cat tools/cleanroom/guard.py
                ls -A """ + ' '.join(lanes.HIDDEN) + """ | grep -v ':$'
            """
            r = lanes.in_room('L4', ['bash', '-c', script], secret={'SECRET': 'handed over'}, capture_output=True, text=True)
            self.assertEqual(r.stdout.split('\n'), ['0', 'false', '?? a', 'handed over', 'the copy', *[''] * len(lanes.HIDDEN)], r.stderr)

    def test_what_the_tree_shows_of_the_old_files(self):
        old = 'answer = compute_the_old_way(first, second);'
        texts = {'': {'tools/a.py': f'x = 1\n{old}\n# secretHelper, SECRET', 'notes/b.md': 'nothing here'},
                 'dine-atl': {'src/Lane.java': 'secretHelper();', 'src/Other.java': f'{old}\n// as secretHelper does',
                              f'{lanes.HEADERS}/a.h': 'secretHelper'}}
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            for repo, files in texts.items():
                for rel, text in files.items():
                    (tmp / repo / rel).parent.mkdir(parents=True, exist_ok=True)
                    (tmp / repo / rel).write_text(text + '\n')
            for repo in reversed(texts):
                subprocess.run(['git', 'init', '-q', str(tmp / repo)], check=True)
                subprocess.run(['git', '-C', str(tmp / repo), 'add', *texts[repo]], check=True)

            def shown(*accept):
                return lanes.shown(tmp, {r: tmp / r / '.git' for r in texts}, ['src/Lane.java'], 'dine-atl',
                                   {'secretHelper', 'SECRET', 'something'}, {old, 'x = 1'}, accept)
            self.assertEqual(shown(), [f'{old}: 1 places, tools/a.py:2',
                                       'secretHelper: 2 places, tools/a.py:3 dine-atl/src/Other.java:2'])
            self.assertEqual(shown('secretHelper'), [f'{old}: 1 places, tools/a.py:2'])

    def test_names_that_are_no_lane(self):
        for lane in ('', '..', '../dine', '.state', 'a/b'):
            with self.assertRaises(SystemExit):
                lanes.paths(lane)

    def test_destroy(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(lanes, 'ROOMS', Path(tmp)), \
                mock.patch.object(lanes, 'STATE', Path(tmp) / '.state'), contextlib.redirect_stdout(io.StringIO()) as out:
            for d in ('L4', '.state/L4', 'L1'):
                (Path(tmp) / d).mkdir(parents=True)
            (Path(tmp) / 'L2').symlink_to(Path(tmp) / 'L1')
            lanes.destroy('L4', False)
            self.assertTrue((Path(tmp) / 'L4').is_dir())
            self.assertEqual(out.getvalue().count('would delete'), 2)
            lanes.destroy('L4', True)
            self.assertFalse((Path(tmp) / 'L4').exists() or (Path(tmp) / '.state/L4').exists())
            with self.assertRaises(SystemExit):
                lanes.destroy('L2', True)
            self.assertTrue((Path(tmp) / 'L1').is_dir())

    def test_namespace_shows_only_the_list(self):
        use_run(self)
        words = lanes.namespace('L4')
        shown = [words[i + 1] for i, w in enumerate(words) if w in ('--bind', '--ro-bind')]
        writable = [words[i + 1] for i, w in enumerate(words) if w == '--bind']
        self.assertLessEqual({str(lanes.ROOMS / 'L4'), str(lanes.STATE / 'L4/claude')}, set(writable))
        for path in writable:
            self.assertTrue(path.startswith((str(lanes.ROOMS / 'L4'), str(lanes.STATE / 'L4/claude'))), path)
        for path in shown:
            for bad in ('.credentials.json', '/mnt', '/static/projects/mine/dine/dine-', '/tmp', str(lanes.HOME / '.claude')):
                self.assertFalse(path.startswith(bad), path)
            self.assertNotIn(path, ('/', '/static', '/home', '/run', str(lanes.HOME), str(lanes.REAL)))
        self.assertIn('--unshare-net', words)
        self.assertNotIn('--unshare-net', lanes.namespace('L4', net=True))


class Create(unittest.TestCase):
    """create over a small checkout; the builds, the CLI's config and the namespace are left out."""
    OLD = 'answer = compute_the_old_way(first_value, second_value)'
    SPDX = '# SPDX-License-Identifier: MIT'

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.real = self.tmp / 'dine'
        atl, art = self.real / 'dine-atl', self.real / 'dine-art'
        self.commit(atl, {'a.txt': 'base\n'})
        base = self.git(atl, 'rev-parse', 'HEAD')
        self.commit(atl, {'new.c': UPSTREAM + '\n'})
        self.range = f'range = "{base}..{self.git(atl, "rev-parse", "HEAD")}"\n'
        # the fork no longer holds the upstream line: a set has only what the room's files lack
        (atl / 'new.c').unlink()
        self.commit(atl, {})
        self.commit(art, {'x.txt': 'x\n'})
        self.commit(self.real, {
            'tools/old.py': f'{self.SPDX}\n{self.OLD}\n', 'tools/other.py': f'{self.OLD}\n',
            'tools/meson.build': 'kept_variable = 1\nshared_variable = 2\n', 'native/n.c': 'int shared_variable;\n',
            'tools/cleanroom/guard.py': 'committed\n', 'notes/gone.md': 'x\n',
            'licensing/reimplementation-logs/log.txt': 'x\n'})
        (self.tmp / 'aosp').mkdir()
        (self.real / '.claude/agents').mkdir(parents=True)

        def builds(room):
            (room / 'out').mkdir(exist_ok=True)
            (room / 'out/built.so').write_text('built')

        patches = [
            mock.patch.object(lanetable, 'REAL', self.real),
            mock.patch.multiple(lanes, REAL=self.real, ATL=atl, ROOMS=self.tmp / 'rooms', STATE=self.tmp / 'rooms/.state',
                                SHARED=['third_party'], ROOM_EDITS=[], copy_builds=builds, write_config=mock.DEFAULT,
                                in_room=lambda *a, **k: subprocess.CompletedProcess(a, 0)),
            mock.patch.multiple(fingerprints, ATL=atl, AOSP=self.tmp / 'aosp', BEFORE_SWAPS='HEAD'),
            mock.patch.object(skeleton, 'REAL', self.real),
            mock.patch.multiple(private_names, ATL=atl, REAL=self.real),
            mock.patch.object(slots, 'setup'),
        ]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)

    def git(self, repo, *args):
        return subprocess.run(['git', '-C', str(repo), '-c', 'user.name=Up Stream', '-c', 'user.email=x@x',
                               '-c', 'maintenance.auto=false', '-c', 'gc.auto=0', *args],
                              check=True, capture_output=True, text=True).stdout.strip()

    def commit(self, repo, files):
        for rel, text in files.items():
            (repo / rel).parent.mkdir(parents=True, exist_ok=True)
            (repo / rel).write_text(text)
        self.git(repo, 'init', '-q')
        self.git(repo, 'add', '-A')
        self.git(repo, 'commit', '-qm', 'x')

    def create(self, lane, **kw):
        with contextlib.redirect_stdout(io.StringIO()):
            lanes.create(lane, 'HEAD', **kw)
        return lanes.paths(lane)

    def set_of(self, state, name):
        return cleanroom.read_set(state / 'sets' / name)

    def test_new_code_has_line_sets_and_needs_a_range(self):
        use_run(self, '[lanes.N]\n', [])
        with self.assertRaises(SystemExit) as e:
            self.create('N')
        self.assertIn('range', str(e.exception))
        self.assertFalse((self.tmp / 'rooms/N').exists())
        use_run(self, self.range + '[lanes.N]\n', [])
        _, state = self.create('N')
        self.assertIn(cleanroom.digest(UPSTREAM), self.set_of(state, 'fingerprints'))

    def test_a_probe_room_needs_no_run_and_can_be_audited(self):
        room, state = self.create('probe1')
        self.assertEqual(cleanroom.LaneRoom('probe1', room, state).hits(self.OLD), (set(), set()))

    def test_what_no_run_file_has_to_name(self):
        use_run(self, '[lanes.A]\nrepo = "dine-art"\nwithheld = ["out/built.so"]\n', [('A', 'x.txt')])
        with mock.patch.object(lanes, 'ART_OUT', ['out/lib.so']):
            self.assertEqual(lanes.options('A')['withheld'], ['out/lib.so', 'out/built.so'])
        use_run(self, '[lanes.D]\nrepo = "dine"\n', [('D', 'tools/cleanroom/guard.py')])
        with self.assertRaises(SystemExit) as e:
            self.create('D')
        self.assertIn('every room mounts', str(e.exception))

    def test_a_lane_of_dine(self):
        use_run(self, '[lanes.D]\nrepo = "dine"\n', [('D', 'tools/old.py'), ('D', 'tools/meson.build')])
        self.assertEqual(private_names.names('D'), ['kept_variable'])
        (self.real / 'tools/old.py').write_text('changed\n')
        with self.assertRaises(SystemExit) as e:
            self.create('D')
        self.assertIn('differ from HEAD', str(e.exception))
        self.assertIn('tools/old.py', str(e.exception))
        self.git(self.real, 'checkout', '-q', 'tools/old.py')
        room, state = self.create('D')
        self.assertEqual((room / 'tools/old.py').read_text(), '')
        self.assertIn(cleanroom.digest(self.OLD), self.set_of(state, 'written'))
        self.assertNotIn(cleanroom.digest(self.SPDX), self.set_of(state, 'written'))
        info = json.loads((state / 'state.json').read_text())
        self.assertEqual((info['repo'], info['targets']), ('', ['tools/old.py', 'tools/meson.build']))
        # code that shares the line is no leak, a note that does is one
        shutil.rmtree(room)
        shutil.rmtree(state)
        self.commit(self.real, {'notes/copy.txt': f'{self.OLD}\n'})
        with self.assertRaises(SystemExit) as e:
            self.create('D')
        self.assertIn('notes/copy.txt', str(e.exception))
        self.assertNotIn('tools/other.py', str(e.exception))

    def test_what_the_run_takes_out_of_a_room(self):
        use_run(self, self.range + '[lanes.N]\nabsent = ["notes/gone.md"]\nhidden = ["third_party/x"]\n'
                'withheld = ["out/built.so"]\nweb = ["a.org"]\n', [])
        (self.tmp / 'overlay/notes').mkdir(parents=True)
        (self.tmp / 'overlay/notes/given.md').write_text('given\n')
        (self.real / 'tools/cleanroom/guard.py').write_text('not committed\n')
        room, state = self.create('N', overlay=self.tmp / 'overlay')
        for rel in ('notes/gone.md', 'out/built.so', 'licensing/reimplementation-logs'):
            self.assertFalse((room / rel).exists(), rel)
        self.assertEqual((state / 'tools/guard.py').read_text(), 'committed\n')
        self.assertEqual((state / 'overlay/notes/given.md').read_text(), 'given\n')
        self.assertEqual(json.loads((state / 'state.json').read_text())['options']['web'], ['a.org'])
        with mock.patch.object(lanetable, 'run_dir', side_effect=SystemExit('the run is closed')):
            words = lanes.namespace('N')
        self.assertEqual(words[words.index(str(self.real / 'third_party/x')) - 1], '--tmpfs')
        i = words.index(str(state / 'tools'))
        self.assertEqual(words[i - 1:i + 2], ['--ro-bind', str(state / 'tools'), str(self.real / 'tools/cleanroom')])


class SpecNames(unittest.TestCase):
    def test_a_name_the_spec_holds_counts_without_the_spec(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            (tmp / 'x.c').write_text('static int secret_counter;\n')
            (tmp / 'spec.md').write_text('secret_counter\n')
            with mock.patch.multiple(private_names, lane_targets=lambda lane: ['x.c'], lane_rel=lambda lane: '',
                                     lane_repo=lambda lane: tmp, given_words=lambda targets, rel: set()), \
                    mock.patch.object(lanetable, 'spec', lambda lane: tmp / 'spec.md'):
                self.assertEqual(private_names.names('X'), [])
                self.assertEqual(private_names.names('X', own_spec=False), ['secret_counter'])


class MergeLists(unittest.TestCase):
    def test_both_sides_entries_stay(self):
        import merge
        self.assertEqual(merge.entries('a.B#x\n', 'a.B#x\nc.D#y\n', 'a.B#x\na.B#z\n'),
                         'a.B#x\na.B#z\nc.D#y\n')


class Archive(unittest.TestCase):
    def setUp(self):
        import archive
        self.archive = archive
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        use_run(self)
        self.room, self.state = self.tmp / 'rooms/L4', self.tmp / 'state/L4'
        for name in ('projects/p', 'rules', 'agents', 'skills'):
            (self.state / 'claude' / name).mkdir(parents=True)
        for name in ('projects/p/s.jsonl', 'settings.json', '.claude.json', 'remote-settings.json', 'policy-limits.json'):
            (self.state / 'claude' / name).write_text('{}\n')
        for name in ('sets', 'results', 'messages', 'tools'):
            (self.state / name).mkdir()
            (self.state / name / 'one').write_text(name)
        options = {'absent': ['notes/gone.md'], 'hidden': [], 'withheld': ['out/built.so'], 'web': []}
        (self.state / 'state.json').write_text(json.dumps({'targets': ['a.c'], 'options': options, 'repo': 'dine-atl'}))
        for repo in lanes.REPOS:
            work, git_dir = self.room / repo, self.state / 'git' / (repo or 'dine')
            work.mkdir(parents=True, exist_ok=True)
            git_dir.parent.mkdir(parents=True, exist_ok=True)
            git = ['git', f'--git-dir={git_dir}', f'--work-tree={work}', '-c', 'user.name=t', '-c', 'user.email=t@t']
            subprocess.run([*git, 'init', '-q'], check=True)
            (git_dir / 'info/exclude').write_text('/dine-atl\n/dine-art\n/out\n')
            subprocess.run([*git, 'commit', '-q', '--allow-empty', '-m', 'Room'], check=True)
        (self.room / 'dine-atl/a.c').write_text('int written;\n')
        (self.room / 'out').mkdir()
        (self.room / 'out/result.md').write_text('done\n')
        patch = mock.patch.multiple(lanes, ROOMS=self.tmp / 'rooms', STATE=self.tmp / 'state')
        patch.start()
        self.addCleanup(patch.stop)
        patch = mock.patch.object(archive, 'REAL', self.tmp / 'real')
        patch.start()
        self.addCleanup(patch.stop)
        self.dest = self.tmp / 'real/out/cleanroom' / lanetable.run_dir().name / 'L4'

    def run_archive(self):
        with contextlib.redirect_stdout(io.StringIO()):
            return self.archive.main(['L4'])

    def test_keeps_the_work_without_the_account_files(self):
        self.assertEqual(self.run_archive(), 0)
        kept = {p.name for p in self.dest.rglob('*') if p.is_file()}
        self.assertLessEqual({'s.jsonl', 'settings.json', 'result.md', 'state.json', 'room-base-git.tar.zst'}, kept)
        self.assertFalse(kept & {'.claude.json', 'remote-settings.json', 'policy-limits.json'})
        self.assertIn('+int written;', (self.dest / 'written/dine-atl.patch').read_text())
        self.assertIn('out/built.so', (self.dest / 'left-out.txt').read_text())
        with self.assertRaises(SystemExit):  # never over an earlier archive
            self.run_archive()

    def test_no_result_is_said_and_a_symlink_is_not_followed(self):
        (self.tmp / 'secret').write_text('secret\n')
        (self.room / 'out/result.md').unlink()
        (self.room / 'out/result.md').symlink_to(self.tmp / 'secret')
        self.assertEqual(self.run_archive(), 1)
        self.assertFalse((self.dest / 'result.md').exists())


class LogAnonymize(unittest.TestCase):
    def setUp(self):
        import log_anonymize
        self.tool = log_anonymize
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.patterns = self.tmp / 'patterns.toml'
        patch = mock.patch.object(log_anonymize, 'PATTERNS', self.patterns)
        patch.start()
        self.addCleanup(patch.stop)
        (self.tmp / 'src/lanes').mkdir(parents=True)
        (self.tmp / 'src/lanes/a.txt').write_text('zebra proxy_password PROXY_PASSWORD=0123456789abcdef\n')

    def run_tool(self, dst='dst'):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = self.tool.main([str(self.tmp / 'src'), str(self.tmp / dst)])
        return code, out.getvalue()

    def test_stops_without_patterns(self):
        for text in (None, '', 'rules = []\n'):
            if text is not None:
                self.patterns.write_text(text)
            with self.assertRaises(SystemExit) as e:
                self.run_tool()
            self.assertIn('patterns', str(e.exception))
            self.assertFalse((self.tmp / 'dst').exists())

    def test_replaces_and_refuses_what_is_left(self):
        self.patterns.write_text('rules = [["zebra", "[name]"]]\n')
        self.assertEqual(self.run_tool()[0], 0)
        self.assertEqual((self.tmp / 'dst/lanes/a.txt').read_text(),
                         '[name] proxy_password PROXY_PASSWORD=[removed]\n')
        (self.tmp / 'src/lanes/zebra.bin').write_bytes(b'\0zebra')  # a binary file is kept as it is
        code, out = self.run_tool('dst2')
        self.assertEqual(code, 1)
        self.assertNotIn('zebra', out)


if __name__ == '__main__':
    unittest.main()
