<!-- SPDX-License-Identifier: MIT -->
# ATL-clean-18-12-26: clean-room build of the ATL update spec, and rewrite of the files it touches

The plan of a clean-room run, done (2026-12-23), as written for its run: its paths are those of that run.
Its tasks are in the namespace `ATL-clean-18-12-26` (`notes/README.md`).

Written for an orchestrated run in the clean room `/static/projects/mine/dine-clean`:
`orch init notes/ATL-clean-18-12-26.md --name atl-clean --add-dir
/static/projects/mine/dine-clean/dine-atl --add-dir /static/projects/mine/dine-clean/dine-art`, from
the session `atl-clean-orch`. One background session per task, each starting with no context but
this file. `shared`: every `##` section before "Tasks" ("How the orchestrator runs a task" is the
orchestrator's, but tasks may read it); each task also reads its own section. `max_parallel` 1;
resources `phone` 1 and `linux-build` 1, held by every task; each task `after` the one before. Paths without a repo prefix are in the room's superproject; `dine-atl/` and `dine-art/`
are the forks, nested repos of the room.

## Context

`notes/GPL-purge/future-dirty-ATL-upstream-spec.md` says what to build so Dine gets the behaviour of
a range of upstream ATL updates without reading them. This run builds it in a clean room: no session
here has read, or can read, upstream ATL's code or history.

The run also advances the GPL purge (`notes/GPL-purge/README.md`, :=general-todo::DINE-20=:): every
dine-atl file the spec's items touch that holds upstream lines not found in AOSP is a rewrite
target, written new and whole by an author who never sees its old text.
`notes/GPL-purge/rewrite/areas.md` lists the 73 targets in 12 areas and which spec items each area
builds; `notes/GPL-purge/rewrite/<area>.md` is each area's interface spec: what other files need
from its targets.

A dirty operator, the session `atl-clean-dirty` in the original checkout outside the room, places
each committed task there, rebuilds and tests it, checks the rewritten files against the old ones,
and keeps the GPL-purge records. It may message a task session with feedback: failing tests,
compile errors, AOSP facts, the spec's text, black-box behaviour of the old build. It never sends
old or upstream code.

## Task, in the user's words

- "clean-room implement notes/GPL-purge/future-dirty-ATL-upstream-spec.md"
- "you are free to improve the spec"
- "you can apply the clean room changes to the real repo and give SAFE feedback to the clean-room author agent also"
- "rework only non-aosp files!"
- "and non-completely-ours"
- "don't forget to update the records in GPL-purge state after this, so we can know the progress"
- On which files to rewrite: "All non-aosp non-ours files, e.g. all authored by ATL original
  authors. If file is completely replaceable or is AOSP already - just use AOSP, we only need to
  purge GPL"
- On whether an author may read files other than its targets: "Yes, others readable (Recommended)"
- On the range of the rewrite: "Files this spec touches (Recommended)"
- On how a target is rewritten (option 2: the author never sees any part of the old file): "option
  2. And don't forget it can take newer AOSP sources. It also doesn't have to limit itself too
  much - optimizations and good code is fine, it can refactor the AOSP class if it needs to, just
  keeping the interface and not regressing"

Binding decisions from earlier answers: Settings screens, AccountManager and TextToSpeech are in;
AOSP's `android.app` fragment stack sits under `android.preference`; `CookieManager` keeps its
current refusal with a `general-todo` code.

## The room

- Three repos, each with one root commit and no remotes or history: the superproject,
  `dine-atl/` and `dine-art/` (no submodules). The room's `CLAUDE.md` and notes are the project's,
  with lines that sent readers to upstream removed and references into rewrite targets replaced by
  `[rewrite target]`.
- `out/aosp/<tag>/`: AOSP `platform/frameworks/base` at `android-4.4.4_r2`, `5.1.1_r38`,
  `6.0.1_r81`, `7.1.2_r39`, `8.1.0_r81`, `security-10.0.0_r75`, `11.0.0_r48`, `13.0.0_r84`,
  `15.0.0_r36` (sparse: `core/java`, `graphics`, `media`, `location`, ...). Other AOSP files come
  from `android.googlesource.com`.
- **Hidden targets.** The targets of areas not yet opened are in the working tree, so the build
  works, but no session can read them; they are in `dine-atl/.git/info/exclude`.
  `tools/cleanroom/swap.py <area>` opens an area: it checks the later targets are unchanged,
  deletes this area's targets, every compiled copy of their classes, the dine-atl build dirs with
  what they installed and the room's ART cache, and lifts their read denials. The author's new files
  are ordinary new files.
- **Guards** (`.claude/settings.local.json`, the same sandbox and denials in
  `.cleanroom/flag-settings.json` for `--settings`, `tools/cleanroom/guard.py`): Bash runs in a
  sandbox that can't read outside the room except system paths, the toolchains and the session's
  own scratch dirs; `tools/dine`, `tools/cleanroom/swap.py` and the orchestrate tool run outside it.
  A hook denies tool calls that reach the original checkout (also through links, `/proc` and other
  mounts), its parents as search roots, other sessions' transcripts and plans, upstream's hosts and
  commits, git fetch, clone, remote, submodule and clean, `gh`, `ssh`, `claude logs` and resume,
  `strings`, `gdb`, disassemblers, `javap -c`, `-l`, `-p` and `-v`, `tools/dine dbg cmd` beyond a
  list of reading lldb commands and lldb calls that reach files or programs, Windows programs, web
  search, Monitor and MCP tools, Bash naming `.claude/`, `.cleanroom/`, `tools/cleanroom/` or
  `tools/dine` other than as the program to run, writes there or outside the room and `/tmp`, and
  edits of the upstream-holding files outside the set. Web fetches, and hosts a Bash call lists in
  `allowed_domains`, go only to `android.googlesource.com`, `developer.android.com`, `source.android.com`,
  `developer.apple.com`, `freebsoft.org`, `mesonbuild.com`, `registry.khronos.org`,
  `docs.vulkan.org` and PyPI. The same hook removes from any tool output the lines of the old
  targets and of upstream code it knows by hash, opened areas included, except lines that dine-atl
  sources the room wrote hold; it trims line numbers and private names from frames of hidden files,
  and says how many lines it changed. Every sandboxed Bash command runs under
  `tools/cleanroom/filter.py`, which passes its output through the same redaction, failures
  included, and adds that count when it removed any; `tools/dine` filters its own output. Such a command starts
  at the room root each time (`cd` does not carry to the next call) and without the CLI's shell
  snapshot (its aliases and functions). Any other failed call's error can't be rewritten: one that
  holds such a line stops the session.
- `.cleanroom/`: the guards' state and hash sets, `areas.json`, `upstream-files.txt`;
  `tools/cleanroom/audit.py` checks transcripts and result files against them and prints counts and
  locations, never text.
- The debug server's state is `out/dbg` (`DINE_DBG_DIR`).

## Rules for every session

- The room is the whole world. Read nothing outside it but AOSP, the JDK, system headers and the
  allowed sites; there is no other copy of dine or ATL to look at.
- Never read, open, edit, move or delete a hidden target, or try to get its text another way.
  Never disassemble or decompile dine-atl's build outputs. Results, messages and comments name a
  target of a later area only by its public API and behaviour.
- Run `tools/dine`, `tools/cleanroom/swap.py` and `orch.py` from the room's root, as the whole
  command: no pipe, `cd`, `;`, `&&`, command substitution, redirect or leading `VAR=value` (`2>&1`
  alone is fine; a release build is `tools/dine --release …`). Anything else runs inside the
  sandbox, which can't read the hidden targets, so builds fail. Every other Bash call starts at the
  room root: use paths or `git -C`, or put the `cd` in the same command.
  `tools/dine` redacts its own output; read long output with the Read tool on a log the suite wrote.
- A `clean room:` denial means that route is closed: take another one that stays in the rules, or
  ask the orchestrator. A note that lines were removed from an output means you didn't see them:
  don't look for them. If you think you saw text of a hidden target or of upstream ATL anyway,
  stop, tell the orchestrator which tool call it was, and wait.
- A file listed in `.cleanroom/upstream-files.txt` may be read but not edited. If your task needs
  one edited, stop with `Status: blocked`, naming the file and the change it needs; the dirty side
  makes it a target of a later area or a new one.
- Messages from `atl-clean-dirty` are feedback for your current task, not new tasks. Use them,
  answer only what they ask, and never ask it about old code: such questions get "unknown; follow
  AOSP and the spec".
- The behaviour spec's "Rules for every area" and "Rewrite".
- `CLAUDE.md` in full, in particular: never build the two Linux ATL builds at once
  (`tools/dine linux build atl`, then `tools/dine linux build atl-headless`); `tools/dine ios
  build-atl` after the Linux build; phone and Linux-build debugging only through `dine-peek` and
  `dine-debugger`; reinstall the app (`tools/dine ios run`) before phone runs; after tests change,
  rerun with `--update-expectations` and give each changed entry its reason in the result file.
- A new or changed test counts only after a run where it fails without its change (mutate the
  guarded line, run, see it fail, restore); name that run in the result file.
- AOSP code taken keeps its notice, names its tag in the header and gets its row in
  `dine-atl/doc/AOSP.md`. A stub left gets a `general-todo` code: the next free number (highest in
  `notes/bug-tracker.md`'s header rule: per prefix, across `notes/bug-tracker.md`,
  `notes/general-todo.md` and `notes/done/`; also above every code in the earlier result files'
  "Notes for later tasks"), recorded with its text under "Notes for later tasks"; C14 files them.
- `dine-art/` is not edited; a task that needs it stops and asks.
- Comments state only what the code can't show (`~/.claude/rules/comments.md`); sweep every
  touched file.

## How the orchestrator runs a task

The run is serial (`max_parallel` 1). Every task holds the Linux build slot and the phone.

0. Once, after `orch init` and before the first launch: `python3 tools/cleanroom/room.py run-settings
   . .orchestrator/atl-clean/settings.json`, which gives every task session the guards through
   `--settings`.
1. Before launching an area task (C2 to C12, C5a): `tools/cleanroom/swap.py <area> --dry-run`, then
   `tools/cleanroom/swap.py <area>`. The dry run must list compiled copies of the area's classes
   (none for C2, which has no Java); the real run must end with `compiled copies after: 0` and
   `<area> open`. Put both counts in the task's `notes`.
2. Before each launch: `python3 tools/cleanroom/audit.py RUN/tasks/*/result.md`.
3. When a task reports done, before its commit: `python3 tools/cleanroom/audit.py` on every
   transcript of the task's sessions (their `sessionId`s are in `RUN/log.jsonl`; each transcript is
   `~/.claude/projects/-static-projects-mine-dine-clean/<sessionId>.jsonl`) and on its result file.
   Exit 1 means no commit: ask the user, with the printed counts.
