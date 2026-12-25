<!-- SPDX-License-Identifier: MIT -->
# New test suite: interpreter tests, Dine-app tests, tests with no UI

Every stage here is done; the file is as it stood when the last one closed. Its stages are in
the namespace `new-test-suite` (`notes/README.md`).

Stages that split Dine's tests three ways:
- the interpreter suite: Android apps on ATL and ART, one scenario format on headless, gtk and the phone;
- the Dine-app smoke: Dine's own UI on the phone;
- tests started with no UI at all.

They also give headless a `tools/dine dbg` target. The order against the other stages is
`notes/steps.md`. The suite map is `tests/README.md`, the grading rules are `tests/harness/README.md`
"Baselines", and the phone runner's design is `notes/atl-port.md` "Tests". Defects found on the way
get codes in `notes/bug-tracker.md`, other work in `notes/general-todo.md`. Each stage starts with
its plan (superpowers:writing-plans with the consilium).

Task markers:
- `[ ]` open;
- `[?]` a decision is needed first;
- `[x]` done.

## Stages

| Stage | Scope | Targets | State |
|---|---|---|---|
| :=new-test-suite::TS1=: | the scenario format, the runner, the split | headless | done; the display-list compare is :=new-test-suite::TS2=:'s |
| :=new-test-suite::TS2=: | headless and gtk targets, headless `dbg` target; the `run-*.sh` scripts and `linux smoke`'s gtk checks ported | headless, gtk | done (:=new-test-suite::TS2a=: headless, :=new-test-suite::TS2b=: gtk and `test native`) |
| :=new-test-suite::TS3=: | Dine's compiled-in control, the iOS target; `dbg smoke`'s `atl-*` scenarios ported | iOS | done |
| :=new-test-suite::TS4=: | the Dine-app smoke | iOS | done (`tools/dine test smoke`) |
| :=new-test-suite::TS5=: | tests started with no UI: hello, the probe, ART | iOS | done |

