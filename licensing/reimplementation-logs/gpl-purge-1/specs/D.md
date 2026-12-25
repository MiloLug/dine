<!-- SPDX-License-Identifier: MIT -->
# D: the docs of dine-atl and dine-art

Seven texts and `dine-atl/.gitignore`, written new from the code, the builds and the notes of this repo. Plain
English, short sentences, wrapped near 110 columns, no pictures. State only what you saw in the code or ran.

Readers: a developer who has cloned the dine superproject and works in a fork, and one who found a fork alone on
GitHub. Tell the second one in the first lines that the fork is built and tested from the superproject (`tools/dine`),
what it is for, and where the superproject's docs are.

| File | Has |
|---|---|
| `dine-atl/README.md` | what it is, how it relates to the superproject and to the upstream it was forked from, the three builds (gtk, headless, iOS), how to build, run and test, the map of `doc/`, license |
| `dine-atl/doc/Architecture.md` | how an APK's code runs: hosts, the Java framework, natives, slots and backends, shared code, the threads and the loop, the resources, the libraries that apps link (`src/libandroid`) |
| `dine-atl/doc/Build.md` | the superproject's build, and meson by itself: dependencies, options (`meson_options.txt`), outputs, a run from the build folder, the traps |
| `dine-atl/doc/QuickHelp.md` | how to change the fork: a new framework class or native, calling Java from C, a slot call, where a test goes, code style, running an app and reading its log |
| `dine-atl/doc/Envs.md` | every environment variable the code reads: name, values, effect, which builds. `grep -rn getenv src` finds most; some reads take the name from a caller: `ATLToggles.java`, `Environment.java`, the list in `main-executable/main.c`. Leave out those of the tests, or mark them |
| `dine-atl/doc/DBusIntentApi.md` | the D-Bus interface that carries intents between apps on a Linux desktop: name, path, methods, argument types, how an intent becomes one, how an app is addressed |
| `dine-art/README.md` | what it is (ART, libcore and what they need, for Linux and iOS), layout, build, test, license |

- **Fixed.** `CLAUDE.md` and `tools/py/dine/test_atl_sources.py` name the section "calling Java from C" of
  `doc/QuickHelp.md`: the section is ours and is in the room as `doc/QuickHelp.jni_calls`: put it in and delete that
  file. `PackageParser.java` names `doc/Envs.md`; `actions.h`, `intents.h` name `doc/DBusIntentApi.md`.
- **Code style**, a section of `QuickHelp.md`: what the C files and our own Java files do (indentation, braces, names,
  pointers), read from the code. AOSP's files keep AOSP's formatting. No tool checks it.
- **AOSP first** is the rule of the fork: a class or a native comes from AOSP where that works, and is written by hand
  only where Android's code would need its services; `doc/AOSP.md` lists what came from where.
- The license section of both READMEs is ours and legal text, and stays word for word: the two are in the room as
  `dine-atl/README.license` and `dine-art/README.license`. Put each into its new file and delete the two. The
  integrator updates them afterwards.
- Another lane changes how `res/framework-res` is built: the build makes `framework-res.apk` and the `R` and
  `Manifest` classes from it with `aapt2`, which is a build dependency. The option `regenerate_framework_res` and the
  tracked package go: don't name them. That lane adds its rows to `doc/AOSP.md`.
- `doc/AOSP.md`, `HtcClasses.md`, `KeyboardViewer.md` and `GooglePlayLibraries.md` stay. The map of `doc/` names them.
- Don't promise: no list of apps that work, unless a suite here runs them; no plans. Tell what is missing by pointing
  to `notes/` in the superproject.
- Repeat nothing that `docs/first-run.md`, `notes/dev-reference.md` or the suites' READMEs say: link to it with one
  sentence.
- `dine-atl/.gitignore`: what a build or an editor in this fork writes into the source tree, nothing else. Build once
  and look at `git status`.

- These files are in the room as empty ones and are deleted: `doc/CodeStyle.md`, `doc/Semantics.md`, `doc/logo.svg`,
  `doc/android_translation_architecture.svg`, `screenshot.png`, `screenshot_2.png`, `src/.clang-format`. Nothing names
  them afterwards, except notes on finished work.

Done when every command in the texts ran in the room (or is marked as needing the phone or the network), every link
and every path resolves, and every option and variable named exists in the code.
