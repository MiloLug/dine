#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
import os
import re
import signal
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from dine import paths

GENERATOR = paths.ROOT / "dine-atl/build-aux/jni_calls.py"
RUNTIME = paths.ROOT / "dine-atl/src/jni_calls"
EMBEDDER = paths.ROOT / "dine-art/art/runtime"
AOSP_JNI = paths.ROOT / "dine-art/libnativehelper/include/nativehelper/jni.h"
JDK = Path("/usr/lib/jvm/java-8-openjdk")

RT_JAR = JDK / "jre/lib/rt.jar"
JVM_DIR = JDK / "jre/lib/amd64/server"
JDK_INCLUDES = [f"-I{JDK}/include", f"-I{JDK}/include/linux"]

# Java type: the C spelling of a value that a wrong width or signedness would change.
PRIMITIVES = {
    "boolean": "JNI_TRUE",
    "byte": "-128",
    "char": "65535",
    "short": "-32768",
    "int": "-2147483647",
    "long": "-9223372036854775807LL",
    "float": "1.5f",
    "double": "-2.25",
}

FIXTURES = {
    "p/Types.java": "package p; public class Types {" + "".join(
        f"""
        public {t} f_{t}; public static {t} s_{t};
        public {t} m_{t}({t} x) {{ return x; }}
        public static {t} sm_{t}({t} x) {{ return x; }}""" for t in PRIMITIVES) + """
        public static double mix(boolean z, byte b, char c, short s, int i, long j, float f, double d,
                                 Object l) {
            return 0.0 + (z ? 1 : 0) + b + c + s + i + j + f + d + l.hashCode();
        }
    }""",
    "p/Refs.java": """package p; public abstract class Refs {
        public abstract String string(); public abstract Class<?> type();
        public abstract Throwable throwable(); public abstract Exception exception();
        public abstract boolean[] z(); public abstract byte[] b(); public abstract char[] c();
        public abstract short[] s(); public abstract int[] i(); public abstract long[] j();
        public abstract float[] f(); public abstract double[] d();
        public abstract String[] strings(); public abstract int[][] grid();
        public abstract void take(String a, Class<?> b, Throwable c, int[] d, Object[] e, Object f);
    }""",
    "p/Animal.java": """package p; public class Animal {
        public final int legs; public String name = "animal";
        private int secret = 99;
        public static int count; public static final int LIMIT = 10;
        public int dollar$field;
        public Animal(int legs, String name) { this.legs = legs; this.name = name; }
        private Animal() { legs = 0; }
        public int speak() { return 1; }
        public int walk() { return legs; }
        private int hide() { return 5; }
        int near() { return 3; }
        protected static int twice(int x) { return 2 * x; }
        public void fail() { throw new IllegalStateException("failed"); }
        public static int failStatic() { throw new IllegalStateException("failed"); }
        public int dollar$method() { return 12; }
    }""",
    "p/Pet.java": """package p; public interface Pet {
        int TAG = 42;
        default int cuddle() { return 7; }
        int speak();
        static int onlyOnPet() { return 1; }
    }""",
    "p/Dog.java": """package p; public class Dog extends Animal implements Pet {
        public Dog() { super(4, "dog"); }
        public int speak() { return 2; }
        public int hide() { return 6; }
    }""",
    "p/Cat.java": """package p; public class Cat extends Dog {
        public int cuddle() { return 8; }
    }""",
    "p/Racy.java": "package p; public class Racy { public static int bump() { return 21; } }",
    "p/Broken.java": """package p; public class Broken {
        static { if (true) throw new IllegalStateException("broken initialiser"); }
        public static void run(int x) {}
    }""",
    "p/Box.java": """package p; public class Box<T> {
        public void put(T x) {} public Object get() { return null; }
    }""",
    "p/IntBox.java": """package p; public class IntBox extends Box<Integer> {
        public void put(Integer x) {} public String get() { return null; }
    }""",
    # javac gives Shown bridges for both methods of its invisible superclass.
    "p/Shown.java": """package p; public class Shown extends Unseen { public void show(String x) {} }
    class Unseen { public void show(int x) {} public void show(Object x) {} public void once() {} }""",
    "p/Order.java": """package p; public abstract class Order extends OrderBase implements OrderFace {}
    class OrderBase { public static int field; }
    interface OrderFace { String field = "x"; }""",
    "p/Narrowed.java": """package p; public abstract class Narrowed implements Wide, Narrow {}
    interface Wide { Object value(); }
    interface Narrow extends Wide { String value(); }""",
    "p/Outer.java": """package p; public class Outer {
        public class Inner { public class Deep { public int x; } }
        public static class Sealed { private Sealed(int x) {} }
        static { new Sealed(1); }
    }""",
    "p/Event.java": "package p; public class Event {}",
    "p/sub/Event.java": "package p.sub; public class Event { public static class Entry {} }",
    "p/Handler.java": """package p; public class Handler {
        public void on(Event e, int x) {} public void on(p.sub.Event e, int x) {}
        public void on(String s) {}
        public void entry(java.util.Map.Entry<?, ?> e) {} public void entry(p.sub.Event.Entry e) {}
        public void entry(int[][] x) {} public void entry(String... x) {}
    }""",
    "p/A_B.java": "package p; public class A_B { public void c() {} }",
    "p/A.java": "package p; public class A { public void B_c() {} }",
    "p/get.java": "package p; public class get { public void Event_x() {} }",
    "p/CLASS.java": "package p; public class CLASS { public void Pet() {} }",
    "p/Unicod\u00e9.java": "package p; public class Unicod\u00e9 { public static int \u00e9t\u00e9 = 4, \U00020000 = 5; }",
}
FIRST_VERSION = {
    "p/Changed.java": """package p; public class Changed {
        public static int gone(int x) { return x; } public int lost; public Changed(long x) {}
    }""",
    "p/Gone.java": "package p; public class Gone { public static void run(int x) {} }",
}
SECOND_VERSION = {"p/Changed.java": "package p; public class Changed { public int other; }"}