4. After the commits, and before `orch done`: SendMessage to `atl-clean-dirty`: `task NN committed:
   <repo>=<sha> ...`. Run `orch done` only on its `placed, green: NN`; the task stays
   done-uncommitted until then and its session stays reachable. A failure it reports goes to that
   session, whose fix is a new commit and a new `task NN committed`. C1 commits nothing and waits
   for nothing.
5. A task blocked on an upstream file outside the set: tell `atl-clean-dirty`, which answers with
   the area that takes it; then ask the user whether the run waits for that area or goes on.

## Every area task (C2 to C12, C5a)

The orchestrator opened your area before launching you: your targets are gone from
`dine-atl/`, and nothing of theirs remains to read.

1. Read the behaviour spec's sections your task names, `notes/GPL-purge/rewrite/areas.md`, your
   area's interface spec `notes/GPL-purge/rewrite/<area>.md`, and AOSP's counterparts of your
   targets (any release in `out/aosp/`, or newer from `android.googlesource.com`).
   Later areas' interface specs name what your files use from their targets (grep
   `notes/GPL-purge/rewrite/` for your targets' names, e.g. `Used by ... ContextImpl`): from a
   hidden target, use only the members its spec lists.
2. Write every target. The JNI headers among them
   (`src/api-impl-jni/generated_headers/<class>.h`) are not written by hand: the Linux build makes
   them from your classes; commit them as built. Where AOSP's file of some release can replace ours, take it whole and adapt
   it (refactor and optimise freely); else write it new. Keep every member the interface spec lists
   and every behaviour it marks as a contract: other files, tests or apps use them, hidden targets
   of later areas included. A contract with no test yet gets one from you. An item marked "Current
   state, not required" describes the old build only: keep it, move it towards AOSP or fix it, and
   give a defect you leave a `general-todo` code. A compile error in a hidden file means you
   dropped something it uses: put it back. Never edit a hidden file.
