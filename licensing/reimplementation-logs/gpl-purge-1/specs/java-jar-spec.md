<!-- SPDX-License-Identifier: MIT -->
# Java jar builder: spec

What the author of the Java build steps writes, and all they are given besides the JDK's, meson's and ninja's documentation.

**Files, all MIT** (`SPDX-License-Identifier: MIT` in the code files): `java_jar.py` (executable, Python 3.12, standard library only), `test_java_jar.py`, and `api-impl/meson.build`, `ghax/meson.build`, `gstub/meson.build`, `test-runner/meson.build`, `protocol/meson.build`.

**Command:** `java_jar.py --javac JAVAC --boot-class-path PATH --source DIR [--class-path PATH] [--headers DIR] --output OUT.jar --depfile OUT.d`

- Compiles every `.java` file under the source folder in one run of JDK 8's `javac`, from nothing: no state of an earlier run is used. Java 8 source and target, UTF-8, full debug information, no deprecation warnings. There may be a thousand files.
- The jar holds the class files and a `META-INF/MANIFEST.MF` with `Manifest-Version: 1.0`. Same classes, same bytes. It appears at its path complete or not at all.
- `--headers`: javac's JNI headers go to that folder. A header is written only when its text changes. A `.h` file there that this run did not produce is deleted; other files stay. The folder is in a source tree, and C files depend on those headers.
- The depfile, in the make syntax ninja reads with `deps = gcc`, names as inputs each source, the source folder and each folder under it (so that an added or removed file rebuilds the jar), and each jar on both paths. Spaces in paths work.
- When javac fails: its output on stderr, exit status 1, and the jar, the headers and the depfile untouched. A good run prints javac's own notes at most.

**Meson files** (meson 1.12, ninja 1.13). Each jar file defines one variable holding one `custom_target` that runs the command on its own folder (`meson.current_source_dir()`), with meson's `depfile`. The parent file provides `java_jar` (a list: the program, `--javac` and its value, `--boot-class-path` and its value) and `jni_headers` (the headers folder).

| File | Variable and target | Output | Class path | Headers |
|---|---|---|---|---|
| `api-impl/meson.build` | `hax_jar`, `hax` | `hax.jar` | none | yes |
| `ghax/meson.build` | `ghax_jar`, `ghax` | `ghax.jar` | `hax.jar` | no |
| `gstub/meson.build` | `gstub_jar`, `gstub` | `gstub.jar` | `hax.jar` | no |
| `test-runner/meson.build` | `test_runner_jar`, `test_runner` | `test_runner.jar` | `hax.jar` | no |

Those with a class path are built after `hax_jar`, which the parent file has defined by then. None is built by default on its own: other targets take them as inputs.

`protocol/meson.build` defines `wl_proto_sources`: the client header and the private code of the two Wayland protocols beside it, `input-method-unstable-v2.xml` and `virtual-keyboard-unstable-v1.xml`, through meson's `wayland` module. C files include `input-method-unstable-v2-client-protocol.h` and `virtual-keyboard-unstable-v1-client-protocol.h`.

**Tests** (`unittest`; the builder's path is a constant at the top; fixture Java as strings, compiled at test time with `/usr/lib/jvm/java-8-openjdk/bin/javac`): classes and manifest in the jar; same input, same bytes; a class path; headers written, left alone when unchanged (modification time), deleted with their native, other files kept; a class that only reads another's constant gets its new value; a compile error leaves every output as it was; the depfile's inputs. One end-to-end test sets up a meson project in a temporary folder with two jars, the second on the first's class path, and checks that ninja rebuilds after a changed, an added and a removed source, and has no work otherwise.