EXAMPLE = """\
java.util.ArrayList
  size
  remove(int) as removeAt
  remove(Object)
java.awt.Point
  new(int, int)
  field x
java.util.Map$Entry
  getKey
java.lang.Class as JavaClass
java.lang.String
"""


def setUpModule():
    global work, main_jar, first_jar, second_jar
    temporary = tempfile.TemporaryDirectory()
    unittest.addModuleCleanup(temporary.cleanup)
    work = Path(temporary.name)
    main_jar = compile_java("main", FIXTURES)
    first_jar = compile_java("first", FIRST_VERSION)
    second_jar = compile_java("second", SECOND_VERSION)
    (work / "aosp").mkdir()
    (work / "aosp/jni.h").symlink_to(AOSP_JNI)


def compile_java(name, sources):
    source_dir, class_dir, jar = work / f"{name}-src", work / name, work / f"{name}.jar"
    class_dir.mkdir()
    for path, text in sources.items():
        (source_dir / path).parent.mkdir(parents=True, exist_ok=True)
        (source_dir / path).write_text(text, encoding="utf-8")
    subprocess.run([JDK / "bin/javac", "-encoding", "UTF-8", "-d", class_dir,
                    *(source_dir / path for path in sources)],
                   check=True, env={**os.environ, "LC_ALL": "C.UTF-8"})
    with zipfile.ZipFile(jar, "w") as archive:
        for path in sorted(class_dir.rglob("*.class")):
            archive.write(path, path.relative_to(class_dir))
    return jar


def build(command):
    return subprocess.run([str(part) for part in command], capture_output=True, text=True)


class Case(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(dir=work))
        self.list = self.dir / "calls.txt"
        self.header = self.dir / "jni_calls.h"
        self.source = self.dir / "jni_calls.c"

    def run_generator(self, text, jars=None, **environment):
        self.list.write_bytes(text if isinstance(text, bytes) else text.encode())
        return subprocess.run(
            [sys.executable, GENERATOR, "--list", self.list, "--header", self.header,
             "--source", self.source, *(jars or [main_jar, RT_JAR])],
            capture_output=True, text=True, env={**os.environ, **environment})

    def generate(self, text, jars=None):
        result = self.run_generator(text, jars)
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))
        return self.header.read_text("utf-8"), self.source.read_text("utf-8")

    def check_declares(self, text, *declarations):
        header = self.generate(text)[0]
        for declaration in declarations:
            self.assertIn(f"\nstatic inline {declaration}\n", header)

    def check_errors(self, text, expected, jars=None):
        """expected maps a line number to a pattern; a line may have one error only."""
        result = self.run_generator(text, jars)
        self.assertEqual(result.returncode, 1, result.stderr)
        errors = result.stderr.splitlines()
        self.assertEqual(len(errors), len(expected), result.stderr)
        for error, (line, pattern) in zip(errors, expected.items()):
            self.assertRegex(error, rf"^{re.escape(str(self.list))}:{line}: .*{pattern}")
        self.assertFalse(self.header.exists() or self.source.exists())


