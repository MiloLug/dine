<!-- SPDX-License-Identifier: MIT -->
# Multi-app support: roadmap

Stages for running several Android apps at once on every backend. It replaces stage :=atl-port::M8e=: of
`notes/atl-port.md`. The design behind it is `design.md`; facts are in the findings files; the
design work's record is `handoff.md`; the sections of done stages are in `notes/done/multi-app.md`.
Decisions and details kept for :=multi-app::MA4=: and :=multi-app::B1=:: `ma4-b1-details.md`.
Defects found on the way get codes in `notes/bug-tracker.md`, other work in
`notes/general-todo.md`, as for every stage. The user approved the design and this
roadmap on 2026-11-02. Each stage starts with its plan (superpowers:writing-plans with the
consilium).

Task markers:
- `[ ]` open;
- `[?]` a decision or a probe answer is needed first;
- `[!]` a blocker;
- `[x]` done.

## Stages

| Stage | Scope | Backends | State |
|---|---|---|---|
| :=multi-app::B1=: | native fault containment (option 1) | one-VM | planned |
| :=multi-app::MA0=: | finish the design, run the probes | all | done 2026-11-02 |
| :=multi-app::MA1=: | registry and install | all | done 2026-11-02 |
| :=multi-app::MA2a=: | app records, no primary app; one app per VM | all | done 2026-11-02 |
| :=multi-app::MA2b=: | several apps in one VM | one-VM, headless | done 2026-11-03 |
| :=multi-app::MA3=: | containment of every app failure but native faults | one-VM | done 2026-12-28 |
| :=multi-app::MA4=: | drop, memory ledger, closing apps when memory runs short | one-VM | planned |
| :=multi-app::MA5=: | saved instance state and memory callbacks | all | partly: activity state over `recreate()` |
| :=multi-app::MA6=: | several tasks and windows per app | all | planned |
| :=multi-app::MA7=: | Binder, `ipc` slot, calls between apps | all | planned |
| :=multi-app::MA8=: | background freeze, running apps list per task | iOS | planned |
| :=multi-app::MA9=: | scenario apps | all | planned |

Order: :=multi-app::MA1=: and :=multi-app::MA2a=: follow :=multi-app::MA0=:, :=multi-app::MA2b=: follows :=multi-app::MA2a=:; :=multi-app::MA3=: and :=multi-app::MA4=: need :=multi-app::MA2b=:; :=multi-app::B1=: needs :=multi-app::MA2a=:
(threads tagged with their app) and :=multi-app::MA4=:'s drop; :=multi-app::MA7=: needs :=multi-app::MA1=: and :=multi-app::MA2b=:; :=multi-app::MA9=: needs everything before
it. :=atl-port::M8a=:'s APK import builds on :=multi-app::MA1=:'s registry. The order against `notes/atl-port.md`'s stages is
`notes/steps.md`.

## B1: native fault containment

A native fault (SIGSEGV, SIGBUS) in code all apps share ends all of Dine on one-VM backends. The
user made it a plan blocker ("SO it is a plan blocker until said otherwise") and lifted it with
option 1: "I think yes, we can lift it with option 1, so let's go with option 1". What stays
Dine-ending under option 1: bugs in Dine's own native code or in ART that fault in `kRunnable` or
corrupt shared memory. The design is `design.md` "Native faults"; facts, costs and the problems
found are in `findings-native-faults.md`.
Read `ma4-b1-details.md` "B1" before planning it.

- `[ ]` List the native code an app thread can reach (JNI natives, libraries behind them), with
  their global state and the locks they take.
- `[ ]` A sigchain handler for SIGSEGV and SIGBUS on one-VM backends. It maps the faulting thread
  to its app (:=multi-app::MA2a=:'s member on ART's `Thread`, `art_thread_embedder_tag`). It contains the fault
  only when the thread is an app's thread in `kNative` with the held-shared-locks counter at zero,
  and re-raises anything else with the default action so iOS still writes its crash report. The
  tag's window to settle here: while a thread detaches, `art_thread_embedder_tag` reads a `Thread`
  already freed (overhaul A2-9).
- `[ ]` Containment: park the thread with async-signal-safe calls on its alternate stack, then end the
  app with a code and report of its own (`src/shared/failure.h`) and drop it (:=multi-app::MA4=:). Root visiting skips a parked thread, so the dropped
  app's class loader can unload (problem 8).
- `[ ]` Raw-address checks on every `Unsafe` and `Memory` address call, reads and writes, with
  their lengths (problems 2, 4): the address must lie in a region of the calling app; a per-thread
  cache of the last region hit.
- `[ ]` Region registration at every point that hands Java a raw address (problem 4).
- `[ ]` Object-plus-offset checks on `Unsafe`'s object calls: the offset inside the object and
  past its header, no primitive write over a reference field (problem 3).
