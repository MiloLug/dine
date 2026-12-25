<!-- SPDX-License-Identifier: MIT -->
# Generated C-to-Java call wrappers: spec

What the wrapper generator's author builds, and all they are given besides the JDK, the JVM and JNI
specifications and AOSP's `jni.h`.

**Purpose:** typed plain-C wrappers for calling Java from C and Objective-C through JNI, so that a
wrong name, signature or argument count fails at build time.

**Files, all MIT** (`SPDX-License-Identifier: MIT`): `jni_calls.py` (generator, executable,
`#!/usr/bin/env python3`), `jni_calls_rt.h` and `jni_calls_rt.c` (runtime), `test_jni_calls.py`.
Generated: `jni_calls.h`, which includes `"jni_calls_rt.h"`, and `jni_calls.c`.

**Command:** `jni_calls.py --list LIST --header OUT.h --source OUT.c JAR...`. A class in several
jars comes from the first. Output depends only on the input. A file is written only when its text
changes. Python 3.12, standard library only; class files are parsed per the JVM specification.

**List file:** UTF-8, `#` starts a comment. An unindented line names a class by binary name;
indented lines name its members. A class may have no members.

```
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
```

- `new` is a constructor. A bare name means a method. `name()` means no parameters.
- Constructors are never inherited. A bare `new` is the class's only declared constructor; with
  several, it is the ambiguity error.
- Parameter types are needed only when the class, with what it inherits, has several methods of that
  name with different parameters (an override counts once). They are primitives, arrays, simple
  class names, or full names where simple ones are ambiguous.
- C name of a class: the simple name, nested classes joined by `_` (`Map_Entry`). `$` in a member
  name becomes `_`. `as` overrides either name.

**Finding members:** any visibility; static or instance is taken from the class file. Inherited
members count, in JNI's search order, including interfaces and, for an interface,
`java.lang.Object`'s methods. A private member of a superclass is an error that names the declaring
class. A compiler-made bridge method never wins over the real one.

**Errors:** exit status 1, every error of the run as `LIST:line: message`, no output file touched.
Unknown class; unknown member; ambiguous overload, with the candidates printed in list syntax; two
entries with one C name; duplicate entry; syntax.

**Wrappers** (`static inline`, plain C99 plus the compiler's `__atomic` builtins, also valid in
Objective-C, gcc and clang, no warning under `-Wall -Wextra` when unused):

| Java | C |
|---|---|
| instance method | `jobject jc_ArrayList_removeAt(JNIEnv *env, jobject self, jint p0)` |
| static method | `jlong jc_System_nanoTime(JNIEnv *env)` |
| constructor | `jobject jc_Point_new(JNIEnv *env, jint p0, jint p1)` |
| field | `jc_get_Point_x(env, self)`, `jc_set_Point_x(env, self, value)`; no `self` for a static field; no setter for a `final` one |

Each wrapper has the Java signature in a comment above it. JNI's own types: `jstring` for `String`,
`jclass` for `Class`, `jthrowable` for `Throwable`, the array types, else `jobject`.

**Runtime:**
- `jclass jc_class(JNIEnv *env, enum jc_class_id)`, with `JC_CLASS_String`: a global reference the
  table owns; the caller never deletes it. It need not initialise the class; the first member lookup
  does.
- `bool jc_overrides(JNIEnv *env, jobject object, enum jc_member_id)`, with `JC_ArrayList_size`:
  whether the object's class has another implementation of that instance method than the listed
  class. Leaves no local reference.
- A member or class resolves on first use from any attached thread and stays cached. Two threads
  resolving at once leave one global reference and never show a half-written entry.
- Lookups use the listed class, never the object's class.
- A successful first use of a static field calls only `FindClass`, `NewGlobalRef`, `DeleteLocalRef`
  and `GetStaticFieldID` before the read (a test links it with a fake `JNIEnv` that has no other
  function). Nothing leaves a local reference except a returned object.
- Any failed lookup (missing class or member, a class initialiser that threw, no memory) first
  prints the pending exception with `ExceptionDescribe`, then ends the process through `FatalError`
  with class, name and descriptor.
- Precondition of every call, stated in the header: no exception is pending. A Java exception of the
  called method stays pending; wrappers never check, print or clear it.
- Compiles against both the JDK's and AOSP's `jni.h`.

**Tests** (`unittest`; the paths of the generator and the runtime folder are constants at the top of
the file; fixture Java as strings, compiled at test time with JDK 8's `javac` from
`/usr/lib/jvm/java-8-openjdk`): every row of the table and every error; inheritance, interfaces,
private members, bridges, nested classes, `$` names, static and instance fields of each primitive
type; unchanged output keeps its modification time. One end-to-end test compiles the generated C
with `gcc -Wall -Wextra -Werror`, starts that JDK's VM (`jre/lib/amd64/server/libjvm.so`) and checks
calls, fields, constructors, `jc_overrides`, an exception that stays pending, a first use from many
threads, and the abort on a missing member.