class GeneratorTest(Case):
    def test_is_executable(self):
        self.assertTrue(os.access(GENERATOR, os.X_OK))
        self.assertTrue(GENERATOR.read_text().startswith("#!/usr/bin/env python3\n"))

    def test_example(self):
        header, source = self.generate(EXAMPLE)
        self.assertIn('#include "jni_calls_rt.h"', header)
        for wrapper in (
            "/* int java.util.ArrayList.size() */\n"
            "static inline jint jc_ArrayList_size(JNIEnv *env, jobject self)\n",
            "/* java.lang.Object java.util.ArrayList.remove(int) */\n"
            "static inline jobject jc_ArrayList_removeAt(JNIEnv *env, jobject self, jint p0)\n",
            "/* boolean java.util.ArrayList.remove(java.lang.Object) */\n"
            "static inline jboolean jc_ArrayList_remove(JNIEnv *env, jobject self, jobject p0)\n",
            "/* java.awt.Point(int, int) */\n"
            "static inline jobject jc_Point_new(JNIEnv *env, jint p0, jint p1)\n",
            "/* int java.awt.Point.x */\n"
            "static inline jint jc_get_Point_x(JNIEnv *env, jobject self)\n",
            "/* int java.awt.Point.x */\n"
            "static inline void jc_set_Point_x(JNIEnv *env, jobject self, jint value)\n",
            "/* java.lang.Object java.util.Map$Entry.getKey() */\n"
            "static inline jobject jc_Map_Entry_getKey(JNIEnv *env, jobject self)\n",
        ):
            self.assertIn(wrapper, header)
        for enumerator in ("JC_CLASS_ArrayList", "JC_CLASS_Map_Entry", "JC_CLASS_JavaClass",
                           "JC_CLASS_String", "JC_ArrayList_size", "JC_ArrayList_removeAt"):
            self.assertRegex(header, rf"\n    {enumerator},\n")
        self.assertIn('"java/util/Map$Entry"', source)

    def test_static_members(self):
        self.check_declares(
            "java.lang.System\n  nanoTime\np.Animal\n  field count\n  field LIMIT\n  twice",
            "jlong jc_System_nanoTime(JNIEnv *env)",
            "jint jc_get_Animal_count(JNIEnv *env)",
            "void jc_set_Animal_count(JNIEnv *env, jint value)",
            "jint jc_get_Animal_LIMIT(JNIEnv *env)",
            "jint jc_Animal_twice(JNIEnv *env, jint p0)")
        self.assertNotIn("jc_set_Animal_LIMIT", self.header.read_text())
        self.assertIn("/* static int p.Animal.twice(int) */", self.header.read_text())

    def test_final_instance_field_has_no_setter(self):
        self.check_declares("p.Animal\n  field legs",
                            "jint jc_get_Animal_legs(JNIEnv *env, jobject self)")
        self.assertNotIn("jc_set_", self.header.read_text())

    def test_reference_types(self):
        returns = {"string": "jstring", "type": "jclass", "throwable": "jthrowable",
                   "exception": "jobject", "z": "jbooleanArray", "b": "jbyteArray",
                   "c": "jcharArray", "s": "jshortArray", "i": "jintArray", "j": "jlongArray",
                   "f": "jfloatArray", "d": "jdoubleArray", "strings": "jobjectArray",
                   "grid": "jobjectArray"}
        self.check_declares(
            "p.Refs\n  take\n" + "".join(f"  {name}\n" for name in returns),
            "void jc_Refs_take(JNIEnv *env, jobject self, jstring p0, jclass p1, jthrowable p2, "
            "jintArray p3, jobjectArray p4, jobject p5)",
            *(f"{c} jc_Refs_{name}(JNIEnv *env, jobject self)" for name, c in returns.items()))

    def test_primitive_types(self):
        self.check_declares(
            "p.Types\n" + "".join(f"  field f_{t}\n  field s_{t}\n  m_{t}\n" for t in PRIMITIVES),
            *(line for t in PRIMITIVES for line in (
                f"j{t} jc_get_Types_f_{t}(JNIEnv *env, jobject self)",
                f"void jc_set_Types_f_{t}(JNIEnv *env, jobject self, j{t} value)",
                f"j{t} jc_get_Types_s_{t}(JNIEnv *env)",
                f"void jc_set_Types_s_{t}(JNIEnv *env, j{t} value)",
                f"j{t} jc_Types_m_{t}(JNIEnv *env, jobject self, j{t} p0)")))

    def test_inherited_members(self):
        self.check_declares(
            "p.Cat\n  speak\n  walk\n  near\n  twice\n  cuddle\n  hide\n  field legs\n  field TAG\n"
            "  hashCode\np.Pet\n  speak\n  onlyOnPet\n  hashCode\n  getClass",
            "jint jc_Cat_walk(JNIEnv *env, jobject self)",
            "jint jc_Cat_twice(JNIEnv *env, jint p0)",
            "jint jc_Cat_hide(JNIEnv *env, jobject self)",
            "jint jc_get_Cat_legs(JNIEnv *env, jobject self)",
            "jint jc_get_Cat_TAG(JNIEnv *env)",
            "jint jc_Pet_onlyOnPet(JNIEnv *env)",
            "jint jc_Pet_hashCode(JNIEnv *env, jobject self)",
            "jclass jc_Pet_getClass(JNIEnv *env, jobject self)")

    def test_search_order(self):
        self.check_declares("p.Order\n  field field\np.Narrowed\n  value",
                            "jstring jc_get_Order_field(JNIEnv *env)",
                            "jstring jc_Narrowed_value(JNIEnv *env, jobject self)")

    def test_bridges(self):
        self.check_declares(
            "p.IntBox\n  put\n  get\n  put(Object) as putAny\np.Shown\n  once\n  show(int) as showInt\n"
            "java.nio.file.Path\n  compareTo",
            "void jc_IntBox_put(JNIEnv *env, jobject self, jobject p0)",
            "jstring jc_IntBox_get(JNIEnv *env, jobject self)",
            "void jc_Shown_showInt(JNIEnv *env, jobject self, jint p0)")
        source = self.source.read_text()
        self.assertIn('"put", "(Ljava/lang/Integer;)V"', source)
        self.assertIn('"put", "(Ljava/lang/Object;)V"', source)
        self.assertIn('"get", "()Ljava/lang/String;"', source)
        self.assertIn('"compareTo", "(Ljava/nio/file/Path;)I"', source)

    def test_bridge_to_an_invisible_superclass_is_an_overload(self):
        self.check_errors("p.Shown\n  show",
                          {2: r"ambiguous(?=.* show\(int\))(?=.* show\(Object\)).* show\(String\)"})

    def test_nested_classes_and_dollar_names(self):
        self.check_declares(
            "p.Outer$Inner$Deep\n  new\n  field x\np.Outer$Sealed\n  new\n"
            "p.Animal\n  dollar$method\n  field dollar$field",
            "jobject jc_Outer_Inner_Deep_new(JNIEnv *env, jobject p0)",
            "jint jc_get_Outer_Inner_Deep_x(JNIEnv *env, jobject self)",
            "jobject jc_Outer_Sealed_new(JNIEnv *env, jint p0)",
            "jint jc_Animal_dollar_method(JNIEnv *env, jobject self)",
            "jint jc_get_Animal_dollar_field(JNIEnv *env, jobject self)")
        self.assertIn('"dollar$method"', self.source.read_text())

    def test_parameter_types(self):
        self.generate("p.Handler\n"
                      "  on(p.Event, int) as a\n  on(p.sub.Event,int) as b\n  on( String ) as c\n"
                      "  entry(Map$Entry) as d\n  entry(int[][]) as e\n  entry(String[]) as f\n"
                      "java.lang.Object\n  wait() as wait0\n  wait(long)")
        for descriptor in ("(Lp/Event;I)V", "(Lp/sub/Event;I)V", "(Ljava/lang/String;)V",
                           "(Ljava/util/Map$Entry;)V", "([[I)V", "([Ljava/lang/String;)V", "()V", "(J)V"):
            self.assertIn(f'"{descriptor}"', self.source.read_text())

    def test_comments_blank_lines_and_names_like_keywords(self):
        self.check_declares("# nothing\n\n  # nothing\njava.util.ArrayList # a list\n\n\tsize\t# tab\r\n"
                            "  get as field\njava.util.Map$Entry  as  Pair\n  getKey  as  key\n",
                            "jint jc_ArrayList_size(JNIEnv *env, jobject self)",
                            "jobject jc_ArrayList_field(JNIEnv *env, jobject self, jint p0)",
                            "jobject jc_Pair_key(JNIEnv *env, jobject self)")

    def test_first_jar_wins(self):
        text = "p.Changed\n  gone"
        self.check_errors(text, {2: "unknown member"}, [second_jar, first_jar, RT_JAR])
        self.generate(text, [first_jar, second_jar, RT_JAR])

    def test_output_depends_only_on_input(self):
        texts = []
        for seed in "1", "2":
            self.setUp()
            result = self.run_generator(EXAMPLE, PYTHONHASHSEED=seed)
            self.assertEqual(result.returncode, 0, result.stderr)
            texts.append((self.header.read_bytes(), self.source.read_bytes()))
        self.assertEqual(*texts)

    def test_writes_only_changed_files(self):
        self.generate("p.Animal\n  speak")
        for path in self.header, self.source:
            os.utime(path, (1, 1))
        self.generate("p.Animal # the same\n  speak")
        self.assertEqual([p.stat().st_mtime for p in (self.header, self.source)], [1, 1])
        self.generate("p.Animal\n  speak as talk")
        self.assertNotEqual(self.header.stat().st_mtime, 1)
        self.assertEqual(self.source.stat().st_mtime, 1)

    def test_errors_leave_old_output(self):
        self.generate("p.Animal")
        before = self.header.read_bytes(), self.source.read_bytes()
        self.assertEqual(self.run_generator("p.Animal\n  speak\n  nope").returncode, 1)
        self.assertEqual((self.header.read_bytes(), self.source.read_bytes()), before)