- `[ ]` A failed check ends the app; the build flag `enable-oob-unsafe-recovery` makes it throw
  into the app instead (problem 17, `design.md` "Native faults").
- `[ ]` A malloc zone per app (shared with :=multi-app::MA4=:'s memory ledger; problem 14).
- `[ ]` Per-app state, kept per app in the library's source, for each native library whose global
  state the listing above shows to differ per app; ICU and the font caches stay shared (problem
  15).
- `[ ]` Shared locks taken through a wrapper that counts the ones each thread holds; sqlite's mutex
  layer.
- `[ ]` Faults inside code whose locks Dine can't see: libmalloc's shared zone ends Dine; Apple's
  frameworks and ICU are contained, and a hang of UIKit's thread or another app's main thread
  afterwards ends Dine (problem 5).
- `[ ]` A monitor a parked thread holds: :=multi-app::MA4=:'s rule for a left-over thread (`design.md` "Locks of a
  thread that stays"), checked in ART's contended lock paths (problem 6). To settle: a thread that faulted inside
  the locked code may have left the object half changed, also where the app's own code took the lock.
- `[ ]` `abort()` paths: libmalloc's on the app's own zone contained, on the shared zone ends Dine;
  `std::terminate` and assertions follow the rule for unknown locks (problem 13).
- `[ ]` Linux fault-injection tests on headless-one: a fault in `kNative` on one app's
  thread inside a JNI call leaves the other app running; a fault with a shared lock held ends the
  process; a wild `Unsafe` access is rejected.
- `[?]` Probe, phone: the handler gets SIGSEGV and SIGBUS on the faulting thread, parks it, and the
  other app keeps running; how lldb passes the signal on (problem 12); whether a re-raise keeps the
  iOS crash report (problem 11).
- `[?]` Probe, phone: the cost of the checks on the iPhone 13 (Linux numbers in
  `findings-native-faults.md`).
- Done when: on the phone and on headless-one, a fault injected into one app's JNI call
  ends that app only, and a wild `Unsafe` access from one app doesn't reach another.

## MA4: drop, memory ledger

What builds on :=multi-app::MA3=:: an app's end and the stop of its threads (`design.md` "The end of a run", "The stop").
Read `ma4-b1-details.md` "MA4" before planning it.

- `[ ]` Close, by the user: in the running apps list and in the menu of the app's tile. `onPause` and `onStop` get up to
  3 s, since the app saves its state in them; then the app ends, with its music and services.
  :=atl-port::M8a=: builds a simple one first; here it is reworked (`ma4-b1-details.md` "Close").
- `[x]` A package starts again in the same VM (2026-12-29, `design.md` "A package's next run").
- `[ ]` The crash window gets "Open again".
- `[ ]` What a left-over run keeps from the package's next run: :=bug-tracker::ART-98=:.
- `[ ]` The per-app descriptor ledger (a choke point in libcore's `Os` or in the bionic shim) and
  :=bug-tracker::ART-24=:. The end of an app shuts its descriptors down before the stop: a thread in a blocking
  `read` ignores the stop, so today such an app takes 7 s to end and the thread stays. The ledger closes what the
  app left open.
- `[ ]` A left-over thread (`design.md` "The stop", what stays), in this order: a way out for each known kind; suspended for
  good, with its GC roots skipped so that the app's Java heap goes (shared with :=multi-app::B1=:'s parked threads); discarded without
  unwinding, only when it holds no shared lock and stands in no shared code. Delivery to the app stops before a thread of it is
  suspended. Until then such threads add up: in a test build that stopped no thread, Dine died on the phone while the
  16th failed app ran out of memory and the threads of 15 others still ran (:=MA3::T13=:, cause not looked into).
- `[ ]` A shared lock that a left-over thread holds: the rule in `design.md` "Locks of a thread that stays". Reviewed twice before
  it is built (the user). For a read lock, a semaphore or a tree bin of `ConcurrentHashMap` the lock names no owner: the
  left-over threads' stacks have to be read.
- `[ ]` Lost memory goes to zero, and each cache can be freed at any time (`design.md` "Memory after an app's end"; the parts by
  name and size: :=bug-tracker::ATL-82=:). With one test for each: the same app opened and closed many times doesn't grow after its first
  run; after all caches are freed with no app running, memory is back where it was before the first app.
- `[ ]` An ended app's window goes with it: its `ui_window` (one per app, never freed since :=atl-port::M3=:),
  the records left under it and their UIViews; so does its main loop, whose quit drops accepted
  posts unrun and their refs with them (overhaul A3-8).
- `[ ]` An ended app's entries in the JNI reference tables go. Until then its leaked references stay: about 20 runs
  that leak up to their limit fill the shared table, and that ends Dine.
- `[ ]` The memory ledger: heap per class loader, malloc zone per app with shared caches in a
  shared zone, stacks, descriptors, mappings. The running apps list shows for each app what closing it would give back.
  In the one-process mode only; the per-process builds pay nothing for it.
- `[ ]` Caps per app on the Java heap and descriptors, as native references have one; the heap cap follows
  Android's table (`ma4-b1-details.md` "Limits per app"); `maxMemory` and `getMemoryClass` report it; the app
  over its cap fails. An app's memory in ATL's C belongs under a cap too: :=bug-tracker::ATL-509=:. `-Xmx` from `os_proc_available_memory()`, and the soft `RLIMIT_NOFILE` raised (`design.md` "Memory control").
- `[ ]` Closing by itself when memory runs short, on iOS's memory warning or when an app is opened: first the caches are
  emptied, then the app unused for longest closes, one that plays sound or runs a service after the idle ones, the one on
  screen last. It stays in the running apps list, marked, and a tap opens it fresh. An app that is being opened is refused,
  with a message, only when nothing is left to close. When Dine leaves the front with much memory
  in use, it closes all but the app used last, shortly before iOS suspends it.
- `[ ]` The query whether an app plays sound, for that order: the `media` slot's shared code knows each app's playing tracks,
  voices and MediaPlayers (`src/shared/media_service.c`, `media_player_service.c`).
- `[ ]` A leak report in dev builds: what still holds a dropped app's objects.
- `[ ]` Measure the cost of per-app live-byte counting (`design.md` "Memory control"; a walk by
  class loader sees only instances of the app's own classes, :=multi-app::MA0=:).
- `[ ]` On the phone: the end of an app with a thread in a blocking socket read, through libcore (:=bug-tracker::ART-24=:).
- Done when: on the phone, dropping an app returns its footprint, caches aside (measured), while another app keeps
  running. :=multi-app::MA4=: and :=multi-app::B1=: together slow an app by at most 5 % on the phone (the user):
  measured against the last commit before MA4's first change, built again, both builds in turn
  (`tests/probes/speed/README.md`). The baseline is taken before that change, and `speed.py scroll` is seen once getting worse by a deliberate delay of about 5 % in the row's draw.

## MA5: saved state

- `[x]` `onSaveInstanceState` at every stop (before `onStop` for targets below P), and over
  `recreate()` a Bundle to `onCreate` and `onRestoreInstanceState`, with fragments, loaders and retained
  instances. Built in :=ATL-clean-18-12-26::C9=: (2026-12-22); the Bundle lives in memory only.
- `[ ]` The view hierarchy's state: `View.saveHierarchyState` and `restoreHierarchyState` are empty.
- `[ ]` Bundles held outside the app and on disk (one-VM backends); restore after a drop and after
  iOS ends Dine.
- `[ ]` Linux: the same Bundle files; a clean end (window closed, crash, SIGTERM at logout)
  deletes them, a start that finds them restores (`design.md` "Holes in the static model").
- `[ ]` `onTrimMemory` (`TRIM_MEMORY_UI_HIDDEN`, `TRIM_MEMORY_BACKGROUND`), `onLowMemory`.
  `registerComponentCallbacks` is real (the Application keeps them, :=atl-port::M6b3c=:).
- `[ ]` Configuration changes: recreation with saved state. A night change reaches
  `onConfigurationChanged` of the activities that cover uiMode (:=atl-port::M6b3c=:); the others keep their
  configuration.
- Done when: a test APK's activity state survives a drop and a reload on headless-one,
  and a `kill -9` of its headless process and a restart.

## MA6: tasks and windows

- `[ ]` Task records per app; `FLAG_ACTIVITY_NEW_TASK`, `NEW_DOCUMENT`, `MULTIPLE_TASK`,
  `documentLaunchMode`, `launchMode`, `taskAffinity`.
- `[ ]` A `ui_window` per task: a GtkWindow per task on gtk, a container per task on iOS.
- `[ ]` Insets, exclusion and navigation per window; `atl_nav_*` per task.
- Done when: a test APK opens a second task in a second window on gtk and headless.

## MA7: calls between apps

- `[ ]` Binder within one app: `queryLocalInterface`, `onTransact`, `transact`, `linkToDeath`.
- `[ ]` Parcels with binder handle tables; the `ipc` slot with `inproc` and `unix` backends.
- `[ ]` `inproc`: the target app's binder thread, no call timeout, `DeadObjectException` and
  `binderDied` on drop.
- `[ ]` `unix`: runtime dir, lock files, spawn lock, `SO_PEERCRED` identity, object exports with
  reference counts, loop-slot descriptor watches for poll and glib.
- `[ ]` `getCallingUid`, `getCallingPid`, `getRunningAppProcesses` from the transport.
- `[ ]` `startActivity` and `startActivityForResult` into another package (today an explicit
  start fails to load: :=bug-tracker::ATL-217=:); `bindService`, `unbindService`,
  `onServiceDisconnected`; providers across apps (CursorWindow over shared memory) and URI grants
  between apps (:=general-todo::ATL-223=:); broadcasts across apps (implicit ones only
  to running apps; an explicit one starts its target).
- `[ ]` `ParcelFileDescriptor` in Parcels: descriptors passed with `SCM_RIGHTS` on `unix`.
- `[?]` A service of another package runs in its caller's app, but its `getApplication()` is that
  package's Application, which no host started (no `onCreate`, no providers). Options: that never-started object (today), null, or that
  package's start path (Application, providers, `onCreate`) run once on the caller's main thread
  before the service's `onCreate`, as Android starts a package's Application before its services.
  That Application belongs to the calling app: its device managers and main Looper are that app's.
- `[ ]` A service of another package has one instance per calling app, made with that app's own loader, so two apps that
  bind it don't meet in one object. On Android there is one instance, in the service's own process.
- `[ ]` A bound service app that dies is started again with a backoff for `BIND_AUTO_CREATE`
  clients, which reconnect.
- `[ ]` `unix`: a second launch of a running app forwards its intent to it and exits.
- `[ ]` PendingIntent records as registry rows (owner, intent, flags, a generation) on every
  backend, from :=multi-app::MA1=:; they need `Intent` in Parcels, which ATL lacks.
- `[ ]` `PendingIntent.send` from the registry rows: starts the owner if needed and delivers.
- `[ ]` `PACKAGE_ADDED/REPLACED/REMOVED` to apps in other processes, from :=multi-app::MA1=:; what to watch:
  `design.md` "Linux: the static model".
- `[ ]` An app whose package another app or process replaced or removed ends, from :=multi-app::MA1=:; in one VM
  it does (`ATLInstallerUi.endOld`; what is left there: :=bug-tracker::ATL-169=:).
- `[ ]` The gtk D-Bus intent API kept as the desktop's entry point into the same delivery
  (`design.md`).
- Done when: a client APK binds a service APK and queries its provider on headless-one
  and in two headless processes, with the same results.

## MA8: Dine policy and UI

- `[ ]` Freeze: stop delivery, then `SuspendThreadByPeer` per thread; resume. Delivery includes the
  `device` slot's: a frozen app's sensor queues still get events (each queue keeps its newest 1024
  over all its sensors, about 96 KiB, one drain pending), its sensor streams keep running, and its
  network callbacks queue on its Handlers (the device base item, :=platform-features::1=:). Each app has a delivery
  thread of its own, so one frozen inside a lock of its app holds up no other app. How the freeze meets a thread blocked in an
  `AudioTrack.write`, which polls in `src/shared/media_service.c`, is untested.
- `[ ]` Background freeze about 10 s after an app leaves the screen, unless it asks to run (audio, a
  started or foreground service, a partial `WakeLock`, a running job, a bound client); a thaw for
  calls and delivered events (`design.md` "Freeze and drop").
- `[ ]` Measure a frozen app's footprint (`design.md` "Options considered").
- `[ ]` Frozen apps join :=multi-app::MA4=:'s order of closing: they go first.
- `[ ]` The running apps list with one entry per task, each with its app's state, frozen included
  (`notes/nav-gestures.md` Behaviour).
- `[ ]` iOS background wake-ups (a finished background `URLSession`, a `BGProcessingTask`, a
  notification tap after Dine was killed) load only the owning app's record, without UI; the
  wake-ups themselves are :=atl-port::M8d=: and the downloads, notifications and jobs items of
  `notes/platform-features.md`.
- `[ ]` App lifecycle around iOS background and foreground for every app (:=atl-port::M8b=:'s calls per app).

## MA9: scenario apps

The scenarios of `design.md` with real apps as test material; nothing is built for one of them.

- `[ ]` An app that installs others (F-Droid): install an app and open it in a new window.
- `[ ]` An app that loads what it installed (Mihon or TachiyomiSY): install extensions from a repo and load them in-process. Check which
  loader Mihon picks at our SDK level (:=multi-app::MA1=: tests both orders).
- `[ ]` A service app (microG) started by hand, then an app that needs it: both work (bind, calls, caller checks).
  Starting apps at login or with Dine is :=general-todo::ATL-30=:, not a multi-app
  stage.
- `[ ]` An app that opens a second window of itself through `NEW_DOCUMENT` or `MULTIPLE_TASK`.

## Docs to update

Done 2026-11-02: the notes listed in `findings-hosting.md` "Notes that assume one app per
process" name the multi-app stage that changes each place; :=atl-port::M8a=: now builds on :=multi-app::MA1=:'s registry.
