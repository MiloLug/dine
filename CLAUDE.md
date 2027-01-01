<!-- SPDX-License-Identifier: MIT -->
# CLAUDE.md

## Project

A generic Android app runner for iOS, built as a translation layer ("Wine for Android") on top of
ATL + ART, distributed by sideloading. Read `notes/meta.md` for the why, the iOS constraints (no
JIT, code signing, one process, App Store rules) and the agreed layer architecture. Which stage is
done and which is next: the Stages table at the top of `notes/atl-port.md`, the multi-app stages in
`notes/multi-app-support/todo.md`, and `notes/steps.md` for their order. Done stages, tickets and
plans are in `notes/done/`. Open defects:
`notes/bug-tracker.md`; other open work no stage owns: `notes/general-todo.md`. A defect found
outside a stage's own work, or work no stage owns, gets a code there (`ART-n`, `ATL-n`, `DINE-n`,
`TOOL-n`; each file's header has the rules), and other notes cite it as `notes/README.md` says.

There's no Mac. Everything is built from Arch Linux in WSL2, and testing happens on a physical
iPhone (iPhone 13, iOS 27.2, free Apple ID).

Where the rest is (read the one a task touches):
- `README.md`: layout, commands (the full list: `tools/dine <group> --help`), device connection,
  the debug server, interactive lldb.
- `docs/first-run.md`: setup on a new PC, where each tool comes from, build caveats.
- `notes/dev-reference.md`: details few tasks need (running ATL by hand, the UI agent, lldb
  internals, iOS build traps); its Contents list says when to read each section.
- `notes/atl-port.md` (ATL slots, builds, milestones), `notes/decisions.md` (fork decisions),
  `notes/art-findings.md` (ART config), `notes/nav-gestures.md`, `notes/icons.md`.
- `tools/cleanroom/README.md`: clean-room rewrites (the method, briefs for each role, scripts).

## Commands

`tools/dine` is the single entry point (`tools/dine <group> --help`); it sources `env.sh` itself.
For direct tool use, `source env.sh` first (`PATH` with `.venv/bin`, `out/tools/bin`, `tools/`;
`DINE_IOS_SDK`, `DINE_LLDB`, the Linux prefix).

**Before installing any new tool, look for a package first, in this order:**
1. `pacman -Ss <name>`
2. `paru -Ss <name>` (AUR; prebuilt `-bin` variants count)
3. PyPI, via uv: `uv add --group tools <name>` (then `uv sync`). Never `uv tool install`, pip or
   pipx.

Only if none of them ships it, download it manually, pinned, into a gitignored dir in the repo
(`out/tools/bin`, `out/downloads`). Never install to `~/.local` or other system dirs. Add every new
tool to `docs/first-run.md` under its source. The one exception is accord, our `actool`: `cargo
install` from its GitHub repo (`docs/first-run.md`).

```sh
tools/dine ios tunnel start|status       # iOS 17+ developer services; start mounts the DDI
tools/dine ios build-art | build-atl     # dine-art, dine-atl for iOS (not run by ios run); build-atl after linux build atl
tools/dine ios run [App]                 # native libs, dev payload (built from its sources), asset catalogs, xtool dev, launch
tools/dine ios icons                     # Icons.xcassets from its sources.txt
tools/dine linux build [bionic|art|opensles|atl|atl-headless|atl-headless-one ...]   # default: all, in that order
tools/dine test runtime [fetch|build|run|all] [-f REGEX] [--network] [--ios] [--update-expectations]   # --ios: the [ios] list in Dine
tools/dine test app-code [-f REGEX] [--gtk | --one-vm | --ios] [--update-expectations]
tools/dine test apps [-f REGEX] [--gtk | --ios] [--update-expectations]   # real APKs to their log markers
tools/dine test package [-f REGEX] [--update-expectations]            # install, query, removal on headless
tools/dine test app-ui [-f REGEX] [--gtk | --one-process | --ios [--fresh]] [--update-expectations] [--update-goldens]   # test APKs as scenarios
tools/dine test native [-f REGEX] [--gtk] [--update-expectations]    # an ATL build's meson tests (loop, pointers, device, system, shell, media)
tools/dine test toolchain [-f REGEX] [--update-expectations]         # phone only: Dine's C++ library, asset catalog
tools/dine test dine-ui [scenario|area…] [--list]   # phone only: Dine's own UI (launcher, gestures, apps list, windows), lldb
tools/dine test phone [AREA…] [--fresh] [--blank] [--list]   # every phone suite, or these areas of them; --blank: a black screen at the end
tools/dine test unit                     # harness + tools/py unit tests
tools/dine dbg start-server [--target gtk|headless --app <apk>] | stop-server
```