class ErrorTest(Case):
    def test_every_error_is_reported_at_its_line(self):
        self.check_errors(
            "p.Nope\n  anything\n  bad(\np.Animal\n  nope\n  speak(int)\n  field speak\n  new\n"
            "  speak\n  speak()\np.Animal as Other\n", {
                1: r"unknown class p\.Nope",
                3: "syntax",
                5: "unknown member nope",
                6: r"unknown member speak\(int\)",
                7: "unknown member field speak",
                8: r"ambiguous.* new\(int, String\), new\(\)$",
                10: "duplicate entry.*line 9",
                11: "duplicate entry.*line 4",
            })

    def test_unknown_member(self):
        self.check_errors("p.Dog\n  new(int)\n  onlyOnPet\np.Pet\n  new\np.Animal\n  field TAG",
                          {2: "unknown member", 3: "unknown member", 5: "unknown member",
                           7: "unknown member"})

    def test_private_member_of_superclass(self):
        self.check_errors("p.Cat\n  field secret\np.Pet\n  registerNatives",
                          {2: r"private.*p\.Animal", 4: r"private.*java\.lang\.Object"})
        self.check_declares("p.Animal\n  hide\n  field secret\n  new() as blank",
                            "jint jc_Animal_hide(JNIEnv *env, jobject self)",
                            "jint jc_get_Animal_secret(JNIEnv *env, jobject self)",
                            "jobject jc_Animal_blank(JNIEnv *env)")

    def test_private_overload_of_superclass_does_not_count(self):
        self.check_errors("java.lang.Exception\n  printStackTrace\n"
                          "  printStackTrace(Throwable$PrintStreamOrWriter)",
                          {2: r"ambiguous(?!.*PrintStreamOrWriter)", 3: r"private.*java\.lang\.Throwable"})

    def test_candidates_can_be_pasted(self):
        result = self.run_generator("p.Handler\n  on\n  entry\n  on(Event, int)")
        candidates = {
            2: ["on(p.Event, int)", "on(p.sub.Event, int)", "on(String)"],
            3: ["entry(Map$Entry)", "entry(Event$Entry)", "entry(int[][])", "entry(String[])"],
            4: ["on(p.Event, int)", "on(p.sub.Event, int)"],
        }
        for error, (line, expected) in zip(result.stderr.splitlines(), candidates.items(), strict=True):
            self.assertRegex(error, f":{line}: ambiguous")
            self.assertCountEqual(re.findall(r"\w+\([^)]*\)", error.rpartition(": ")[2]), expected)
        pasted = candidates[2] + candidates[3]
        self.generate("p.Handler\n" + "".join(f"  {c} as c{i}\n" for i, c in enumerate(pasted)))

    def test_two_entries_with_one_c_name(self):
        self.check_errors("java.util.List\n  size\njava.awt.List\n  getRows\n"
                          "java.util.ArrayList\n  remove(int)\n  remove(Object)\n",
                          {3: "C name .*List.*line 1", 7: "C name jc_ArrayList_remove.*line 6"})
        self.check_errors("p.A\n  B_c\np.A_B\n  c\n"
                          "p.Outer$Inner$Deep as Event\n  field x\np.get\n  Event_x\n"
                          "p.Pet\np.CLASS\n  Pet",
                          {4: "C name jc_A_B_c.*line 2", 8: "C name jc_get_Event_x.*line 6",
                           11: "C name JC_CLASS_Pet.*line 9"})
        self.generate("java.util.List\njava.awt.List as AwtList\njava.awt.Point\n  getX\n  field x as getX")

    def test_syntax(self):
        lines = ["  size", "java.util.ArrayList", "  size(", "  remove(int,)", "  remove(int) as",
                 "  size as a-b", "  field size()", "  size extra", "  remove(List<String>)",
                 "java/util/List", "java.util.Map as 1", "java.util.Map Map", "java..util"]
        self.check_errors("\n".join(lines),
                          {n: "syntax" for n in range(1, len(lines) + 1) if n != 2})
        self.check_errors(b"java.util.ArrayList\n  si\xffze\n  nope", {2: "syntax", 3: "unknown member"})

    def test_missing_superclass(self):
        self.check_errors("p.Cat\n  speak", {2: r"unknown class java\.lang\.Object"}, [main_jar])