Order: :=new-test-suite::TS1=:, :=new-test-suite::TS2=:, :=new-test-suite::TS3=:, :=new-test-suite::TS5=:, :=new-test-suite::TS4=:; :=new-test-suite::TS4=: and :=new-test-suite::TS5=: need :=new-test-suite::TS3=:'s control. They come before :=atl-port::M7a=:: :=atl-port::M7=:'s
runners (the `device` slot's base item in `notes/platform-features.md`) are written in this suite.

## Why

- Headless's `-c` drives scripts and agents, not people. There is no screen, positions come from
  a `dump`, and a drag is touch lines with coordinates read off the dump. Each event is
  timestamped when ATL delivers it, so the script's speed sets a fling's or a long press's timing.
  `tap <text>` matched a text node's exact text whether it was on screen or not
  (:=bug-tracker::ATL-186=:, fixed in :=new-test-suite::TS2a=:), and `tools/dine dbg` had no headless target
  (:=new-test-suite::TS2a=: added one).
- An interpreter check is written four ways:
  - the `run-*.sh` scripts: bash, each output line checked in order;
  - `linux smoke`'s gtk checks: Python sessions over the gtk agent;
  - `dbg smoke`'s scenario tables, on the phone;
  - the graded suites: framework, apps, package.

  Only the graded suites have `expectations/`.
- `dbg smoke`'s `atl-*` scenarios reach an APK through Dine's launcher UI (the `atl` tile,
  `Recent apps`, `back to app`) and check the launcher (`Add App`, `nav: launcher root`). A
  launcher change fails an interpreter check, and a tile off the screen can't be started
  (:=general-todo::TOOL-15=:).

## Decided

- Two smokes, almost fully apart:
  - Dine as an app: the launcher, edge gestures, the apps list, Dine's own screens, driven
    through its UI on the phone;
  - Dine as the interpreter: Android apps on ATL and ART.
- An interpreter test starts its APK directly and triggers the system actions directly: back,
  minimize, and the return from minimize. UI automation stays inside the app's own views: no
  launcher walk, no Home button.
- Home is the outside system minimizing the app. The verb is minimize on every target, headless
  included (its `home` before :=new-test-suite::TS2a=:).
- On the phone the system Android sees is Dine. Start, back, minimize and the return run Dine's
  own path: the code the atl tile, the gestures and the apps list call. The Dine-to-ATL glue stays
  under test.
- The phone's triggers are compiled into the dev build and answer over usbmux, as the uidrive
  agent does. Nothing is sent through `dbg` or lldb at run time: that is too slow.
- Tests that need no UI (ART's, the probe, hello's natives) are started directly, and their results
  are read from the log.
- The `run-*.sh` scripts become scenarios of the graded suite, and headless gets a `dbg` target.
- The interpreter suite is graded like the Linux suites on every target, the phone included. Each
  build has its own `expectations/` file, and a regression or a listed test that didn't run fails
  the run.
- One scenario format and one runner for every target.
  - A scenario is shared across targets when the APK is its subject.
  - A scenario about the host names its one target: exact insets, size, 480 dpi, `-b`, Dine's
    containers.
  - A verb its target lacks fails the scenario when it loads; it is never skipped.
- A check for "these lines, in this order, with no other line of those kinds between". The
  `run-*.sh` checks need it: the nav scenarios check their lifecycle, frame and insets lines that
  way.
- The verbs are named `back`, `minimize` and `restore`. Headless's `front` becomes `restore`.
- Values the phone can't fix are patterns there: insets in px at 3x, a window size. Headless checks
  the exact values it sent.
- Scenarios are Python modules in the suite dir, built from `tests/harness/scenario.py`: 8 of the
  16 `run-*.sh` compute taps, drags or checks from a dump or a clock, which data files couldn't
  express without hooks.
- The suite is `interpreter`, in `dine-atl/tests/interpreter/` (`tools/dine test interpreter`), the
  test APK sources in its `apks/` and the goldens in `goldens/` (moved there in :=new-test-suite::TS2b=:).
- The apps suite (`tests/android-compat/apps/`) stays its own suite.
- A row is one ATL process (`nav:main`).

## Today's checks by kind

| Kind | Today | Targets | Destination |
|---|---|---|---|
| interpreter | the interpreter suite's `demo`, `nav`, `looper`, `crash`, `widgets`, `lists`, `controls`, `text`, `pan`, `frames`, `keyboard` and `config` scenarios | headless | there |
| interpreter | the interpreter suite's `dialog`, `views`, `draw` and `windows` scenarios (from the `run-*.sh` scripts, :=new-test-suite::TS2b=:) | headless | there |
| interpreter | the interpreter suite's gtk rows: `dialog`, `views`, `draw`, `windows`, `input`, `back`, `text` (from `linux smoke`'s gtk checks, :=new-test-suite::TS2b=:) | gtk | there |
| interpreter | Gravity Defied on gtk: the apps suite (`test apps --gtk -f '^gd$'`, `--by-package`) | gtk | there |
| interpreter | `dbg smoke`'s 30 `atl-*` scenarios; `touch`'s `lists` tap and scroll | iOS | the interpreter suite on iOS (:=new-test-suite::TS3=:); `atl-gd` is the apps suite's Gravity Defied, `test apps --ios` (:=new-test-suite::TS5=:) |
| Dine app | `dbg smoke` `touch` (a finger tap on `hello++`, the back swipe), `lldb` (the debug server on Dine); no launcher test (:=general-todo::DINE-15=:) | iOS | the Dine-app smoke, `tools/dine test smoke`: `touch`, `launcher`, `gestures`, `lldb` (:=new-test-suite::TS4=:) |
| no UI | `dbg smoke` `hello`, `probe`, `art` (seven authored runtime tests, :=general-todo::TOOL-14=:) | iOS | `test runtime --ios` (the seven) and `test toolchain` (hello, the probe), through :=new-test-suite::TS3=:'s control (:=new-test-suite::TS5=:) |
| no UI | `tools/dine test native` (an ATL build's meson tests: `loop`, `pointers`; :=new-test-suite::TS2b=:) | headless, gtk | there |

## The verbs today

| Verb | headless (`-c`) | gtk (gtk agent) | iOS |
|---|---|---|---|
| start an APK | the process with `-l <activity>` | the process with `-l <activity>` | the `atl` screen's tile |
| back | `back` | `back` | the `Back` accessibility action (`navigator.back()`) |
| minimize | `minimize` | none | the `Home` accessibility action (`navigator.home()`) |
| restore | `restore` | none | `Recent apps`, then `back to app`; or the app's tile again |
| find a view | `dump`, `tap <text>` (`tap: off screen` for a clipped view) | `ls`, `at`, `activate` (`off screen` for a clipped view; no scroll: :=general-todo::TOOL-30=:) | `ls`, `activate` |
| touch | `touch down\|move\|up\|cancel` | `touch` (`dbg ui tap`, `drag`) | `touch`, `gesture` |
| keys, text | `key`, `text …` | `key`, `insert` | `key`, `insert` |
| host state | `insets`, `size`, `night`, `-d`, `-b`, `answer` | scripted dialog answers (`ATL_DIALOG_ANSWERS`) | `appearance` |
| output | stdout | stdout | the syslog, through the debug server |

## TS1: format, runner, split

- `[x]` The scenario format: a start, the system verbs, input, waits, the ordered-lines check,
  view-tree and display-list compares against goldens, and the scenario's targets. Built
  (`dine-atl/tests/interpreter/README.md`): the start (`-d`, `-b`, env, ART options), back,
  minimize, restore, insets, size, tap, touch, `wait`, `expect`, `logged`, the view-tree golden,
  targets; :=new-test-suite::TS2a=: added `key`, `text`, `night`, `answer`, `dump`, `seek`, `check`, `absent`, `pause`,
  an app that exits by itself with its status (`ends`), points read from a dump (`at`), regex
  classes and lines, `forbid`, `allow` and `serial`; :=new-test-suite::TS2b=: the display-list compare (`golden`), the
  gtk verbs, replies (`replied`, `poll`), `only`, `tag`, `wrap`, `keep`/`kept`.
  - Python modules ([Decided](#decided)).
- `[x]` The runner in `tests/harness` (`interpreter.py`), driving headless through today's `-c`,
  graded by `expect.settle` against `linux-x86_64-headless`; `linux-x86_64-gtk` comes with :=new-test-suite::TS2=:'s
  gtk target and `ios-arm64-uikit` with :=new-test-suite::TS3=:. `tools/dine test interpreter`.
  - `interpreter`, in dine-atl ([Decided](#decided)).
- `[x]` Each row of [Today's checks by kind](#todays-checks-by-kind) has its destination.
  - The apps suite stays apart ([Decided](#decided)).
- Done: `run-nav.sh` and `run-demo.sh` run as 14 graded rows and are removed with `linux smoke
  nav`, `demo` and `demo-480`. With `nav_home` reporting Home as the app's move
  (`src/shared/activity.c`), `nav:main`, `nav:back-start` and `nav:back-start-b` regress. The
  runner's faster writer found :=bug-tracker::ATL-187=:, fixed in :=new-test-suite::TS1=:.

## TS2: headless and gtk

Split in two: :=new-test-suite::TS2a=:, the headless part, done; :=new-test-suite::TS2b=:, gtk and the scripts with a gtk mode, next.

- `[x]` The headless target: every verb of [The verbs today](#the-verbs-today) over `-c`. The cli
  host's `home` and `front` became `minimize` and `restore`.
  - `-c` stays the wire (the user's answer).
- `[x]` A `dbg` target `headless`: `dbg start-server --target headless --app <apk>` and `dbg ui`
  on it (`ls`, `tap`, `activate`, `drag`, `press`, `insert`, `back`), `attach` included, for triage
  like :=atl-port::M6c=:'s through dine-peek and dine-debugger. It shares one driver with the suite's headless
  target (`tools/py/dine/headless.py`, `viewtree.py`).
  - :=bug-tracker::ATL-186=: fixed in :=new-test-suite::TS2a=: (the user's answer): `tap <text>` answers
    `tap: off screen <text>`.
- `[x]` The display-list compare against a golden (`draw.displaylist`), with run-draw's port (:=new-test-suite::TS2b=:):
  `golden(file, pattern)`.
- `[x]` The gtk target, from `tools/py/dine/gtkdrive.py` (:=new-test-suite::TS2b=:): `tools/dine test interpreter
  --gtk`, the agent's `dump` as its barrier, replies as values, `only(target, …)`.
  - :=general-todo::TOOL-28=: fixed in :=new-test-suite::TS2b=: (the user's answer): gtk's `dbg ui tap`,
    `drag`, `press`; `activate` and `at` answer `off screen` for a clipped view. No `dbg ui`
    input scrolls a gtk ScrollView: :=general-todo::TOOL-30=:.
- `[x]` Port the `run-*.sh` checks and `linux smoke`'s gtk checks. A ported check counts only
  after a run where it fails with the line it guards reverted or mutated. Then the scripts,
  `common.sh` and their `linux smoke` entries are removed. :=new-test-suite::TS2a=: ported and removed looper, crash,
  widgets, lists, controls, text, pan, frames, keyboard and config; :=new-test-suite::TS2b=: ports dialog, views, draw
  and windows (both modes) and the gtk checks.
  - `linux smoke` goes in :=new-test-suite::TS2b=:: the loop slot's meson tests (`loop`, `pointers`) move to a new
    `tools/dine test native` (the user's answer). Tests stay grouped by what they test, with the
    target as a flag.
  - The test APK sources and goldens moved to `dine-atl/tests/interpreter/{apks,goldens}/` (:=new-test-suite::TS2b=:).
- Done when:
  - every check the scripts and the gtk smoke make runs as a graded scenario;
  - `dbg ui` drives a real APK on headless (done in :=new-test-suite::TS2a=:: widgets.apk and Gravity Defied).
- :=new-test-suite::TS2a=:: 53 graded rows on headless. The faster writer found :=bug-tracker::ATL-188=:,
  and runs under load :=bug-tracker::ATL-189=: and :=bug-tracker::ATL-190=:, all
  fixed in :=new-test-suite::TS2a=:. A new scenario is trusted after the stress run (4 whole suites at once).
- :=new-test-suite::TS2b=:: 93 rows on headless, 33 on gtk, both graded; `tools/dine test native` (graded, the user's
  answer) on both builds; `linux smoke`, the scripts and the gtk Python checks removed.

## TS3: Dine's control and the iOS target

- `[x]` The control in Dine's dev build (`apps/Dine/Sources/Dine/Dev/DevControl.swift`, `#if
  DEBUG`). It starts an APK, at an activity when one is given, through the code the atl screen's
  tile runs (`Dev/AtlStart.swift`). Back, minimize and restore go through the navigator entry
  points that the gestures and the apps list call. A release build leaves it out (`DEV_MARKERS`).
  - A port of Dine's own, 47803 on dev launches, reached over usbmux with uidrive's client code
    (the user's answer). uidrive's `docs/design.md` says why it is no second UI agent.
  - Restore opens the apps list and takes its "back to app" (the user's answer); a running APK's
    start brings it back as its tile does (`restore(apk)`).
  - `settled` answers whether real input reaches the screen: UIKit drops touches while the
    container's present runs.
- `[x]` The iOS target: `tools/dine test interpreter --ios` (`IosSession` in
  `tests/harness/interpreter.py`, `tools/py/dine/iosdrive.py`). A fresh Dine per row; the closing
  `dump` is ATL's test-hook dump (`atl_test_dump`, shared with headless's cli host), sent by the
  control.
- `[x]` Port `dbg smoke`'s `atl-*` scenarios and `touch`'s lists part: 30 ios rows in the modules
  of their APKs. They stop walking the atl screen and stop checking the launcher. `atl-gd` became
  the apps suite's Gravity Defied on the phone (:=new-test-suite::TS5=:).
  - `atl-two-apps` is the phone-only row `apps:two-apps`, with `start` for the second app and
    `restore(apk)` (the user's answer).
  - Each row failed with a waited line changed (its first and its last), each `forbid`, `absent`
    and target-fault gate on a line made to hit it, and the Swift glue's and the uikit dialog's
    mutations on the line the old smoke scenario failed on.
- `[x]` The `ios-arm64-uikit` expectations.
- Done when: the ported scenarios run graded on the phone, each started with no UI step in Dine.
- :=new-test-suite::TS4=: takes over what the ported rows dropped: `nav: launcher root` and `Add App` after Home and
  Back, the atl tiles, Recent apps and "back to app" as a person reaches them, and the back on the
  task root towards the launcher (:=general-todo::DINE-16=:).

## TS4: the Dine-app smoke

- `[x]` `dbg smoke` keeps Dine's own checks: `touch`'s tap and back swipe, and `lldb`. Then it gains
  the edge gestures of `notes/nav-gestures.md`, the apps list and the launcher
  (:=general-todo::DINE-15=:, :=general-todo::DINE-16=:). Built as two
  scenarios that reach everything as a person does (finger taps, edge drags, the VoiceOver
  actions):
  - `launcher`: Add App's dialog, the launcher's own swipes, the apps list's swipe-down and its
    "Recent apps";
  - `gestures`, on the nav APK from its atl tile: every default binding, short swipes that cancel,
    a swipe over B's excluded span, the apps list from the app and from the launcher, "back to
    app", the app's tile again, Back on the task root, Home with A's alert up, and looper's exit,
    which leaves the atl screen up.
  - :=general-todo::DINE-15=:: the dialog is opened and cancelled only (the user: "Open and cancel only"); adding an
    app waits for :=atl-port::M8a=:.
  - :=general-todo::DINE-16=:: today's behaviour (the user: "Today's behaviour"); the Back on the task root step
    flips when :=general-todo::DINE-16=: is built.
- `[x]` Pass/fail (the user: "1 - pass/fail"). It moved to `tools/dine test smoke` (the user:
  "smoke is testing, not debugging"), which starts the debug server when none runs, as the phone
  suites do; `dbg smoke` is gone.
- Done when: `dbg smoke` holds no `atl-*` scenario, and none that starts a test needing no UI. Met:
  `test smoke` holds `touch`, `launcher`, `gestures` and `lldb`.

## TS5: tests with no UI

- `[x]` `hello`, `probe` and `art`'s seven runtime tests start through :=new-test-suite::TS3=:'s control (its verbs
  `hello`, `probe`, `art`), and their results are read from the log.
  - The seven: `tools/dine test runtime --ios`, `corpus.toml`'s `[ios]` list, a fresh Dine per test,
    graded exact against `expected.txt` from the VM's output (artbridge's `output` category, up to
    its end line written behind it). A test's `expected-<platform>.txt` wins where a platform
    library prints its own messages (the user's answer: the test adapts, the library isn't
    changed); `dine-0003-https` has one for iOS's trust error.
  - hello and the probe: the phone-only suite `tools/dine test toolchain` (`tests/toolchain/`); the
    ART platform probe's values stay ungraded on the art screen.
- `[x]` Not :=general-todo::TOOL-14=:'s phone runner (the user's answer): the AOSP run-tests on the phone stay
  :=general-todo::TOOL-14=:, with push and pull measured working. Of the other suites only
  the apps suite runs on the phone (the user's answer): `tools/dine test apps --ios`, so `atl-gd`
  left `dbg smoke`; the framework suite waits on instrumentation in Dine's embedded ATL host
  (:=general-todo::TOOL-31=:), the package suite on :=atl-port::M8a=: (:=general-todo::TOOL-41=:).
- `[x]` `dbg smoke` holds no `hello`, `probe`, `art` or `atl-gd`.
- Done when: hello, the probe and the seven runtime tests run on the phone with no UI step.

## Docs

Each stage updates every doc that names a runner it replaces
(`grep -rlE 'linux smoke|dbg smoke|run-[a-z]+\.sh' --include=*.md`), including `CLAUDE.md`'s
Commands and Smoke tests, and the dine-peek and dine-debugger agents in `.claude/agents/`.