**Dev and release builds:** iOS builds are dev builds unless `DINE_RELEASE=1` (or `tools/dine
--release`) is set on `ios build-atl` and then `ios run`; `ios run` stops when the ATL build's
`test_hooks` doesn't match the flag. A release build leaves out every dev and test part: the dev
screens in `apps/Dine/Sources/Dine/Dev/` (`#if DEBUG`; xtool `-c release`), the libs in
`native/dev/` (hello, runtimetests; Swift imports them only from `Sources/Dine/Dev/`), artbridge's
`dev*.cpp` (ART's junit boot jars, `-Xcheck:jni`, probes), ATL's test hooks (meson `test_hooks`:
the natives; `ATLTestHooks` stays in the shared api-impl.jar),
`Resources/Dev.xcassets`, and the test APKs, test jars, junit jars and the UI agent
`libuidrive.dylib` (`out/ios/dev`, bundled as `dev/`; `ios launch` injects the agent). A release
`ios run` ends with a check of its bundle (a new dev-only part gets a marker in
`tools/py/dine/ios.py` `DEV_MARKERS`). `dbg ui`, `dbg fresh`, `test dine-ui`, `test phone`, `test app-ui
--ios`, `test app-code --ios`, `test apps --ios`, `test runtime --ios` and `test toolchain` need a dev build. A release
build can't start an app until the launcher gets APK import (:=atl-port::M8a=:).

**On-device and Linux-build debugging go through a subagent, never raw `lldb`/`pymobiledevice3` with
`sleep`/`grep` waits.** Both drive `tools/dine dbg` (target `ios`, `gtk`: ATL's gtk build on a
hidden display, or `headless`: its headless build under `-c`; the task names which) and leave the
server up for the next task; continue them with SendMessage. Spawn neither from plan mode: it
blocks every launch, attach and tap.
- `dine-peek` (Sonnet, fast): a fully specified read, e.g. "value of `self.native` at
  `HelloView.swift:23` after activating hello++", a log line after given UI steps, a dine-ui run, a
  screenshot.
- `dine-debugger`: anything that needs diagnosis, stepping or judgment (why it crashes, where a value
  goes wrong).

## Tests

Test suites live in the repo that owns the code (`tests/README.md` has the map); the engine is
`tests/harness/`. The runtime suite (`dine-art/tests/runtime/`, AOSP ART run-tests), the app-code
suite (`dine-atl/tests/app-code/`, JUnit 3 APKs for `android.*`, on the phone in one Dine), the app-ui suite
(`dine-atl/tests/app-ui/`, scenarios over the headless build's `-c`, the gtk agent or, on the
phone, Dine's dev control), the native suite (`dine-atl/tests/native/`, a build's meson tests),
the toolchain suite (`tests/toolchain/`, on the phone), apps and package are graded against their
`expectations/` (exit 1 = a regression, a listed test that didn't run, or a stale entry).
After a fix makes tests pass, or after adding tests, rerun with `--update-expectations`; it writes
nothing while a regression stands, and the files change inside the fork that owns the suite
(`tests/harness/README.md` "Baselines"). No linters yet.

An area (`crashes`, `dialogs`) is one topic with the same folder name in app-code and app-ui, and dine-ui's scenarios name one: while
working on it run `tools/dine test phone <area>`, the whole pack at the end of a task. Which suite a new test belongs in:
`tests/README.md` "Where a test goes".

**Never commit a third-party APK** (an app we didn't write) to any repo: they live in gitignored
`third_party/apks/` under the names in `docs/first-run.md` §8, and a new one gets a row there.

`dine-ui` tests: iOS `tools/dine test dine-ui` for Dine's own checks through its UI, `touch`, `launcher`,
`gestures`, `windows`, `crash`, `outside`, `hang`, `again`, `again-never`, `start-under-alert`, `stuck`, `stuck-quits`, `no-vm-*`, `no-thread`, `outside-early`, `night-*` and `lldb` (dev build; pass/fail, it stops at the first failed step; `--list` prints
every check; the table is `tools/py/dine/dineui.py`). It and the phone's graded suites start
the debug server when none runs: `tools/dine test app-ui
--ios` for the test APKs in Dine, `test app-code --ios`, `test runtime --ios` (`--network` adds https) and `test
toolchain` for the tests with no UI, `test apps --ios` for Gravity Defied. On Linux the
graded suites stand in for `dine-ui`: `test app-ui` (`--one-process`: several apps in one process) and
`test native`, each also `--gtk` (on a hidden display), and `test apps --gtk` for Gravity Defied.

## Forks and builds

- `dine-art/` and `dine-atl/` are git submodules: our forks of art_standalone and
  android_translation_layer (`git@github.com:MiloLug/dine-{art,atl}.git`, branch `dine`; remote
  `upstream` = gitlab). ART/libcore and ATL changes are made there; the superproject records the
  SHAs. **Don't commit or push in them without asking.**
- **Both forks must keep building and passing on Linux** (`tools/dine linux build` +
  `tools/dine test runtime`): Linux is the fast loop and the reference for the iOS port.
- dine-art and dine-atl: upstream isn't merged: read its commits and reimplement the relevant ones
  by hand (`notes/decisions.md` has where each one's hand ports start). Keeping our diff small or
  merge-friendly is not a goal: refactor freely.
- dine-atl: toolkit, OS and native-code-loader code sits behind backend slots (`src/slots/`, backends in
  `src/backends/<slot>/<name>/`, shared code in `src/shared/`); natives not yet behind a slot build
  only with ui=gtk, so a headless build throws `UnsatisfiedLinkError` on them. AOSP code ported
  into the fork is listed in `dine-atl/licensing/AOSP.md`. What is under which license, and what has to be MIT: `licensing/README.md` in each repo.
- dine-atl's C and Objective-C call Java only through the generated `jc_*` wrappers: add the member
  to `dine-atl/src/jni_calls/jni_calls.list`, include `"jni_calls.h"`, call the wrapper
  (`dine-atl/doc/QuickHelp.md`, "calling Java from C"). Never write `FindClass`, a `Get*ID` lookup or
  a `jc_*` function by hand, and never edit the generated `jni_calls.{h,c}`. After changing that C,
  run `tools/dine test unit`: it fails on a raw lookup and on an unused list entry.
- dine-atl builds: desktop (gtk, `out/linux/build/dine-atl`, installed), headless (cli, not
  installed, `out/linux/build/dine-atl-headless`), headless-one (the same for several apps in one
  process, `out/linux/build/dine-atl-headless-one`, with headless's jars) and iOS (uikit, meson cross,
  `out/ios/build/dine-atl`; it compiles no Java and uses the Linux build's jars and headers).
  **Never build two Linux ones at once:** gtk and headless write `src/api-impl-jni/generated_headers`.
- dine-atl's process mode, one app per process or several in one, is the meson option `process_mode`
  (the table of what each `host` supports is in `meson.build`). Code asks for the mode
  (`ATL_ONE_PROCESS` in C, `ATLLoadedAppManager.isOneProcess()` in Java), never for iOS.
- In Dine, artbridge owns the one VM; each app's Android main thread is an 8 MiB pthread with its
  own CFRunLoop. uikit queues UIKit changes on it and sends them to UIKit's thread once per layout
  or draw pass; UIKit's thread must never wait for an Android one.
- dine-art builds with its own make build and gcc, in-tree (`dine-art/out`, ~2 GB);
  `____TARGET=ios` cross-compiles. Make doesn't track flag changes: after editing cflags in an
  `.mk`, delete the module's `out/host/*/obj` **and** `out/host/*/gen` intermediates (stale
  generated `asm_defines.h`).
- **We target newer Android, not Android 10.** Rules, behaviour and code come from the newest AOSP
  release that works on our ART and libcore; older apps stay supported by a branch on their targetSdk
  where they need the old behaviour. "Android 10 does it so" is no reason for a design. What is still
  old is a present state: ART Android 10 (`android-security-10.0.0_r75`), libcore 8.1/9, ATL's device
  level (`SDK_INT`) 29 (`notes/decisions.md`).
- accord is this repo's `actool`: anything that needs `actool` runs the `accord` command, never
  Xcode's (there is none) or the `../dine-accord` checkout. Icons: the SF Symbol where iOS has one,
  else the Fluent pack (`notes/icons.md`).

## Gotchas when operating tools

- **Never run xtool with stdin = `/dev/null`.** It crashes with `epoll_ctl … Operation not
  permitted`. When running non-interactively, use a pty (`script -qec "xtool …" /dev/null`).
- **Ask the user before answering yes to xtool prompts.** For example,
  `The following certificates must be revoked … Continue? (yes/no)` is an Apple ID account
  change: it breaks other sideload tools' certificates.
- **Ignore `DebugserverClient.Error.unknown` from `xtool launch` / `xtool dev`** (pre-iOS-17
  debugserver). Launch with `pymobiledevice3 developer dvt launch --tunnel '' <bundle>` instead.
  Every `pymobiledevice3 developer …` command takes `--tunnel ''`.
- **"Failed to launch process with bundle identifier …"** means the phone is locked or the
  developer certificate isn't trusted on the phone. Ask the user to unlock or trust. Apps that are
  backgrounded get killed.
- **`xtool dev run` hangs after `[Installing] 100%`** while an old, once-debugged app process
  lives: `tools/dine ios kill Dine` and rerun (`ios run` kills it first).
- lldb: always `$DINE_LLDB` (`tools/libexec/lldb`), never a system lldb; its setup and traps are in
  README "Interactive lldb" and `notes/dev-reference.md`.