class CompileTest(Case):
    def test_unused_header_has_no_warnings(self):
        unit = self.dir / "unit.c"
        unit.write_text('#include "jni_calls.h"\n')
        units = [unit, self.source, RUNTIME / "jni_calls_rt.c"]
        for text in (EXAMPLE + "p.Types\n  m_float\n  mix\n  field s_int\np.Animal\n  fail\n"
                     "p.Unicod\u00e9\n  field \u00e9t\u00e9", "java.lang.String", ""):
            self.generate(text)
            for includes in JDK_INCLUDES, [f"-I{work}/aosp"]:
                for compiler in (["gcc", "-std=c99"], ["clang", "-std=c99"], ["clang", "-x", "objective-c"]):
                    with self.subTest(list=text, includes=includes, compiler=compiler):
                        result = build([*compiler, "-pedantic", "-Wall", "-Wextra", "-Werror", "-fsyntax-only",
                                        f"-I{self.dir}", f"-I{RUNTIME}", *includes, *units])
                        self.assertEqual(result.returncode, 0, result.stderr)

    def test_wrong_calls_do_not_compile(self):
        self.generate("java.util.ArrayList\n  remove(int)")
        unit = self.dir / "unit.c"
        for call, compiles in (("jc_ArrayList_remove(env, o, 1)", True), ("jc_ArrayList_remove(env, o)", False),
                               ("jc_ArrayList_remov(env, o, 1)", False)):
            unit.write_text(f'#include "jni_calls.h"\nvoid f(JNIEnv *env, jobject o);\n'
                            f"void f(JNIEnv *env, jobject o) {{ {call}; }}\n")
            result = build(["gcc", "-fsyntax-only", f"-I{self.dir}", f"-I{RUNTIME}", *JDK_INCLUDES, unit])
            self.assertEqual(result.returncode == 0, compiles, call)


FAKE_ENV = r"""
#include "jni_calls.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define CHECK(x) do { if (!(x)) { printf("line %d: %s\n", __LINE__, #x); exit(1); } } while (0)

static int lookups, local_refs, target;

static jclass find_class(JNIEnv *env, const char *name)
{
    (void)env;
    CHECK(!strcmp(name, "p/Types"));
    lookups++;
    local_refs++;
    return (jclass)&lookups;
}
static jobject new_global_ref(JNIEnv *env, jobject object)
{
    (void)env;
    CHECK(object == (jobject)&lookups);
    return (jobject)&target;
}
static void delete_local_ref(JNIEnv *env, jobject object)
{
    (void)env;
    CHECK(object == (jobject)&lookups);
    local_refs--;
}
static jfieldID get_static_field_id(JNIEnv *env, jclass cls, const char *name, const char *descriptor)
{
    (void)env;
    CHECK(cls == (jclass)&target && !strcmp(name, "s_int") && !strcmp(descriptor, "I"));
    lookups++;
    return (jfieldID)&local_refs;
}
static jint get_static_int_field(JNIEnv *env, jclass cls, jfieldID field)
{
    (void)env;
    CHECK(cls == (jclass)&target && field == (jfieldID)&local_refs);
    return 42;
}
static jobject no_memory(JNIEnv *env, jobject object) { (void)env; (void)object; return NULL; }
static void describe(JNIEnv *env) { (void)env; puts("described"); }
static void fatal(JNIEnv *env, const char *message) { (void)env; puts(message); exit(3); }

int main(int argc, char **argv)
{
    struct TABLE table = {
        .FindClass = find_class, .NewGlobalRef = new_global_ref, .DeleteLocalRef = delete_local_ref,
        .GetStaticFieldID = get_static_field_id, .GetStaticIntField = get_static_int_field,
    };
    JNIEnv env = &table;
    (void)argv;
    if (argc > 1) {
        table.NewGlobalRef = no_memory;
        table.ExceptionDescribe = describe;
        table.FatalError = fatal;
    }
    CHECK(jc_get_Types_s_int(&env) == 42);
    CHECK(lookups == 2 && local_refs == 0);
    CHECK(jc_get_Types_s_int(&env) == 42);
    CHECK(lookups == 2);
    return 0;
}
"""

