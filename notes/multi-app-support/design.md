<!-- SPDX-License-Identifier: MIT -->
# Multi-app support: design

The design for running several Android apps at once on every backend, approved by the user on
2026-11-02 after :=multi-app::MA0=:'s probes ("Approve all"). Requirements are the user's (their words are quoted
in `handoff.md`); **decided** marks a choice the user made on its own, "my call" one they approved
with the rest.
Facts come from the findings files (`findings-runtime.md`, `findings-framework.md`,
`findings-hosting.md`, `findings-apps.md`, `findings-native-faults.md`) and the earlier
`multi-head-exec-maybes.md`; iOS constraints are in `notes/meta.md`; stages are in `todo.md`.

## What it is for

- iOS: many Android apps running in parallel inside the one Dine app.
- PC: each app is its own process, but an app can load other apps' code into its process
  (Tachiyomi's extensions) or reach other running apps (one microG serving every app).
- Scenarios:
  1. A market (F-Droid) installs an app; "Open" starts it in a new window.
  2. Tachiyomi installs extensions from its repo and loads them inside itself; no new window.
  3. An app opens a second window of itself (Chrome-style "New window"; Chrome itself can't run,
     `findings-apps.md`).

## Requirements

- No app crashes, hangs or stops another, on any backend.
- Crashes and suspensions are graceful and per app. On PC the app's process dies.
- Under low memory, background apps are frozen and restore their last state when the user returns
  to them, as on Android.
- On backends without separate processes: parking and full control of each app's memory, so any
  app can be dropped on demand as the last resort. Restarting all of Dine is not a last resort.
- On PC, when a service app dies, its clients get disconnected.
- On PC, no running system service unless the alternatives are worse.
- The VM uses threads wherever the platform allows.
- Works on all backends: iOS uikit, Linux gtk, Linux headless.
- Apps see SDK level 29, but the layer may follow a later Android version's behaviour where that
  is easier or saner (decided; the user: "We don't aim to fully follow sdk 21 - we could use
  features from later sdk if they are easier or more sane").
- All Android data of one install lives under one prefix, as in Wine
  ([Prefix](#prefix-decided)).

## Platform mechanisms (decided)

Each backend uses the real mechanism its OS has for a system feature (alarms, background work,
start at boot, notifications, on-demand start): an iOS alarm where iOS has one, systemd or D-Bus
where Linux has a standard one. Where the OS has none, the feature is off and nothing breaks.
A separate Linux service for what systemd and D-Bus lack is optional, planned on its own at the
lowest priority (:=general-todo::ATL-29=:). The per-feature mappings are
`notes/platform-features.md` and `notes/background-tasks.md`.

Starting apps at login or when Dine starts, and enabling or stopping them as services, is service
management: a separate proposal, `notes/service-management/proposal.md`
(:=general-todo::ATL-30=:). In the multi-app stages an app starts when it is opened or
called. The user: "this autostart and all will be completely separate from multi-apps changes. On
the multi-app stage "done" for services is when you can manually start microG and start an app
that requires it, and they will work".

## Two platform shapes

| | One-VM backends | Process-per-app backends |
|---|---|---|
| Backends | iOS (uikit); headless-one | headless; gtk today (:=general-todo::ATL-479=: adds one-process) |
| An app is | an app record inside the shared VM | an OS process with its own VM |
| An app fails | the layer contains it ([Containment](#containment)) | its process dies |
| Low memory | Dine empties its caches, then closes apps ([Freeze and drop](#freeze-and-drop-one-vm)) | the desktop's job, no freezing |
| Reaching another app | `ipc` slot, `inproc` backend | `ipc` slot, `unix` backend |
| Starting another app | load it into the VM | exec `android-translation-layer` |

The shape is dine-atl's build option `process_mode`, a property of the `host` backend: cli supports
both modes, embedded one-process, gtk per-process today (:=general-todo::ATL-479=: adds
one-process). No code asks for iOS where it means the mode. headless-one,
the cli host's one-process build, runs several apps in one VM on Linux, so that model is graded in the
fast loop (CLAUDE.md: Linux is the reference for the iOS port).

## App record (one-VM)

Every app has a record: `ATLLoadedApp` in Java and its C half, `struct atl_app` (`src/shared/app.h`
in dine-atl), which the host makes and keeps for the process's life and passes as the app's handle.
The record's `ThreadGroup` carries an opaque tag, the C struct (libcore's `ThreadGroup.embedderTag`,
which subgroups inherit). ART copies a thread's tag into a member of its C++ `Thread` when the
thread starts or attaches, from the group it starts in or attaches to; a signal handler can read the member (`art_embedder.h`:
`art_thread_embedder_tag`, `art_join_thread_group`, `art_set_default_attach_group`).
With several apps in the process, a thread that an app makes in a group without a tag (`getParent()` of its own is public)
still belongs to its creator's app, so the end of the app reaches it (`Thread.runGroup`).

What ends is one run of an app, not its package: a run has its own `ATLLoadedApp`, `ThreadGroup`, `struct atl_app` and
`CleanupDomain`, and the struct's address names the run in ART's thread list and reference tables. A package can run any number of times
([A package's next run](#a-packages-next-run)).
- A thread joins the group of the thread that constructs it (Java's rule). A pool's worker takes the
  group of the thread that creates it, so pools of shared code are each app's own (`java.lang.ref.PerApp`: ForkJoin's
  common pool, `CompletableFuture`'s delayer, the default channel group, okhttp's connection pools, okio's
  timeouts), as AsyncTask's executors are behind the static `THREAD_POOL_EXECUTOR` and `SERIAL_EXECUTOR`.
- The host thread that runs the app joins the record's group before the main Looper exists.
- Native threads that attach through JNI without a group: with one app per process
  the host makes its app's group the default for them (decided; the user: "Host's app on PC"); in the
  one-process mode they belong to no app. ATL's own attaching code names
  its app's group.
- ART's daemons (finalizer, reference queue, watchdog, heap task) start before any app and belong
  to none; they run no app code. Each app has a cleanup thread in its group that runs the
  finalizers and `Cleaner`s of its objects, on every backend (decided; the user: "we need to run
  all app-related threads with that app's tag"), so they see their app and a slow one holds up
  only its app. An object belongs to the app of its class's loader when that is an app's, else to
  the app of the thread that made it. The thread starts with the app's first object to clean and
  exits when idle; `System.runFinalization` waits for the caller's app's thread.
- Each app has its own Android main thread, whose platform loop is its own loop slot instance
  (one per process on gtk, which runs one app).

Everything that holds app state lives in the record:
- ATL Java: the Application, data dir, PackageManager, providers, dynamic receivers, shared
  preferences, main Looper, a copy of the
  display's `Configuration`, `LayoutInflater`'s constructors (keyed by full class name), job
  scheduler state, shown dialogs, the keyboard and input state, location listeners.
- ATL C: the window, the activity stack and its focus, insets and gesture exclusion, the APK class
  path and data dir, the embedding host's listener.
- libcore: default `Locale` and `TimeZone`, the uncaught handler, system properties (each app starts with a copy; its
  `java.io.tmpdir` is its cache directory), exit hooks, `CookieHandler`, `ProxySelector`,
  `ResponseCache`, `Authenticator`, the SSL and HttpURLConnection defaults, `NetworkSecurityPolicy`,
  Security providers, the URL and socket factories, connection pools. A static of shared code that is one value carries
  `@AppStatic`, a table is a `PerApp`; with one app per process both are the VM's own field (`notes/art-findings.md`).
- ART: the native library table, keyed by (path, loader). On Apple every library's handle is the
  app's image, where `dlsym` finds every linked `Java_*` symbol, so a library resolves only the
  names of its own archive, listed at build time. Target SDK, package name and data directory are the run's
  (`art_set_app_info`); a per-process build sets none of them (:=bug-tracker::ART-72=:).

The screen's density is the VM's; each app's window has its own size and night (`struct atl_app`,
`atl_nav_set_window_size`, `atl_nav_set_night`, :=atl-port::M6b3c=:), and a window per task comes with :=multi-app::MA6=:.
`DisplayMetrics.DENSITY_DEVICE` is the device's.

No primary app, on every backend (decided; the user: "it hast to stop assuming we have any kind of
primary app. These functions are app-runtime-timed, they are not some global magic, like
.primary_app"):
- Code reaches its app through the object it acts on: a Context (`get_atl_loaded_app()`), an
  Activity, View, Dialog or Window (their natives find the record through the Context), a
  `ui_window` or `ui_view` (records backend), a callback's user data.
- Android's static APIs with no Context (`ActivityThread.currentApplication()`,
  `currentPackageName()`, `AppGlobals.getInitialApplication()`, `Looper.getMainLooper()`,
  `Process.myUid()`, `Environment`'s directories) return the app of the calling thread's record.
  On a thread of no app (ART's daemons, a native thread attached without a group on iOS),
  `currentApplication`, `currentPackageName` and `getMainLooper` answer null and `myUid` -1;
  `Environment`'s directories, a new `AsyncTask`, `SoundPool`'s load without a Context,
  `AndroidKeyStore`, `CookieManager.getInstance` and `PendingIntent.send` without a Context throw
  `IllegalStateException`.
- `getApplicationContext()` returns the Context's own app's Application, null for a package context
  of an app that isn't running, as Android (decided).
- A package context lives in its creator's process (`Context.atl_process_app`): its main Looper,
  windows, dialogs, keyboard, input state, providers and broadcast receivers are the creator's
  app's, and the contexts, services and activities it makes live there too; its files,
  preferences, class loader and resources are its own package's.
- The hosts keep the handles of the apps they run; ATL's framework code never reads a host's
  handle. The gtk host runs one app per process: its D-Bus actions, back button and libc path
  rewrite, and the gtk ui backend (`host_app` in `gtk_ui.h`: `ui_window_app`, `ui_view_app`, the
  gtk agent, input's posted CANCEL), read that one handle.
- A gtk process runs one record, and that record is no more primary than any other; the cli host's
  one-process build runs one record per `-l` or `--instrument` group.

Shared state that stays shared: interned strings, class metadata of boot classes, the display configuration
new apps copy (`Context.sys_config`), the records text-measure cache (:=atl-port::M6b1=:, `records/ui.c`: a result
depends only on its key, which holds every measure input).

## Containment

Built, but for native faults. One-VM backends; on process-per-app backends each row ends the process, except that nothing watches
for a hang there. Each kind of failure has a code (`src/shared/failure.h`), shown in the window and the report. A code never
changes its meaning.

| Failure | Code | Handling |
|---|---|---|
| uncaught exception | A01, A02 out of memory | the app's own handler decides, as on Android; without one the app ends |
| the app's own crash handler ends the app | A03 | the app ends; a window only in dev builds (the user) |
| `System.exit`, `Runtime.halt`, `Process.killProcess` | none | the calling app ends; a thread of no app gets an `IllegalStateException` |
| wrong JNI use that ART finds | A04 | the app of the failing thread ends; three more still end Dine (:=bug-tracker::ART-95=:) |
| more live global or weak JNI references than an app may have | A05 | the app ends, before the table that all share is full |
| a finalizer over its limit | A06 | the app ends; each app's cleanup thread has a watchdog |
| an app on screen that doesn't answer an input | A07 | "isn't responding", with Wait and Close; the code is for Close |
| a start that doesn't finish | A08 | the same |
| an uncaught exception because the app's native code is missing or can't run here | A09 | the app ends, and the window says why |
| a package that can't be loaded | A10 | the app doesn't start |
| its last run doesn't finish ending | A11 | the app doesn't start |
| the whole VM stands still | D01 | Dine's own window, without Java: Quit Dine or Wait |
| an exception on a thread of no app | D02 | reported, the apps go on; when a thread that every app needs is lost for good, Dine ends |
| the VM can't be made | D03 | Dine says that it can't run apps |
| SIGSEGV or SIGBUS in native code, `abort()` | none | ends Dine today; :=multi-app::B1=: ends the app when it can be contained ([Native faults](#native-faults-one-vm-decided)) |
| ART invariant FATAL that app code can't reach (an ART bug) | none | ends Dine |

- A failure has a report in the prefix's `reports/`, and Dine a window "<App> has stopped" with Details and Copy. A failed app
  stays among Dine's running apps as stopped, one that ended by itself leaves them (the user); the list that shows them is :=atl-port::M8a=:'s.
- `WindowPolicy.shows` in Dine is the one place that decides which event shows a window. Out of memory shows one only when the app
  is in front (the user: "if it's oom crashed, then don't disrupt the current one").
- An app is never called hung in the background, while a debugger is attached, or while it waits for a person's answer to a
  question of iOS.
- The gtk build shows the crash window from a process of its own, since the app's process ends.

Limits, each with its reason and whose choice it is:

| Limit | Value | Reason | Chosen by |
|---|---|---|---|
| answer to an input | 10 s | twice Android's 5 s, since app code is interpreted, which the longest answer seen on the phone, 94 ms, doesn't bear out: 5 s later (:=bug-tracker::ATL-536=:) | MA3's session and its orchestrator; 5 s: the user |
| start | 30 s | a first start may unpack and migrate data; the longest seen on the phone is 0.89 s | :=MA3::T20=: |
| the window of a stuck VM: until Dine quits without an answer, and until it opens again after Wait | 30 s | as long as a start: both mean that nothing at all happens | :=MA3::T20=:; that Dine quits, the user |
| finalizer | 10 s | Android's | Android |
| exit hooks | 5 s | a hook that hangs mustn't keep an app that the user sees as closed | the user |
| live JNI references per app and kind | 51,200 | Android's limit for a process | the user: "as Android" |
| reports kept | 20 | enough to look back, and bounded | the user |

Present limits:
- An app that answers each of several waiting inputs just under the limit is never asked about (:=bug-tracker::ATL-502=:, no owner).
- An app ends when its last activity finishes, also with a service running (:=bug-tracker::ATL-487=:, :=multi-app::MA8=:).
- An `OutOfMemoryError` or a JNI error in the initializer of a shared class breaks that class for every app until Dine quits
  (:=bug-tracker::ART-85=:, :=bug-tracker::ART-77=:, :=multi-app::MA4=:).

### The end of a run

`src/shared/app_end.c` in dine-atl. The first cause of an end counts: finished, exited, failed, closed from outside. A thread of its own does the rest,
so a slow end holds up no other app:

1. The host hears that the app ends, and its window closes at once. For a failure the report is written, then the host hears of it.
2. After `System.exit` the app's exit hooks run on a thread of the app. A crash, `halt` and `killProcess` run none, as on Android.
3. The stop (below). Beside it the app's services in C and its pools close.
4. When its threads are gone, or after 7 s, ATL's shared Java parts forget the app.
5. The host hears that the app has ended, with its status and failure.
6. Once no thread is left, the run is let go: its finalizers run on a thread of no app and run none of the app's code, and its thread group is
   destroyed. With a left-over thread that waits until the thread ends.

### The stop

`art_stop_app` (`art_embedder.h`, `art/runtime/app_stop.h` in dine-art) ends the threads of one run. Only with `-Xone-process`, and only interpreted
code: the JIT stays off in a process with several apps.

- **The app's own code is popped.** The thread's frames of app code end at the next call, backward branch, monitor or `throw`,
  without their `catch` and `finally`, and release their monitors. So the app can't catch the stop, and none of its code runs
  once its run has ended, but for the two waits below.
- **Shared code finishes its own cleanup.** In the first second a wait in shared code only gets an ordinary interruption, since that is what
  the code is written for. After that an interruption is a `ThreadDeath`.
- **A block on a shared object ends first.** While an app frame holds the monitor of an object that other apps can reach, the thread runs on, for at
  most 5 s (the user: the exception waits for the end of the block). A thread that ends its own run, by a crash or an exit, doesn't wait: on Android its code
  doesn't go on either.
- **A shared class's initializer always ends first**, without a deadline, since a failed one breaks the class for every app.
- **Waits in `lock()` of `java.util.concurrent`** leave at once when the app's own code called them. In shared code they go on until the
  lock comes, its owner has ended, or, after the 5 s, a deadlock is found: then one thread of it leaves.
- **Its waits that take no interruption and have no owner** (such as `awaitUninterruptibly`, `CompletableFuture.join`, `Phaser`, `StampedLock`)
  leave after the 5 s, whoever called them.
- ART repeats the kicks (interrupt, unpark, notify) every 100 ms, from 7 s on once a second.

| Limit | Value | Reason | Chosen by |
|---|---|---|---|
| a block on a shared object | 5 s | as long as the exit hooks get; not measured | :=MA3::T5=: |
| ordinary interruptions first | 1 s | time for shared code's own cleanup; not measured | :=MA3::T5=: |
| a thread is called left over | 7 s | 2 s after the deadline, since some waits may leave only then | :=MA3::T5=: |
| pause of other apps beside a stop, wanted | 10 ms | less than a frame at 60 Hz, so nobody sees it. A goal for the measurement, not in the code; measured: `findings-runtime.md` | the run's orchestrator |

Threads that can stay after the stop, a present limit until :=multi-app::MA4=::
- one in a native call that doesn't return, such as a blocking socket read;
- one in a loop of shared code that never waits, or in a shared initializer that never ends;
- one in shared code that waits for a lock whose owner lives, or in a deadlock that ART can't see (through a read lock, a
  semaphore, a class's initializer);
- one whose condition takes its lock back in shared code: it waits for the lock whatever happens to the owner.

Such a thread is logged by name and keeps the locks and the app's memory. When it holds something shared, another app that needs it waits for good.
A thread that an app's native code attached without a group belongs to no run: it goes on, uncounted and unnamed, until :=multi-app::B1=:
(:=bug-tracker::ART-96=:).
What the stop itself can get wrong is listed at `art_stop_app` in `art_embedder.h`; :=multi-app::MA4=: owns that list too.

### Locks of a thread that stays

Decided, not built; :=multi-app::MA4=: builds it for left-over threads, :=multi-app::B1=: uses it for parked ones.
- The app's own code took the lock: Dine releases it by force. Only that app's data can be half changed, and the app is gone.
- Shared code took it: its data may be half changed and every other app would go on with it, so nothing is released. Dine
  quits, and only when a thread of another app really blocks on the lock.
- The same holds for a thread stuck in a shared class's initializer: Dine quits when another app blocks on that class.
- Later: a way for an object to undo a half-done change (:=general-todo::ART-25=:).

The user: "for now option 1. I guess we can build 25 once we replace jdk with something more open-licensed".

### A package's next run

Two runs of a package never go on at once, since both would write the same data.
- A start claims its package (`ATLLoadedAppManager.claim`) before anything of it is installed or loaded. It is refused while the package runs. While the
  last run is ending it waits until that is over: the host has heard its `ended`, and what isn't left over is let go of (`atl_app.over`).
- The wait lasts at most the sum of the end's own limits and 3 s, 20 s in all. Then the start fails with A11. It ends at once when the new run
  itself is closed. The time in which the process is suspended doesn't count, and the watch for hangs counts from the end of the wait.
- An ended run closes no file: the stop takes its frames without their `finally`, and the app's own finalizers no longer run. So the next start of the package makes one collection and waits up
  to 3 s for the ended runs' finalizers (`CleanupWorker.awaitCleaned`). That closes databases with an open transaction, file locks and bound ports, as the
  end of an Android process does.
- The new run gets a `Package` and `ApplicationInfo` of its own, since apps get those without a copy.
- A left-over thread doesn't hold up the next run. Present limit: what its run had open stays open while it is there
  (:=bug-tracker::ART-98=:).

### Memory after an app's end

The user's terms:
- **Lost**: allocated, never freed, and nobody uses or owns it once the run is over. The goal is zero; :=multi-app::MA4=: brings it there.
- **Kept**: a cache or a record that something still owns and uses again. It may stay, since it makes the next start faster, but it must be
  possible to free each at any time. That isn't so yet.

The parts of both kinds with their sizes: :=bug-tracker::ATL-82=:. Statics of shared code that can hold an ended app in unusual cases: :=bug-tracker::ATL-503=:.
Measured with `tests/probes/memory/`.

## Native faults (one-VM, decided)

The user's choice is option 1 of :=multi-app::B1=:, tiered containment.
Threads don't isolate memory, so only some faults can be contained; the facts and the problems are
in `findings-native-faults.md`.
- A handler for SIGSEGV and SIGBUS, registered through sigchain, maps the faulting thread to its
  app. It contains the fault when the thread is an app's thread in `kNative` (a normal JNI native,
  which has released the mutator lock) and holds no shared lock. The thread is parked for good and
  the app is dropped; GC and the other apps go on.
- Every other fault ends Dine: a thread in `kRunnable` (ART's code, `@FastNative` natives), a
  thread that holds a shared lock, a thread that belongs to no app.
- Hardening, so app code can't cause the faults that end Dine:
  - checks on every `Unsafe` and `Memory` raw-address call, reads and writes: the address must lie
    in a region of the calling app;
  - checks on `Unsafe`'s object-plus-offset calls: the offset stays inside the object, and no
    primitive write lands on a reference field;
  - a malloc zone per app;
  - per-app state for the native libraries whose global state :=multi-app::B1=:'s listing shows to differ per
    app, kept per app in their source, not by library copies (my call); ICU and the font caches
    stay one shared instance;
  - shared locks taken through a wrapper that counts the ones each thread holds.
- A failed check ends the app (decided). The build flag `enable-oob-unsafe-recovery`, separate
  from dev and release builds (the user: "a separate flag, not dev vs release"), makes it throw into
  the app instead, to test apps. Proposed: `java.lang.InternalError` naming the address, as HotSpot
  throws for a faulting `Unsafe` access (from memory).
- Faults in code whose locks Dine can't see (decided): on libmalloc's shared zone they end Dine,
  since the shared heap may be corrupt. In Apple's frameworks or ICU on an app's thread they are
  contained; if UIKit's thread or another app's main thread then hangs, Dine ends.
- `abort()` (decided): libmalloc's abort on the app's own zone is contained (the app and its zone
  go); on the shared zone it ends Dine. `std::terminate` and assertions in sqlite or ICU follow
  the rule above. ART's `LOG(FATAL)` follows [Containment](#containment).
- A Java monitor the parked thread holds: the rule of [Locks of a thread that stays](#locks-of-a-thread-that-stays).
  The check sits in ART's contended lock paths, which know the owner (`Monitor::Lock`'s `owner_`, the thin-lock owner in
  `Monitor::MonitorEnter`).
- What stays Dine-ending: bugs in Dine's own native code or in ART that fault in `kRunnable` or
  corrupt shared memory. The user accepted this as the bar for lifting :=multi-app::B1=:.
- Measured on Linux, the checks add under 0.1% to an interpreted `Unsafe` call when the address
  hits the per-thread region cache and about 7% on a miss; under 1% for a whole app (estimate).

## Freeze and drop (one-VM)

Not built. The drop is :=multi-app::MA4=:'s, the freeze :=multi-app::MA8=:'s.

- Freeze: Dine stops delivering input, messages and callbacks to the app, lets its threads go idle,
  then suspends them with `SuspendThreadByPeer`. Memory stays.
- Drop: the app's activities have saved their state; frozen threads resume; every socket and file in the app's descriptor
  ledger is shut down, so that threads in blocking reads come back; then the app ends as any run does ([The end of a run](#the-end-of-a-run)):
  its threads stop, its windows close, and the GC unloads the class loader and frees the app's dex files.
- A thread still running after the deadline is suspended for good and its GC roots skipped, so the app's Java heap goes, and of
  its native resources what the thread can't reach any more. Then the thread itself is discarded without unwinding (siglongjmp
  to its entry trampoline, detach), which frees its stack: not tried yet, and only for a thread that holds no shared lock and
  stands in no shared code. What is left after that is a limit, listed by kind and size. Mach
  `thread_terminate` isn't an option: it fails on iOS pthreads (:=multi-app::MA0=:).
- The descriptor ledger and :=bug-tracker::ART-24=: are on drop's critical path: idle
  apps wait in blocking socket reads (OkHttp). Whether closing the socket wakes one on Apple is
  unchecked through libcore; the kernel wakes the read on `close()` or `shutdown()` (:=multi-app::MA0=:'s phone probe).
- Restore: a frozen app resumes its threads, then `onRestart`/`onResume`. A dropped app is loaded
  again and its activities recreated from their saved Bundles.
- Saved state: `onSaveInstanceState` at `onStop`; the Bundle is held outside the app (as
  system_server holds it) and written to disk, so it also survives iOS ending Dine.
- Background freeze (decided): an app freezes about 10 s after it leaves the screen, as Android 14
  freezes cached apps, unless it asks to run in the background. The user: "if an app explicitly
  asks for background - allow it". What counts as asking: audio playing, a started or
  foreground service, a held partial `WakeLock`, a running job, a client bound from a running app.
  A call or a delivered event (alarm, broadcast, notification action) thaws the app while it is
  handled.
- Memory pressure (decided): Dine empties its caches first, then drops apps: frozen ones first, least recently used first, then apps that
  asked to run; the app on screen last. No per-app heap measuring decides the order (Android
  doesn't either). :=multi-app::MA4=: builds this without the freeze: idle apps take the place of frozen ones.

## Memory control (one-VM)

Every resource an app holds is owned by its record and counted, so Dine sees each app's footprint,
picks what to drop, and checks that a drop freed it:
- Java heap: live bytes counted per app in ART's allocation and sweep paths, so an app over its
  cap gets an `OutOfMemoryError` on its own allocation, as on Android (my call). A heap walk by
  class loader was the fallback if the counting proved too costly, and serves the leak
  report; per-app allocation spaces are a later option. :=multi-app::MA0=:: such a walk sees only instances of
  the app's own classes, 2 KB of a 46 MB test app (`findings-runtime.md` "Memory"), so it can't
  stand in for the counting: per-app live bytes come from the counting only, and the walk serves
  only the leak report;
- native allocations on the app's threads: a malloc zone per app. Shared native caches (ICU, fonts)
  must allocate from a shared zone, or destroying the app's zone frees memory other apps use;
- threads and stacks, file descriptors, memory mappings, windows and surfaces.

Caps per app (decided; the user: "your proposal is good"): the Java heap, the JNI global table
and the descriptor table are shared, so each gets a cap per app, and the app over its cap is the
one that fails. Native references have theirs; the others are :=multi-app::MA4=:'s. `Runtime.maxMemory` and `getMemoryClass` report the app's heap cap, since apps size
their caches from them. When a shared total runs out with no app over its cap, Dine drops apps in
the order of [Freeze and drop](#freeze-and-drop-one-vm) before anyone fails. Needs the live
heap per app (a probe).

No fixed number of live apps (decided; the user: "I think it should be dynamic... Like allocation
dependant?"): apps stay loaded while memory allows, and the drop order frees memory when it runs
short. An app's heap cap is set when the app starts, from the memory available then, and stays
fixed for its life, since apps read `maxMemory` and `getMemoryClass` once to size their caches (my
call). The caps may add up to more than `-Xmx`, since the drop order handles a full shared heap.

Shared limits raised (the user: "can't we also increase global cap?"):
- JNI globals: built. With several apps in the process the global and the weak global table hold 1,048,576 entries each
  (`kSharedReferencesMax` in `dine-art/art/runtime/jni/java_vm_ext.cc`), and each app may have 51,200 live ones of a kind. The
  tables are mapped whole at start and cost only the pages they touch. Present limit: an ended app's leaked entries stay, so
  about 20 runs that leak up to their limit fill a table, and that ends Dine (:=multi-app::MA4=:).
- Descriptors: Dine raises the soft `RLIMIT_NOFILE` to the hard limit at start; nothing raises it
  today. iOS 27 (:=multi-app::MA0=:): soft 2560, hard unlimited, `kern.maxfilesperproc` 10240, and raising the
  soft limit to 10240 works.
- Java heap: `-Xmx` sized from `os_proc_available_memory()` instead of ART's 256 MB default. The
  real ceiling is Dine's iOS memory limit: past it iOS kills all of Dine, with no
  `OutOfMemoryError`. The `com.apple.developer.kernel.increased-memory-limit` entitlement raises
  that limit (iOS knowledge); with a free account it didn't (:=multi-app::MA0=:: 2097 MB on the iPhone 13 with and
  without it). A larger footprint also gets Dine killed sooner while it is in the background.

## Calls between apps (all backends)

- No Java object crosses from one app to another. A call into another app is a Parcel run on the
  target app's own binder thread, with no timeout (see "No timeout on sync calls" below); a
  dropped or dead target fails it with `DeadObjectException`. A hung or dropped target can't take
  the caller with it, and nothing outside an app keeps it alive.
- Within one app, a Binder stays a local object (`queryLocalInterface`, `onTransact`), as on
  Android.
- Binder objects inside a Parcel travel as handles; each side keeps a handle table.
- Identity: every call carries the caller's package and virtual uid; `Binder.getCallingUid` and
  `getCallingPid` return them. A package's uid is assigned at install and kept in the registry.
- No package gets special treatment; the user: "no special treatment for microG (system flags or
  whatever)". microG's clients accept a target with a Google or microG signature
  (`findings-apps.md`), so no system flag is needed. Signature spoofing (decided; the user chose
  "B"): an app that requests `android.permission.FAKE_PACKAGE_SIGNATURE` is reported with the
  signature its `<application>` meta-data `fake-signature` declares (hex), in place of upstream
  ATL's list of GMS package names. The install confirmation shows the request, and the permission is
  granted only if the user accepts it there.
- `ATLGStub` (decided, the user took the lean): ATL's fake `com.google.android.gms`, `gsf` and
  `vending` (`FLAG_SYSTEM`, Google's signatures, a `ProviderInstaller` and a Maps creator) become
  preinstalled packages in the registry, as a phone ships Play Services; installing microG
  replaces them. Apps that start without microG today keep starting. Caller checks get real per-call
  identity.

## Registry (all backends)

- One SQLite database, `registry.sqlite` in the prefix, in WAL mode (many readers, one writer)
  with `synchronous=FULL`, so a commit is on disk before the APK it replaced is deleted. A row per
  package keyed by its package name holds the install settings (uid, version, the stored APKs'
  prefix-relative paths, whether the user granted a fake signature, installer, install times) and
  the parsed manifest as bytes: components, intent filters, provider authorities, metadata,
  features, signatures. Index tables (component actions, provider authorities) answer lookups
  without decoding. A row written in an older format is parsed again from its APK when read. Label
  and icon columns come with :=atl-port::M8a=:, the launcher being their reader.
- Each package's APKs are kept in `apps/<pkg>/<versionCode>-<serial>/`: ART and the `AssetManager`
  read them at every start, and apps read them through `sourceDir`. A start looks the row up by
  package and opens the stored APKs in place.
- Install runs once per package version and has one writer in the code, every caller's: any app's
  `PackageInstaller` session, `ACTION_INSTALL_PACKAGE`, the CLI's `--install`, and a run by APK
  path, which installs the APK unless a row holds those exact bytes. Every app's `PackageManager`
  reads from it: `getInstalledPackages` with flags, `getPackageArchiveInfo`, intent resolution
  across packages, `getLaunchIntentForPackage`, `getPackagesForUid`; no visibility gate.
- Runtime permission answers (:=atl-port::M7c=:) are a second kind of write, through `ATLInstaller` too: the
  `permissions` table, a row per package and permission with its flags (AOSP's `USER_SET` and
  `USER_FIXED`, and ATL's grant), stored when an app's user answers the question
  (`setPermissionFlags`) and read through `ATLPermissions`. Uninstall and installing a package that
  has no row delete the package's rows, in the install's transaction; a replace keeps them.
  Temporary (:=general-todo::DINE-18=:): a `permissions-reset` file in the prefix,
  left by Dine's launcher, makes the next read of stored answers delete every package's rows
  (`resetPermissions`) and then the file.
- Accounts (:=ATL-clean-18-12-26::C11=:) are a third kind of write, through `ATLAccountStore`: the tables `accounts`,
  `account_data`, `account_tokens` and `account_visibility`, with passwords and tokens in plain text
  (:=general-todo::ATL-343=:). An uninstall deletes the package's rows in its own transaction.
- The stored APK is the installed file, byte for byte. dex2oat at install:
  :=general-todo::ART-27=:.
- Data dirs are keyed by package, which aligns the three identities of an app on Linux; a gtk run
  by `--package` takes the package as its app id.
- On iOS the prefix, with the database, is `Application Support/dine`; Dine's launcher reads the
  same rows instead of its own `apps` table (:=atl-port::M8a=:).
- An APK without a launcher activity installs (extensions); :=atl-port::M8a=:'s rule that rejects it goes.

## Prefix (decided)

The user's words: "we need a prefix for all of the android data, like wine does, so we don't
spread it all over the host and can make it simpler in iOS too". The registry, the installed APKs,
every app's data, caches and shared storage live under it.
- Layout (decided): `notes/filesystem/proposal.md` "Layout" (`~/.dine` or `$DINE_PREFIX` on
  Linux, Application Support and Documents on iOS), with Android's paths mapped onto it; it replaces
  this design's earlier layout (the user, 2026-11-02).
- Sockets and locks: in a runtime dir named after the prefix's device and inode, as
  wineserver names its socket dir, under `$XDG_RUNTIME_DIR`, else `/tmp`; a socket can't live on
  every filesystem a prefix may sit on.
- iOS: private data can't stay in Caches, which iOS may purge (`findings-hosting.md`).
- Shared storage (decided): one per prefix that every app sees, as Android's `/sdcard`; today each
  app's external storage is a folder in its own data dir. On iOS only the shared storage is visible
  to the host (the Files app, other iOS apps); app data stays private. The user: "only shared seen
  to host (at least on iOS, on linux of course I can go the dine's root and list all files)".

## Linux: the static model

No Dine service runs. The fixed places are the registry above and the prefix's runtime dir:
- A running app listens on `<runtime dir>/<pkg>.sock` and holds `<pkg>.lock` for its whole
  life. The kernel releases the lock when the process dies, so a dead app leaves no stale entry.
- To reach app X: connect to `X.sock`; if X's lock is free, exec `android-translation-layer
  --package X` under a spawn lock, then connect. `startActivity` (and its result), `bindService`,
  provider calls and explicit broadcasts go over that connection as Parcels. A binder passed inside
  a Parcel travels as (owner package, object id); the receiver connects to the owner directly. The
  socket closing is `onServiceDisconnected` and `binderDied`.
- Identity: the peer pid from `SO_PEERCRED`, checked against the holder of `<pkg>.lock` (`F_GETLK`
  reports the holder's pid). All apps run as one OS user, so this guards against bugs, not a
  malicious app. POSIX locks drop when the process closes any descriptor of the lock file: one owner
  per lock file in each process.
- Package events: each running app watches the registry with inotify and delivers
  `PACKAGE_ADDED/REMOVED` to its own receivers. Commits land in `registry.sqlite-wal` until a
  checkpoint, so the watch is on the WAL file or a file touched after each commit. Implicit
  broadcasts go to every live socket; apps that aren't running get only explicit ones, by being
  started (decided for every backend, as Android 8 and later do: "starting all apps on some event
  is not a good idea, especially on desktop").
- Desktop: a `.desktop` entry runs `android-translation-layer --package <pkg>`; a second launch
  connects to the running app instead of booting a second VM.
- Costs against a server: nothing runs while no app runs, so alarms and jobs of a closed app need
  the OS scheduler (systemd user timers) or wait; closed apps miss implicit broadcasts; every app
  exports reference-counted objects for binders passed through Parcels (the biggest unknown).

### Holes in the static model (2026-11-01)

The user answered "ok" to lifetime, start race, activities across apps and binders, and "Yes" to
saved state, which are **decided**; the rest was approved with the design on 2026-11-02.
- Lifetime (decided): closing the window ends the process today (`atl_exit`), the cli build ends
  with its last activity, and an app without a launcher activity exits (`findings-hosting.md`). A
  process started for `bindService` (microG) has no activity. A process lives while it has an
  activity, a started or foreground service, or a bound client, and exits after a short idle grace
  period.
- Saved state across process death (decided): the one-VM code that writes each activity's Bundle
  to a file runs on Linux too. A clean end (the window closed, a crash, SIGTERM at logout) deletes
  the file; a start that finds it restores from it, so an app killed from outside (the OOM killer,
  systemd-oomd) reopens where it was. The gtk build runs the restore path iOS depends on.
- Start race (decided): two clients, or a client and a desktop launch, can both find X's lock free
  and exec X. X takes `X.lock` before it listens; a second X that finds the lock held forwards its
  intent to the first and exits. The spawn lock only saves the double exec. A client that finds the
  lock held but no socket yet retries until a deadline.
- Lock kind: POSIX locks drop on any close of the file; OFD locks (`F_OFD_SETLK`) don't, but
  `F_OFD_GETLK` reports no pid. Lean: an OFD lock for liveness, the holder's pid written into the
  lock file for the `SO_PEERCRED` check.
- Runtime dir: it follows the prefix ([Prefix](#prefix-decided)), so a test run with a temporary
  prefix doesn't reach the user's running apps. A unix socket path holds at most 108 bytes: a short
  hash of the package as the socket name when the path is too long.
- State that system_server keeps across process death: a PendingIntent (a notification, a callback
  held by microG) must fire after its owner exits. Lean: such records are rows in the registry
  database (owner, intent, flags, a generation); `send()` reads the row, starts the owner if needed
  and delivers; cancel deletes the row. What wakes a closed app at a time or at login follows
  [Platform mechanisms](#platform-mechanisms-decided).
- Descriptors in Parcels: `ParcelFileDescriptor` (FileProvider shares, F-Droid's install URI,
  `ContentProvider.openFile`) and `CursorWindow` need descriptors passed with `SCM_RIGHTS`;
  `CursorWindow` on a memfd.
- Binders in Parcels (decided): handles are relative to the connection, so a callback passed to
  the peer needs no new connection. Only a binder owned by a third app needs a connection to its
  owner and a transfer step that keeps a reference until the receiver claims it. The owner keeps
  an object alive while any peer holds a handle and drops a peer's handles when its connection
  closes.
- Activities across apps (decided): a task can't span processes, so an activity of B started by A
  (`startActivityForResult`, a share target) opens in B's own window, transient for A's window
  where the desktop allows it. The result goes back over the connection; it is lost if A's process
  has exited.
- A service app that dies: clients bound with `BIND_AUTO_CREATE` start it again with a backoff and
  reconnect, as Android restarts a bound service.
- An APK replaced while its app runs: the process ends, as on Android, and the new version starts
  on next use. The APK is written under a versioned name and fsynced before the registry row points
  at it; the old file goes after the commit.

## Slots

- New `ipc` slot: `inproc` (one VM: a queue to the target app's thread; "start" loads the app) and
  `unix` (the runtime dir; "start" is exec).
- `host`: an app handle in every call and event (`atl_nav_*`, `task_moved`, `exited`), several
  apps per run, starting and ending one app.
- `ui`: a window per task; the uikit backend's Objective-C classes stay one copy in Dine.
- `loop`: descriptor watches for the `unix` backend under both the poll loop (cli) and glib (gtk).

## Options considered

Isolation on iOS:

| Option | Outcome |
|---|---|
| One VM, app records, async-exception drop | **decided** |
| One VM per app from K bundled copies of ART as dylibs (own statics, heap, malloc zone; drop resets the copy) | rejected (the user, 2026-11-02: "too complicated") |
| Framework jars loaded per app class loader | rejected: ATL's cached class and method ids become per app, its C globals still need keying, libcore's statics stay shared |
| Discard threads without unwinding (siglongjmp) | kept as the later escalation of drop |
| File-backed per-app arenas, frozen apps hibernated to clean pages | rejected for now: a large ART heap change; the frozen-footprint question stays a probe |
| ART isolates with per-app static storage (MVM style) | rejected: very large and hard to reverse |

Native faults on one-VM backends:

| Option | Outcome |
|---|---|
| Tiered containment plus hardening | **decided** ([Native faults](#native-faults-one-vm-decided)) |
| The same handler without the hardening | rejected: wild `Unsafe` accesses and faults under a shared lock still end Dine |
| A separate ART copy per app (rejected above) | rejected for faults too: still one address space, so stray writes still cross apps |

Reaching other apps on Linux:

| Option | Outcome |
|---|---|
| Static: registry plus runtime dir, peer sockets | **decided**, per the user's preference |
| Central `dine-server` owning registry, tasks, saved state, broadcast delivery | fallback if the static model fails |
| Per-backend rendezvous (D-Bus on gtk, sockets on cli) | rejected: gtk and cli drift, and headless tests only the cli path |
| Master process that boots the VM once and forks a child per app | rejected for now: forking a booted ART is untested and the master's death ends every app; its start-up saving under `-Xint` may come back |
| Lookup daemon plus peer sockets | its peer sockets are in the static model; lock files replace the daemon |
| Marshal every call, even inside one VM | its rule is the one in [Calls between apps](#calls-between-apps-all-backends) |

## Further points

My calls, stated to the user on 2026-11-02 without objection:
- Saved Bundles on one-VM backends: a system record in the VM plus a file per app in its data dir.
- The registry on iOS when no app runs: the VM starts just to install, so :=atl-port::M8a=:'s VM-free APK reader
  may only be needed for labels and icons, or not at all if the rows hold them.
- The cost of an Android main thread per app: `findings-runtime.md` "Memory".
- The gtk D-Bus intent API stays. Under [Platform mechanisms](#platform-mechanisms-decided) D-Bus
  activation is how the Linux desktop starts an app from its notification or launcher entry, so it
  becomes the gtk build's entry into the same delivery the sockets use.
- The running apps list on iOS: one entry per task, as Android's recents; each entry shows its
  app's state: starting, running, ending or stopped as today, frozen with :=multi-app::MA8=:, closed for memory with
  :=multi-app::MA4=:. An app with two tasks has two entries.
- Hangs on Linux, one process per app: no watchdog; a hung app hangs like any desktop program.
- JIT with an APK's own `.so`: native code of one app can write anywhere, and the
  [Native faults](#native-faults-one-vm-decided) bar no longer holds (`findings-native-faults.md`
  problem 16). Left to the JIT work.

Found on 2026-11-01:
- No timeout on sync calls between apps (decided; the user: "ok, no limit"). Calls that
  legitimately take long: some microG calls do network work before they return (a sign-in token,
  from memory), and opening a file from a cloud documents provider may block for the download
  (from memory). Tachiyomi's extensions make no calls between apps: their code runs inside
  Tachiyomi. When an app's main thread waits on another app past the hang limit, the waited-on app
  is the one marked as not responding, in the wait or close dialog; closing it fails the call and
  the waiting app goes on. A
  background thread waits as long as the target lives. Android's limits on a service's start, a
  broadcast receiver and a provider's publish stay, as hangs of the target. A call to a frozen app
  thaws it; a call to a dropped or dead app fails with `DeadObjectException`.
- Nested calls: a call back into a thread that waits for a reply runs on that thread, as binder
  does, so a callback that needs a monitor the caller holds doesn't deadlock.
- Activities across apps (one-VM): an activity of B started by A sits in A's task and window, as
  on Android; UIKit upcalls take the record of the activity's app, not the window's.
- `android:process` is ignored: every component of a package runs in its one app record or
  process, as ATL does today.
- Trust (decided): apps are trusted. Containment protects apps from each other's bugs, not from a
  malicious app (reflection reaches shared statics; one sandbox on iOS; one OS user and one prefix
  on Linux). File isolation between apps is a later item (:=general-todo::ATL-32=:).
- After iOS ends Dine: the apps that were running show as dropped and are restored from their
  Bundles when opened, not all at start.

Found on 2026-11-02 in `notes/background-tasks.md`:
- iOS background wake-ups: iOS starts Dine without UI when a background `URLSession` finishes (a
  few seconds), for a `BGProcessingTask` run (minutes) and for a notification tap after Dine was
  killed. Dine loads only the app that owns the event, without UI; the other apps stay dropped.
- PendingIntent records on every backend: the registry rows of the Linux holes (owner, intent,
  flags, a generation) hold them on iOS too, so a notification tap or an alarm still reaches its
  app after iOS ended Dine.