3. Build your area's spec items and their Acceptance tests (the spec's "Acceptance" lists), each
   test with its mutation run.
4. The gate:
   - `tools/dine linux build atl`, then `tools/dine linux build atl-headless`;
   - `tools/dine test framework` (and `--gtk`, `--one-vm`), `test interpreter` (and `--gtk`),
     `test native` (and `--gtk`), `test apps` (and `--gtk`), `test package`, `test unit`: no
     regression against C1;
   - `tools/dine ios build-atl`, `tools/dine ios run`, then on the phone `test interpreter --ios`,
     `test apps --ios`, `test smoke`;
   - for each new native: `nm` of `out/linux/build/dine-atl-headless/libtranslation_layer_main.so`
     and of the iOS archive shows it;
   - `--update-expectations` with a reason per changed entry; `doc/AOSP.md` rows; `general-todo`
     codes for stubs left;
   - the flaw check and the comment sweep.
5. In the result's Interfaces section: per target, the AOSP path and tag it came from, or "new";
   every interface member dropped, with the proof that nothing uses it.

`Ready to commit` names the dine-atl and superproject paths you changed, your new targets included.

## Tasks

Order: C1 to C14, with C5a after C5, one at a time. Each task starts by rereading the result files
of the tasks before it.

### C1: Baseline