DRIVER = r"""
#define _GNU_SOURCE
#include "jni_calls.h"
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/prctl.h>

#define CHECK(x) do { if (!(x)) { printf("line %d: %s\n", __LINE__, #x); exit(1); } } while (0)
#define THREADS 16

static JavaVM *vm;
static struct JNINativeInterface_ real, hooked;
static int local_refs, made, deleted;
static bool racing;
static pthread_barrier_t barrier;

static jclass JNICALL hook_FindClass(JNIEnv *env, const char *name)
{
    __atomic_add_fetch(&local_refs, 1, __ATOMIC_SEQ_CST);
    *env = &real; /* the JDK's class loader makes JNI calls of its own */
    jclass found = real.FindClass(env, name);
    *env = &hooked;
    return found;
}
static jclass JNICALL hook_GetObjectClass(JNIEnv *env, jobject object)
{
    __atomic_add_fetch(&local_refs, 1, __ATOMIC_SEQ_CST);
    return real.GetObjectClass(env, object);
}
static void JNICALL hook_DeleteLocalRef(JNIEnv *env, jobject object)
{
    __atomic_sub_fetch(&local_refs, 1, __ATOMIC_SEQ_CST);
    real.DeleteLocalRef(env, object);
}
static jobject JNICALL hook_NewGlobalRef(JNIEnv *env, jobject object)
{
    __atomic_add_fetch(&made, 1, __ATOMIC_SEQ_CST);
    if (racing)
        pthread_barrier_wait(&barrier); /* every thread is past its look at the cache */
    return real.NewGlobalRef(env, object);
}
static void JNICALL hook_DeleteGlobalRef(JNIEnv *env, jobject object)
{
    __atomic_add_fetch(&deleted, 1, __ATOMIC_SEQ_CST);
    real.DeleteGlobalRef(env, object);
}

static bool is_text(JNIEnv *env, jstring string, const char *expected)
{
    const char *text = (*env)->GetStringUTFChars(env, string, NULL);
    bool same = !strcmp(text, expected);
    (*env)->ReleaseStringUTFChars(env, string, text);
    return same;
}

static void check_thrown(JNIEnv *env)
{
    jthrowable thrown = (*env)->ExceptionOccurred(env);
    CHECK(thrown);
    (*env)->ExceptionClear(env);
    CHECK((*env)->IsInstanceOf(env, thrown, jc_class(env, JC_CLASS_IllegalStateException)));
    CHECK(is_text(env, jc_IllegalStateException_getMessage(env, thrown), "failed"));
}

static void calls(JNIEnv *env)
{
    jstring name = (*env)->NewStringUTF(env, "rex");
    jobject animal = jc_Animal_new(env, 3, name);
    jobject dog = jc_Dog_new(env);
    jobject cat = jc_Cat_new(env);
    jobject types = jc_Types_new(env);
    jobject list = jc_ArrayList_new(env);

    CHECK(jc_Animal_walk(env, animal) == 3);
    CHECK(jc_get_Animal_legs(env, dog) == 4);
    CHECK(is_text(env, jc_get_Animal_name(env, animal), "rex"));
    jc_set_Animal_name(env, dog, name);
    CHECK(is_text(env, jc_get_Animal_name(env, dog), "rex"));
    CHECK(jc_get_Animal_secret(env, animal) == 99);
    jc_set_Animal_count(env, 8);
    CHECK(jc_get_Animal_count(env) == 8);
    CHECK(jc_get_Animal_LIMIT(env) == 10);
    CHECK(jc_get_Cat_TAG(env) == 42);
    CHECK(jc_Animal_twice(env, 21) == 42);
    CHECK(jc_Animal_dollar_method(env, animal) == 12);
    CHECK(jc_get_accent_summer(env) == 4 && jc_get_accent_𠀀(env) == 5);

    CHECK(jc_Animal_speak(env, animal) == 1 && jc_Animal_speak(env, dog) == 2);
    CHECK(jc_Animal_hide(env, dog) == 5); /* private, so Dog.hide does not override it */
    CHECK(jc_Pet_speak(env, dog) == 2 && jc_Pet_cuddle(env, dog) == 7 && jc_Pet_cuddle(env, cat) == 8);
    CHECK(jc_Cat_walk(env, cat) == 4);
    CHECK(jc_Pet_hashCode(env, dog) == jc_Pet_hashCode(env, dog));

    CHECK(jc_ArrayList_add(env, list, dog) && jc_ArrayList_size(env, list) == 1);
    CHECK(!jc_ArrayList_remove(env, list, cat));
    CHECK((*env)->IsSameObject(env, jc_ArrayList_removeAt(env, list, 0), dog));
    CHECK(jc_ArrayList_size(env, list) == 0);

PRIMITIVE_CHECKS
    CHECK(jc_Types_mix(env, JNI_TRUE, -2, 300, -4, 5, 6000000000LL, 0.5f, 0.25, types)
          == 1 - 2 + 300 - 4 + 5 + 6000000000LL + 0.5 + 0.25 + jc_Types_hashCode(env, types));

    hooked.GetObjectClass = hook_GetObjectClass; /* only here: Java's Object.getClass calls it too */
    CHECK(!jc_overrides(env, animal, JC_Animal_speak));
    CHECK(jc_overrides(env, dog, JC_Animal_speak));
    CHECK(jc_overrides(env, cat, JC_Animal_speak));
    CHECK(!jc_overrides(env, cat, JC_Animal_walk));
    CHECK(!jc_overrides(env, dog, JC_Animal_hide));
    CHECK(jc_overrides(env, dog, JC_Pet_speak));
    CHECK(!jc_overrides(env, dog, JC_Pet_cuddle));
    CHECK(jc_overrides(env, cat, JC_Pet_cuddle));
    CHECK(!jc_overrides(env, cat, JC_Animal_twice) && !jc_overrides(env, cat, JC_Cat_new));
    hooked.GetObjectClass = real.GetObjectClass;

    jc_Animal_fail(env, dog);
    check_thrown(env);
    jc_Animal_failStatic(env);
    check_thrown(env);

    CHECK((*env)->GetObjectRefType(env, jc_class(env, JC_CLASS_String)) == JNIGlobalRefType);
    CHECK((*env)->IsInstanceOf(env, name, jc_class(env, JC_CLASS_String)));
    CHECK(jc_class(env, JC_CLASS_String) == jc_class(env, JC_CLASS_String));
    CHECK(local_refs == 0);
}

static void *race(void *unused)
{
    JNIEnv *env;
    CHECK((*vm)->AttachCurrentThread(vm, (void **)&env, NULL) == JNI_OK);
    *env = &hooked;
    CHECK(jc_Racy_bump(env) == 21);
    CHECK(jc_class(env, JC_CLASS_Racy) == jcrt_classes[JC_CLASS_Racy].ref);
    (*vm)->DetachCurrentThread(vm);
    return unused;
}

static void threads(void)
{
    pthread_t all[THREADS];
    made = deleted = 0;
    racing = true;
    pthread_barrier_init(&barrier, NULL, THREADS);
    for (int i = 0; i < THREADS; i++)
        CHECK(!pthread_create(&all[i], NULL, race, NULL));
    for (int i = 0; i < THREADS; i++)
        pthread_join(all[i], NULL);
    CHECK(made == THREADS && deleted == THREADS - 1 && local_refs == 0);
}

int main(int argc, char **argv)
{
    JNIEnv *env;
    JavaVMOption option = { argv[argc - 1], NULL };
    JavaVMInitArgs args = { JNI_VERSION_1_8, 1, &option, JNI_FALSE };

    prctl(PR_SET_DUMPABLE, 0); /* no core dumps of the aborts */
    CHECK(JNI_CreateJavaVM(&vm, (void **)&env, &args) == JNI_OK);
    hooked = real = **env;
    hooked.FindClass = hook_FindClass;
    hooked.DeleteLocalRef = hook_DeleteLocalRef;
    hooked.NewGlobalRef = hook_NewGlobalRef;
    hooked.DeleteGlobalRef = hook_DeleteGlobalRef;
    *env = &hooked;

    if (!strcmp(argv[1], "calls")) {
        calls(env);
        threads();
    } else if (!strcmp(argv[1], "method")) {
        jc_Changed_gone(env, 1);
    } else if (!strcmp(argv[1], "field")) {
        jc_get_Changed_lost(env, NULL);
    } else if (!strcmp(argv[1], "constructor")) {
        jc_Changed_new(env, 1);
    } else if (!strcmp(argv[1], "class")) {
        jc_class(env, JC_CLASS_Gone);
    } else if (!strcmp(argv[1], "class of a member")) {
        jc_Gone_run(env, 1);
    } else if (!strcmp(argv[1], "initialiser")) {
        jc_Broken_run(env, 1);
    }
    puts("done");
    return 0;
}
"""

