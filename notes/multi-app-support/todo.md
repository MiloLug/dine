<!-- SPDX-License-Identifier: MIT -->
# Multi-app support: roadmap

Stages for running several Android apps at once on every backend. It replaces stage :=atl-port::M8e=: of
`notes/atl-port.md`. The design behind it is `design.md`; facts are in the findings files; the
design work's record is `handoff.md`; the sections of done stages are in `notes/done/multi-app.md`.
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
| :=multi-app::MA3=: | containment of every app failure | one-VM | planned |
| :=multi-app::MA4=: | freeze, drop, memory ledger | one-VM | planned |
| :=multi-app::MA5=: | saved instance state and memory callbacks | all | partly: activity state over `recreate()` |
| :=multi-app::MA6=: | several tasks and windows per app | all | planned |
| :=multi-app::MA7=: | Binder, `ipc` slot, calls between apps | all | planned |
| :=multi-app::MA8=: | memory policy, running apps list | iOS | planned |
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

- `[ ]` List the native code an app thread can reach (JNI natives, libraries behind them), with
  their global state and the locks they take.
- `[ ]` A sigchain handler for SIGSEGV and SIGBUS on one-VM backends. It maps the faulting thread
  to its app (:=multi-app::MA2a=:'s member on ART's `Thread`, `art_thread_embedder_tag`). It contains the fault
  only when the thread is an app's thread in `kNative` with the held-shared-locks counter at zero,
  and re-raises anything else with the default action so iOS still writes its crash report. The
  tag's window to settle here: while a thread detaches, `art_thread_embedder_tag` reads a `Thread`
  already freed (overhaul A2-9).
- `[ ]` Containment: park the thread with async-signal-safe calls on its alternate stack, write the
  app's crash log, then drop the app (:=multi-app::MA4=:). Root visiting skips a parked thread, so the dropped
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
- `[ ]` A monitor a parked thread holds: Dine ends when a thread of another app blocks on it,
  checked in ART's contended lock paths (problem 6).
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

## MA3: containment

- `[ ]` Per-app `ThreadGroup.uncaughtException`; `hacky_uncaught_exception_handler` goes. The
  upcalls that printed an app's exception and went on (measure, draw, input, click, a dialog's result)
  end the app too (:=general-todo::ATL-148=:, done).
- `[ ]` `System.exit`, `Runtime.halt` and `Process.killProcess` end the calling app, caught before
  the `shuttingDown` latch.
- `[ ]` App-reachable ART FATALs become app kills: JNI global table overflow, the suspension
  timeout (non-fatal return), `-Xcheck:jni` errors.
- `[ ]` The finalizer watchdog per app (:=multi-app::MA2b=:'s cleanup thread per app, which ART's watchdog doesn't
  watch): a finalizer over its limit ends that app.
- `[ ]` A main-thread watchdog per app on one-VM backends, with Android's wait or close dialog;
  its limits measured under `-Xint` on the phone.
- `[ ]` Native code that calls into an app (ATL's C, uikit's upcalls) checks and clears a pending
  exception after each call: under `-Xcheck:jni` the next JNI call with one pending aborts the
  process (:=multi-app::MA0=: probe).
- `[ ]` libcore's VM-wide statics behind the app record (`findings-runtime.md` table); drop the
  `-Djava.io.tmpdir`. ART's target SDK and process package name per app (`Runtime`,
  `VMRuntime`).
- `[ ]` The TLS state that apps share through ordinary API: `SSLContext.setDefault` and the default context with its
  trust manager and session cache, `HttpsURLConnection`'s default socket factory (its default verifier is per app since
  2026-12-25; :=bug-tracker::ART-30=:), libcore's
  `NetworkSecurityPolicy`, the provider list, and `javax.net.ssl.trustStore` and its siblings, from which the default
  context takes its roots when it is made. Conscrypt's own checks no longer depend on the verifier or the provider
  list (`notes/decisions.md`, dine-art).
- Done when: on headless-one each failure kind in one app leaves the other app running
  (a test per kind).

## MA4: freeze, drop, memory ledger

- `[ ]` Freeze: stop delivery, then `SuspendThreadByPeer` per thread; resume. Delivery includes the
  `device` slot's: a frozen app's sensor queues still get events (each queue keeps its newest 1024
  over all its sensors, about 96 KiB, one drain pending), its sensor streams keep running, and its
  network callbacks queue on its Handlers (the device base item, :=platform-features::1=:).
  The one delivery thread enters the app's Java (a Handler post,
  `ConnectivityManager.networkChanged` under the manager's lock), so an app frozen holding one of
  those locks would stall delivery for every app (unchecked).
  "Audio playing" exempts an app from the background freeze (`design.md` "Freeze and drop"): the
  `media` slot's shared code knows each app's playing tracks, voices and MediaPlayers
  (`src/shared/media_service.c`, `media_player_service.c`), and no query for it exists, so this stage adds one. How the freeze meets a thread blocked in an `AudioTrack.write`, which polls
  in `src/shared/media_service.c`, is untested.