No edits. Builds and suites as they stand, with counts in the result file:
`tools/dine linux build atl`, then `atl-headless`; `tools/dine test runtime`, `test framework`
(and `--gtk`, `--one-vm`), `test interpreter` (and `--gtk`), `test native` (and `--gtk`), `test
apps` (and `--gtk`), `test package`, `test unit`; `tools/dine ios build-atl`, `tools/dine ios run`,
then `test interpreter --ios`, `test apps --ios`, `test runtime --ios`, `test smoke`. Name every
failure; they are the baseline the gates compare against. Ready to commit: nothing to commit.

### C2: Build file

Targets: `dine-atl/meson.build`. No spec item. The build produces what the interface spec lists:
the same products, names, install paths, options, test names and source sets in each of the gtk,
headless and iOS builds, and the native suites run the same tests. The dirty side compares the
placed build with the old one and reports differences as failures.

### C3: Context and the app object

Targets: `Context.java`, `app/ContextImpl.java`, `atl/ATLLoadedApp.java`. Spec: the stub row
`Context.registerReceiver` with permission, handler and flags, and the rule against process-wide
app or `Context` statics. Every later area calls these classes: keep their whole interface.

### C4: Small stubs

Targets: the twelve of `areas.md` row C4. Spec: the stub table's rows for them;
`SingleLineTransformationMethod`, `android.transition.AutoTransition` and
`android.view.animation.RotateAnimation` (AOSP's; `TransitionSet`, `Fade` and `Visibility` hold no
upstream lines not in AOSP and may become AOSP's too); Expected: `LocationManager.getAllProviders`,
`Location.distanceBetween`.

### C5: Assets, bitmaps, media, gtk natives

Targets: the ten of `areas.md` row C5. Spec: "Stubs, assets, bitmaps, media, gtk native code"
Build list (the table aside) and its Acceptance; `Bitmap.getDensity`. The process-wide generation
counter goes in `src/shared/bitmap.c` (ours). `libandroid` is gtk-only; `ALooper_*` needs nothing
in the other builds.

### C5a: The Application class

Target: `app/Application.java`, added during the run (`areas.md`, "Upstream files outside the
set"). Spec: `rewrite/C5a.md`. Acceptance: `tools/dine test interpreter --gtk` back to 39/39 (C5
left its rows failing on the icon lookup), the framework `basics` `LifecycleCallbacksTest` rows.

### C6: Parcel, Binder, providers, sync

Targets: the twelve of `areas.md` row C6. Spec: "Content providers, IPC, sync" Build list and its
Acceptance (but the lifecycle callbacks, which are C9's). The sync binding edits `ATLLoadedApp`
(written in C3). `ATLSigHelper` needs Google's release certificate: the interface spec gives
its identity and SHA-256; if no source you may read supplies its bytes, ask the orchestrator and
`atl-clean-dirty` sends them as data.

### C7: View core

Targets: the nine of `areas.md` row C7. Spec: "Views and drawable state" but the `TextView` and
`LayoutParams` items; `View.ROTATION` and `View.setZ`; the "Expected to hold" items of views but
`ImageView`'s and `TextView`'s (and the stub section's view items), with tests. Of that section's
Acceptance: the drawable state of plain views and view groups (selected, activated, hovered,
duplicate parent state), the nested `layout()` scenario and the stub rows; `TextView`'s compound
drawables, the `ListView` selection and the `layout_gravity` scenarios are C8's. The `ui` slot (`slots/ui.h`) is implemented by the gtk,
headless and uikit backends: a slot change lands in all three.

### C8: Widgets

Targets: `TextView`, `Gallery`, `AbsListView`, `ImageView`. Spec: `TextView`'s compound drawables;
`ViewGroup.LayoutParams` without gravity and weight (with the C7 files and every reader of those
fields); `ImageView.getMaxWidth` and `getMaxHeight`; Expected: `ImageView`'s drawable state,
`TextView`'s colours. Acceptance: the compound drawables test, the `ListView` selection test and the
`layout_gravity` scenarios.

### C9: Activity and fragments

Targets: the eight of `areas.md` row C9. Spec: "Fragments" and its Acceptance; `ListActivity`'s
row click; Expected: the lifecycle `Post` and `Pre` callbacks. Trimmed AOSP parts are recorded in
`doc/AOSP.md` and get codes.

### C10: Settings screens

Targets: the eight of `areas.md` row C10. Spec: "Settings screens" and its Acceptance. AOSP's
preference package asks `getSystemService` for `AudioManager.class` and `NotificationManager.class`:
both must resolve (`ContextImpl`, written in C3).
`framework-res.apk` and `com.android.internal`'s `R` and `Manifest` are regenerated with
`-Dregenerate_framework_res=true`; no public `android.R` id moves.

### C11: Accounts

Targets: `AccountManager`, `Account`, `src/slots/system.h`. Spec: "Accounts" and its Acceptance;
`Context.ACCOUNT_SERVICE` in `ContextImpl`. A new store call goes into the `system` slot
(`system.h`, then every backend), or a code says why not.

### C12: Speech

Targets: `speech/tts/TextToSpeech.java`, `src/shared/app.c`. Spec: "Speech" and its Acceptance.
`libspeechd`, `speech-dispatcher` and `espeak-ng` are installed; `libspeechd` is a dependency of
the desktop build only. The iOS speech follows the media slot's session policy. Audible checks go to
C13's list.

### C13: Whole-run checks

Every C1 suite again, against C1; `--update-expectations` per `tests/harness/README.md` with a
reason per entry; `tools/dine --release ios build-atl` and `tools/dine --release ios run`
(its bundle check), then the dev `build-atl` and `ios run` again. Hand checks for the user, sent
through the orchestrator as one list: speech heard on gtk (WSLg) and on the phone; a settings
screen on gtk and on the phone, a checkbox toggled.

### C14: Docs as built

`notes/decisions.md` dine-atl entries (AOSP's fragment stack and preference package, the account
store, speech in the `media` slot, and that upstream ATL through the range the behaviour spec names
is covered by this run); `notes/general-todo.md` codes (`CookieManager` kept, the sync stubs,
trimmed fragment parts, every stub the tasks recorded); `dine-atl/doc/AOSP.md` complete;
`notes/platform-features.md` gets the speech item under `media`, and its README range;
`dine-atl/doc/Build.md` gets `libspeechd`; `notes/steps.md`: this run done, `M7d` next; this file
moves to `notes/done/ATL-clean-18-12-26.md` with the first lines saying it is done.

## Checks

- Per area: the gate above; the audit clean; the dirty side's placement green.
- Whole run: C13.

## Risks

- The suites are a thin oracle for `View`, `Context` and `Activity` on the phone (one app in
  `test apps`): a behaviour lost in a rewrite may show only in apps later.
- An interface kept for compatibility keeps members nobody would design today; removing them is
  later work.
- Eleven serial areas with full suites and phone rows take days.
- A compile error or a debugger listing in a hidden file shows its lines: the guard removes the
  ones it knows by hash; a short line can still get through.
- A command that writes around the Bash filter and then fails gets its output through unredacted;
  only the audit finds such lines, afterwards.