STOP_LIST = """\
java.lang.IllegalStateException
  getMessage
p.Animal
  new(int, String)
  speak
  twice
  fail
  failStatic
  field legs
  field name
  field count
p.Dog
  new
p.Racy
  bump
"""

# An app's end as ART gives it: the flag, and an exception out of the call the end came in.
STOP_DRIVER = r"""
#include "jni_calls.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define CHECK(x) do { if (!(x)) { printf("line %d: %s\n", __LINE__, #x); exit(1); } } while (0)

static bool stopping, stops_in_calls;
static int entered, hooked;
static struct JNINativeInterface_ real, table;

bool art_thread_is_stopping(void) { return stopping; }

static jint JNICALL call_int(JNIEnv *env, jobject object, jmethodID method, ...)
{
    entered++;
    if (stops_in_calls) {
        stopping = true;
        real.ThrowNew(env, jc_class(env, JC_CLASS_IllegalStateException), "the end");
        return 77; /* undefined with an exception pending */
    }
    return real.CallIntMethod(env, object, method);
}
static jmethodID JNICALL get_static_method(JNIEnv *env, jclass cls, const char *name, const char *descriptor)
{
    if (!stops_in_calls)
        return real.GetStaticMethodID(env, cls, name, descriptor);
    stopping = true; /* in the class' initializer, say */
    real.ThrowNew(env, jc_class(env, JC_CLASS_IllegalStateException), "the end");
    return NULL;
}

static bool refuse(JNIEnv *env, const char *class_name, const char *name)
{
    hooked++;
    CHECK(!strcmp(class_name, "p/Animal") && !strcmp(name, "speak"));
    real.ThrowNew(env, jc_class(env, JC_CLASS_IllegalStateException), "hooked");
    return false;
}

int main(int argc, char **argv)
{
    JavaVM *vm;
    JNIEnv *env;
    JavaVMOption option = { argv[argc - 1], NULL };
    JavaVMInitArgs args = { JNI_VERSION_1_8, 1, &option, JNI_FALSE };
    CHECK(JNI_CreateJavaVM(&vm, (void **)&env, &args) == JNI_OK);
    table = real = **env;
    table.CallIntMethod = call_int;
    table.GetStaticMethodID = get_static_method;
    *env = &table;

    jcrt_find_classes(env);
    for (int i = 0; i < jcrt_class_count; i++)
        CHECK(jcrt_classes[i].ref);

    jobject animal = jc_Animal_new(env, 3, NULL);
    jobject dog = jc_Dog_new(env);
    CHECK(jc_Animal_speak(env, animal) == 1 && entered == 1);
    CHECK(jc_overrides(env, dog, JC_Animal_speak));

    jcrt_call_hook = refuse;
    CHECK(jc_Animal_speak(env, animal) == 0 && entered == 1 && hooked == 1);
    CHECK((*env)->ExceptionCheck(env)); /* not stopping: the call's exception stays */
    (*env)->ExceptionClear(env);
    jcrt_call_hook = NULL;

    stops_in_calls = true;
    CHECK(jc_Animal_speak(env, animal) == 0 && entered == 2);
    CHECK(!(*env)->ExceptionCheck(env));

    stopping = stops_in_calls = false;
    jc_Animal_fail(env, animal); /* an ordinary exception stays */
    CHECK((*env)->ExceptionCheck(env));
    stopping = true; /* the end comes before the next call */
    CHECK(jc_Animal_speak(env, animal) == 0 && entered == 2);
    CHECK(!(*env)->ExceptionCheck(env));

    CHECK(!jc_Animal_new(env, 3, NULL) && !jc_Animal_twice(env, 4));
    jc_Animal_fail(env, animal);
    jc_Animal_failStatic(env);
    CHECK(!(*env)->ExceptionCheck(env));

    CHECK(jc_get_Animal_legs(env, animal) == 3); /* fields work on */
    jc_set_Animal_count(env, 8);
    CHECK(jc_get_Animal_count(env) == 8);
    CHECK(jc_get_Animal_legs(env, NULL) == 0 && !jc_get_Animal_name(env, NULL));
    jc_set_Animal_name(env, NULL, NULL);
    CHECK(!jc_overrides(env, dog, JC_Animal_speak) && !jc_overrides(env, NULL, JC_Animal_speak));

    stopping = false;
    stops_in_calls = true; /* the end comes in a lookup */
    CHECK(jc_Racy_bump(env) == 0 && stopping && !(*env)->ExceptionCheck(env));
    puts("done");
    return 0;
}
"""