- `[ ]` Drop: async exception through artbridge (the JVMTI closure plus `Unpark`, since an
  interrupt doesn't wake a park whose thread is already interrupted), frozen threads resumed after
  the injection, interrupts, descriptor ledger shutdown, windows closed. :=multi-app::MA0=:'s Linux results:
  `findings-runtime.md`.
- `[ ]` The drop's delivery rule in ART's `Thread::ObserveAsyncException`: the drop's exception
  lands only in a frame of the app's own code, or in shared code only as the throw of a blocking
  call (wait, park, sleep), never inside a class initializer. Done when :=multi-app::MA0=:'s probes
  (`tests/probes/multi-app/run.sh`: storm, juclock, the `System.getProperties()` hang) show no
  erroneous shared class and no held shared lock with it. `run.sh` exits 0 whatever its cases do, so
  read their `rc=` lines. Known gap to settle here: an app's own
  `synchronized` block on a shared object is the app's code, so the exception may land inside it
  (`design.md` "Freeze and drop").
- `[ ]` An ended app's window goes with it: its `ui_window` (one per app, never freed since :=atl-port::M3=:),
  the records left under it and their UIViews; so does its main loop, whose quit drops accepted
  posts unrun and their refs with them (overhaul A3-8).
- `[ ]` An ended app's `ThreadGroup` leaves the root group: it holds the app's `CleanupDomain`, and with it the app's
  default `HostnameVerifier` and its class loader. So does ATL's record of the app, which stays for the process's life.
- `[ ]` A thread still running after a deadline (a `catch (Throwable)` loop) is suspended for good
  and its GC roots skipped (shared with :=multi-app::B1=:'s parked threads).
  Until then such threads add up: in a test build that stopped no thread, Dine died on the phone while the
  16th failed app ran out of memory and the threads of 15 others still ran (:=MA3::T13=:, cause not looked into).
- `[ ]` :=bug-tracker::ART-26=:: release pages with `MADV_FREE_REUSABLE` on Apple, so a
  dropped app's heap leaves the footprint iOS counts.
- `[ ]` The per-app descriptor ledger (a choke point in libcore's `Os` or in the bionic shim) and
  :=bug-tracker::ART-24=:. The ledger closes descriptors itself: after a drop
  `Socket.close()` can defer the close forever (:=multi-app::MA0=:).
- `[ ]` The memory ledger: heap per class loader, malloc zone per app with shared caches in a
  shared zone, stacks, descriptors, mappings.
- `[ ]` Caps per app on the Java heap, JNI globals and descriptors; the heap cap is set at the
  app's start from the memory available then; `maxMemory` and `getMemoryClass` report it; the app
  over its cap fails. Shared limits raised:
  `kGlobalsMax` and `kWeakGlobalsMax`, the soft `RLIMIT_NOFILE` (`design.md` "Memory control").
- `[ ]` A leak report in dev builds: what still holds a dropped app's objects.
- `[ ]` Free a dropped app's dex files: today `closeDexFile` keeps any dex whose dex cache is still
  registered, so every drop keeps the app's dex (:=multi-app::MA0=:).
- `[ ]` Measure the cost of per-app live-byte counting (`design.md` "Memory control"; a walk by
  class loader sees only instances of the app's own classes, :=multi-app::MA0=:) and a frozen app's footprint
  (`design.md` "Options considered").
- `[ ]` On the phone: probe 1's cases through `dine_art_run`, since blocked threads behave
  differently on Apple (:=bug-tracker::ART-24=:, os_sync park).
- Done when: on the phone, dropping an app returns its footprint (measured) while another app keeps
  running.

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
  Since :=MA3::T7=: that Application belongs to the calling app: its device managers and main Looper are that app's.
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

- `[ ]` Background freeze about 10 s after an app leaves the screen, unless it asks to run (audio, a
  started or foreground service, a partial `WakeLock`, a running job, a bound client); a thaw for
  calls and delivered events (`design.md` "Freeze and drop").
- `[ ]` Memory pressure sources and the drop order; `-Xmx` from `os_proc_available_memory()`.
- `[ ]` The running apps list with one entry per task, each with its app's state (running, frozen,
  dropped, crashed), and a close action (`notes/nav-gestures.md` Behaviour).
- `[ ]` iOS background wake-ups (a finished background `URLSession`, a `BGProcessingTask`, a
  notification tap after Dine was killed) load only the owning app's record, without UI; the
  wake-ups themselves are :=atl-port::M8d=: and the downloads, notifications and jobs items of
  `notes/platform-features.md`.
- `[ ]` App lifecycle around iOS background and foreground for every app (:=atl-port::M8b=:'s calls per app).

## MA9: scenario apps

- `[ ]` F-Droid: install an app and open it in a new window.
- `[ ]` Mihon or TachiyomiSY: install extensions from a repo and load them in-process. Check which
  loader Mihon picks at our SDK level (:=multi-app::MA1=: tests both orders).
- `[ ]` microG started by hand, then an app that needs it: both work (bind, calls, caller checks).
  Starting apps at login or with Dine is :=general-todo::ATL-30=:, not a multi-app
  stage.
- `[ ]` An app that opens a second window of itself through `NEW_DOCUMENT` or `MULTIPLE_TASK`.

## Docs to update

Done 2026-11-02: the notes listed in `findings-hosting.md` "Notes that assume one app per
process" name the multi-app stage that changes each place; :=atl-port::M8a=: now builds on :=multi-app::MA1=:'s registry.
