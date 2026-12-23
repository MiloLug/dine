# Brief: interface specs for the clean-room rewrite (dirty side)

You write `notes/GPL-purge/rewrite/<AREA>.md` in the superproject `/static/projects/mine/dine`, one
section per target file of your area. A clean-room author will rewrite each target file whole
without ever seeing any part of the old file: your spec is everything they learn about it besides
AOSP's sources, the behaviour spec `notes/GPL-purge/future-dirty-ATL-upstream-spec.md` and the rest
of our tree (which they can read). Paths of targets are under `dine-atl/`.

You may read the old files and anything else. You edit nothing but your one spec file. No git
writes, no builds.

## Per target, in this order

1. **Path, kind.** Java: the class and its inner classes. C: what the file is for (one line).
2. **AOSP counterpart.** The AOSP path of the same class or native, and which of the trees under
   `/static/projects/mine/dine/out/aosp/` hold it (`android-4.4.4_r2` ... `android-15.0.0_r36`,
   `android-security-10.0.0_r75`; Java under `core/java/`, `graphics/java/`, `media/java/`,
   `location/java/`; natives under `core/jni/`, `native/android/`). "none" if no tree has it.
3. **API other files use.**
   - Java: run `javap -protected -constants -cp out/linux/build/dine-atl/src/api-impl/hax.jar <class>`
     (and each inner class, `'<class>$<Inner>'`) from `/static/projects/mine/dine`. Do not paste the
     whole output. Split the members into: (a) members AOSP's public or protected API of the class
     also has, given as a compact list of names (signatures only where ours differs from AOSP's);
     (b) every other member (ATL additions, hidden or package-private members used elsewhere): full
     signature, and the files that use it with counts (grep of `dine-atl/src`, `dine-atl/tests`, the
     superproject's `native/`, `apps/`, `tests/`, `tools/`). Package-private and private members
     count only when a grep finds them used outside the file (reflection, JNI field or method
     access, same-package callers).
   - C: every function and global with external linkage, with its prototype; the JNI symbols the
     file defines (match against `dine-atl/src/api-impl-jni/generated_headers/`); the header that
     declares each, its callers (files and counts); macros or types other files use.
   - Build file (`meson.build`): see "C2" below.
4. **Calls into it from C.** Entries of `dine-atl/src/jni_calls/jni_calls.list` that name the class
   (methods, fields, constructors), each with the C files that call its `jc_*` wrapper.
5. **Natives.** Java `native` methods of the class: name, signature, the C file and JNI symbol that
   implement each, and which builds (gtk, headless, iOS) compile that C file
   (`out/{linux/build/dine-atl,linux/build/dine-atl-headless,ios/build/dine-atl}/compile_commands.json`).
6. **Tests that exercise it.** Test files and suite rows (grep `dine-atl/tests`, `tests/`), with the
   expectation files that name them.
7. **Behaviour callers rely on that AOSP lacks**, as observable behaviour: what a call returns or
   does, from the caller's side. Examples of the right level: "`getSystemService("vibrator")`
   returns the app's own vibrator object, one per app", "`native_constructor` is called once per
   view, before the first measure, and its result is stored where `jni_calls.list` names the field".

## What must never be in the spec

- Code of the old file: no statements, expressions, bodies, comments, string literals other than
  public constant values, or line numbers.
- Private names of the old file (fields, helper methods, locals, static C functions), except those
  section 3 must list because another file uses them.
- The old file's structure or algorithm: order of members, how a method is built, which helpers it
  calls, data structures it keeps (say "keeps one per app", not the map type and its key).
- Anything an upstream ATL commit added after our last merge, or upstream's history. You do not
  need upstream; do not run `git log`, `git show` or `git blame` on dine-atl.

When behaviour can't be stated without naming internals, state less: the author follows AOSP and
the behaviour spec, and the tests decide.

## Shape

```
# <AREA>: <title>

Targets: <n>. Shared notes for the area (2-5 lines, optional).

## `<path>`

**Kind.** ...
**AOSP.** ...
**API used by other files.** ...
**Called from C.** ...
**Natives.** ...
**Tests.** ...
**Behaviour beyond AOSP.** ...
```

Keep each target's section as short as its facts allow. End your answer with the file path and one
line per target: its section's size and anything you could not determine.

## C2 (meson.build only)

The interface is what the build produces and consumes, as facts of our tree, not the file's text:
- options read (`meson_options.txt`) and what each switches;
- every build product: name, kind (library, executable, jar, custom target, test), the build
  variants (`ui` gtk, cli/headless, uikit/iOS; `test_hooks`) that produce it, its install location,
  its source files (as lists of paths), its dependencies (pkg-config names, subprojects, other
  products), compile flags and defines our code depends on;
- `subdir()` calls, generated files and their consumers, configuration data, install data;
- every `test()` name with its sources and environment (the native suite's expectations name them:
  `dine-atl/tests/native/`);
- which tools read the build (`tools/libexec/*.sh`, `tools/py/dine/*.py`, `tests/harness/`) and what
  they expect from it (paths, target names, options).
Do not reproduce the file's order, comments or way of writing it.