DRIVER_LIST = """\
java.util.ArrayList
  new()
  add(Object)
  size
  remove(int) as removeAt
  remove(Object)
java.lang.String
java.lang.IllegalStateException
  getMessage
p.Animal
  new(int, String)
  speak
  walk
  hide
  twice
  fail
  failStatic
  dollar$method
  field legs
  field name
  field secret
  field count
  field LIMIT
p.Pet
  speak
  cuddle
  hashCode
p.Dog
  new
p.Cat
  new
  walk
  field TAG
p.Racy
  bump
p.Broken
  run
p.Changed
  gone
  new
  field lost
p.Gone
  run
p.Unicod\u00e9 as accent
  field \u00e9t\u00e9 as summer
  field \U00020000
p.Types
  new
  mix
  hashCode
""" + "".join(f"  field f_{t}\n  field s_{t}\n  m_{t}\n  sm_{t}\n" for t in PRIMITIVES)

PRIMITIVE_CHECKS = "".join(f"""\
    jc_set_Types_f_{t}(env, types, {value});
    CHECK(jc_get_Types_f_{t}(env, types) == {value});
    jc_set_Types_s_{t}(env, {value});
    CHECK(jc_get_Types_s_{t}(env) == {value});
    CHECK(jc_Types_m_{t}(env, types, {value}) == {value});
    CHECK(jc_Types_sm_{t}(env, {value}) == {value});
""" for t, value in PRIMITIVES.items())


class RunTest(Case):
    def build_program(self, text, *flags):
        program = self.dir / "program"
        program.with_suffix(".c").write_text(text)
        result = build(["gcc", "-O2", "-Wall", "-Wextra", "-Werror", f"-I{self.dir}", f"-I{RUNTIME}",
                        program.with_suffix(".c"), self.source, RUNTIME / "jni_calls_rt.c",
                        "-o", program, *flags])
        self.assertEqual(result.returncode, 0, result.stderr)
        return program

    def test_first_static_field_use_on_fake_env(self):
        self.generate("p.Types\n  field s_int")
        for table, includes in ("JNINativeInterface_", JDK_INCLUDES), ("JNINativeInterface", [f"-I{work}/aosp"]):
            with self.subTest(table=table):
                program = self.build_program(FAKE_ENV, f"-DTABLE={table}", *includes)
                result = build([program])
                self.assertEqual((result.returncode, result.stdout), (0, ""))
                result = build([program, "no memory"])
                self.assertEqual(result.returncode, 3)
                self.assertRegex(result.stdout, r"^described\n.*p/Types.*s_int.*I\n$")

    def test_calls_of_a_thread_whose_app_has_ended(self):
        self.generate(STOP_LIST)
        program = self.build_program(STOP_DRIVER, "-DATL_ONE_PROCESS=1", "-DATL_TEST_HOOKS", f"-I{EMBEDDER}",
                                     *JDK_INCLUDES, f"-L{JVM_DIR}", f"-Wl,-rpath,{JVM_DIR}", "-ljvm")
        result = build([program, f"-Djava.class.path={work}/main"])
        self.assertEqual((result.returncode, result.stdout), (0, "done\n"), result.stderr)

    def test_one_app_per_process_has_no_check_for_an_ended_app(self):
        self.generate(STOP_LIST)
        unit = self.dir / "runtime.o"
        for flags, stops in ([], False), (["-DATL_ONE_PROCESS=0"], False), (["-DATL_ONE_PROCESS=1"], True):
            result = build(["gcc", "-O2", "-c", *flags, f"-I{EMBEDDER}", *JDK_INCLUDES,
                            RUNTIME / "jni_calls_rt.c", "-o", unit])
            self.assertEqual(result.returncode, 0, result.stderr)
            symbols = build(["nm", unit]).stdout
            for name in "art_thread_is_stopping", "jcrt_enter", "jcrt_leave", "jcrt_find_classes":
                self.assertEqual(f" {name}\n" in symbols, stops, name)

    def test_end_to_end(self):
        self.generate(DRIVER_LIST, [main_jar, first_jar, RT_JAR])
        program = self.build_program(DRIVER.replace("PRIMITIVE_CHECKS", PRIMITIVE_CHECKS), *JDK_INCLUDES,
                                     f"-L{JVM_DIR}", f"-Wl,-rpath,{JVM_DIR}", "-ljvm", "-lpthread")
        modes = {
            "calls": None,
            "method": r"NoSuchMethodError.*FATAL.*p/Changed.*gone.*\(I\)I",
            "field": r"NoSuchFieldError.*FATAL.*p/Changed.*lost.*I",
            "constructor": r"NoSuchMethodError.*FATAL.*p/Changed.*<init>.*\(J\)V",
            "class": r"NoClassDefFoundError.*FATAL.*p/Gone",
            "class of a member": r"NoClassDefFoundError.*FATAL.*p/Gone.*run.*\(I\)V",
            "initialiser": r"ExceptionInInitializerError.*broken initialiser.*FATAL.*p/Broken.*run.*\(I\)V",
        }
        runs = {mode: subprocess.Popen([program, mode, f"-Djava.class.path={work}/main:{work}/second"],
                                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, cwd=self.dir)
                for mode in modes}
        outputs = {mode: run.communicate()[0] for mode, run in runs.items()}
        for mode, pattern in modes.items():
            with self.subTest(mode=mode):
                if pattern:
                    self.assertEqual(runs[mode].returncode, -signal.SIGABRT, outputs[mode])
                    self.assertRegex(outputs[mode], f"(?s){pattern}")
                else:
                    self.assertEqual((runs[mode].returncode, outputs[mode]), (0, "done\n"))


if __name__ == "__main__":
    unittest.main()
