<!-- SPDX-License-Identifier: MIT -->
# Multi-app support: done stages

Sections of the done stages of `notes/multi-app-support/todo.md`, in its namespace `multi-app`
(`notes/README.md`), as they stood when each stage closed. Paths without `notes/` are in
`notes/multi-app-support/`.

## MA0: design and probes

Runs beside :=atl-port::M6a=: (`notes/steps.md`): the design and probes, no product code.

- `[x]` The user's review of `design.md` with the probe results: approved 2026-11-02 ("Approve
  all"). `notes/filesystem/proposal.md`'s layout replaces `design.md` "Prefix"; several ART copies
  are rejected ("too complicated").
- `[x]` For the review: where the drop may inject. Decided 2026-11-02: in app code only, in shared
  code only as the throw of a blocking call, never in a class initializer (`design.md` "Freeze and
  drop"). On host ART an injection inside a boot class's
  `<clinit>` left that class erroneous VM-wide (15 to 34% of injections into a loop over boot
  classes), one into a lock, try, finally-unlock loop left a shared `ReentrantLock` held (43 to 46
  of 50), and in 3 of 37 such loops the VM-wide `System.getProperties()` monitor stayed held, its
  owner an id no thread had (`findings-runtime.md` "Stopping one app's threads").
- `[x]` Builder check of the design (brainstorming), 2026-11-02.
- `[x]` Probe, Linux headless: two apps in one VM through artbridge-like C, an async exception into
  threads parked in `Object.wait`, `LockSupport.park`, `Thread.sleep` and a socket read; check
  `ThreadList` and monitors afterwards. 2026-11-02, `tests/probes/multi-app/`: all stop, with
  `Unpark` in the closure and the socket shut down; `ThreadList` back to its count, monitors
  released, the other app running; a `catch (Throwable)` loop never stops; C attached threads must
  check the exception (`findings-runtime.md` "Stopping one app's threads").
- `[x]` Probe, Linux headless: drop an app and check that its class loader and objects are
  collected (heap before and after, `CountInstances` by loader). 2026-11-02: collected at the first
  GC in each of 10 cycles; RSS back to 2.5 MB over baseline, then about 60 KB per cycle; a leak
  control keeps its loader. The app's dex stays: about 3.1 MB per cycle with a used 3 MB dex
  (`findings-runtime.md` "Freeing one app").
- `[x]` Probe, phone: does `shutdown(fd, SHUT_RDWR)` wake a thread blocked in `read` on iOS
  (:=bug-tracker::ART-24=:). 2026-11-02: yes, and so does `close()` (with `EBADF`).
- `[x]` Probe, phone: `malloc_create_zone` per app and `malloc_destroy_zone`, and what each does to
  `phys_footprint`; does ART's memset plus `MADV_DONTNEED` lower it. 2026-11-02: freeing a zone's
  blocks lowers it at once; memset plus `MADV_DONTNEED` doesn't, `MADV_FREE_REUSABLE` does
  (:=bug-tracker::ART-26=:); the default zone's struct is writable
  (`findings-native-faults.md` problem 14).
- `[x]` Probe, phone: `os_proc_available_memory()` and memory warnings on iOS 27; Dine's jetsam
  limit on the iPhone 13, with and without the `increased-memory-limit` entitlement (does a free
  account get it); `RLIMIT_NOFILE`'s soft and hard limits and raising the soft one. 2026-11-02:
  2097 MB with or without the entitlement (it didn't take effect), one critical pressure event at
  418 MB left, no jetsam report; descriptors 2560 soft, raised to 10240 (`findings-runtime.md`
  "Memory").
- `[x]` Probe, phone: Mach `thread_suspend` and `thread_terminate` on Dine's own threads.
  2026-11-02: suspend and resume work; terminate on a pthread fails (`MACH_SEND_INVALID_DEST`).
- The drop probes pass (my call) when a drop and reload of a test app returns its measured
  footprint except a few MB of what is never freed (interned strings, dex locations), and no
  thread of an idle app stays parked for good once :=bug-tracker::ART-24=: is fixed. Linux (2026-11-02): the
  threads part holds; the footprint part fails for any app with a real dex until :=multi-app::MA4=: frees dropped
  dex files. Phone: the kernel wakes a blocked read on close or shutdown; the in-VM drop on the
  phone is :=multi-app::MA4=:'s; on Apple the footprint part also needs
  :=bug-tracker::ART-26=:.
- Phone probes: the `ma` buttons on the Dev art screen (`dine_ma_probe`,
  `native/artbridge/dev_multiapp.cpp`), logged as `ma probe <name> ...`.

## MA1: registry and install

After :=multi-app::MA0=: and :=atl-port::M6a=:, before :=multi-app::MA2=: (`notes/steps.md`). Built 2026-11-02 on Linux (gtk and headless) and
run on the phone. The registry's shape is `design.md` "Registry"; the
suite is `dine-atl/tests/package/` (`tools/dine test package`).

- `[x]` Registry schema (SQLite, WAL, `synchronous=FULL`), a row per package keyed by its package
  name, written in one transaction per install; uid per package at install, from 10000, never
  reused. Each package's APKs in `apps/<pkg>/<versionCode>-<serial>/`, byte for byte as installed.
- `[x]` Signature spoofing through `FAKE_PACKAGE_SIGNATURE` plus `<application>` meta-data
  `fake-signature` (hex), in place of the GMS package-name list: the install confirmation asks,
  the CLI grants it with `--allow-fake-signature`. Whether current GmsCore declares the meta-data:
  unchecked (:=multi-app::MA9=:).
- `[x]` `PackageInstaller` sessions (`createSession`, `openWrite`, `fsync`, `commit` with an
  `IntentSender`, `STATUS_PENDING_USER_ACTION`), `ACTION_INSTALL_PACKAGE` (its result goes to
  `startActivityForResult` whether or not `EXTRA_RETURN_RESULT` is set:
  :=bug-tracker::ATL-174=:), `ACTION_UNINSTALL_PACKAGE` and `ACTION_DELETE`; the CLI's
  `--install` and `--uninstall` write the same rows. The confirmation is an `AlertDialog` through
  the `ui` slot; an app-started install keeps Android's rules (same signer, no downgrade). A session
  takes split APKs as one package.
- `[x]` `PackageManager` reads the registry: `getInstalledPackages` and `getInstalledApplications`
  with flags (meta-data, signatures, signing certificates, `reqFeatures`), `getPackageArchiveInfo`,
  `getPackageInfo`, intent resolution across packages (action, categories, data scheme),
  `getLaunchIntentForPackage`, `getPackagesForUid`, `getPackageUid`, `checkSignatures`. The
  microG-only visibility gate is gone.
- `[x]` `PACKAGE_ADDED/REPLACED/REMOVED` with scheme `package` to the installing app's own receivers;
  other running apps get them in :=multi-app::MA7=:.
- `[x]` `ATLGStub` as preinstalled rows (`com.google.android.gms`, `gsf`, `vending`, with
  `FLAG_SYSTEM` and Google's signatures); an installed package of the same name replaces its row
  and keeps its uid, and its uninstall restores the row.
- `[x]` An APK replaced while its app runs: the new version is written and fsynced before the row
  points at it, the old one is deleted after the commit, and an app that replaced or removed itself
  ends. Ending the app in another process is :=multi-app::MA7=:.
- `[x]` Data dirs keyed by package (`data/<pkg>/`) under the prefix `DINE_PREFIX` (default
  `~/.dine`); a run by APK path installs the APK unless the registry holds those exact bytes; a run
  by `--package` starts an installed package; gtk takes the app id from `--package`.
- `[x]` iOS: the prefix, with the registry, is `Application Support/dine`; dev-screen runs install
  into it. On the phone (2026-11-02, through `dine-peek` and the syslog): a first demo_app run installs it, a second start installs
  nothing; the `installer` tile's session install shows the confirmation from the Application
  context and installs (`dbg smoke atl-installer`).
- `[x]` `DelegateLastClassLoader(String, String, ClassLoader)` and a child-first `PathClassLoader`
  (Mihon's compat order) both load an installed extension's class from its `sourceDir`. Mihon's SDK
  threshold for the platform class: unchecked (:=multi-app::MA9=:).
- Done when: the package suite grades install, query and removal on headless, including an APK
  without a launcher activity and a `reqFeatures` query. Met 2026-11-02.

## MA2a: app records

:=multi-app::MA2=: split in two (the user, 2026-11-02): :=multi-app::MA2a=: gives every app its record and deletes the primary app
while each VM still runs one app; :=multi-app::MA2b=: runs several apps in one VM. The record model is `design.md`
"App record".

- `[x]` The app record and its thread tagging: `ATLLoadedApp` plus the C `struct atl_app`
  (`src/shared/app.h`); a `ThreadGroup` per app whose `embedderTag` ART copies to a member of each
  thread that starts or attaches in it (`art_embedder.h`); the host thread that runs the app joins
  its group; threads attached without a group take the host's app on gtk and headless (the user:
  "Host's app on PC"), none on iOS.
- `[x]` ATL's process-wide state into the record: data dir, PackageManager, providers, dynamic
  receivers, preferences, a `Configuration` copy, the LayoutInflater constructors (by full class
  name), job scheduler, shown dialogs, the keyboard and input state, location listeners, the MPRIS
  id; an AsyncTask's handler is on the main Looper of the app that made it; C: the window,
  activity stack, insets and exclusion, APK class path, data dir, listener.
- `[x]` No primary app: the fields `findings-framework.md` lists under "Gone with :=multi-app::MA2a=:" are deleted; code reaches its app through its
  Context, its object or a handle; Android's static APIs read the calling thread's record.
  `getApplicationContext()` of a package whose app isn't running is null, as Android (the user's
  answer); `createPackageContext` of an unknown package throws.
- `[x]` One start path per record (`ATLLoadedApp.start`): Application, providers, UnifiedPush,
  `onCreate`.
- `[x]` The host API takes app handles (`nav.h`, `host.h`, the embedded listener); the embedder
  makes the handle before the start (`dine_atl_app_new`), so insets still go in before it.
- `[x]` The notes follow the code: no note but a findings file describes a primary app.
- Unverified: the gtk-only paths :=multi-app::MA2a=: moved to the app's handle or Context (D-Bus actions,
  `intent_deserialize`, notifications, UnifiedPush, MPRIS): no run drives them
  (:=general-todo::ATL-173=:).
- Not in :=multi-app::MA2a=:: the gtk host keeps its one window and app handle, and gtk's C IME context and
  MediaSession stay per process (one app per gtk process); the screen's density stays VM-wide,
  the window size is per app (:=atl-port::M6b3c=:) and per task with :=multi-app::MA6=:; the headless and uikit input state (touch, scroll, edit
  target) stays per process (:=multi-app::MA2b=: did headless's; uikit's touch, key-time and pending-MOVE state is per
  app, `ATLInput` in `struct uikit_app`; the edit target is :=bug-tracker::ATL-67=:).
- Done when: today's suites pass at baseline on headless and gtk, both iOS builds build, `dine-atl/src`
  keeps none of the primary app's fields. Met 2026-11-02, and `dbg smoke` passes on the phone.

## MA2b: several apps in one VM

- `[x]` A main thread and main loop per app: the loop slot has an instance per Android main thread
  (glib keeps its one: gtk runs one app per process); the cli host runs each app on its own 8 MiB
  thread, artbridge each later `dine_atl_run`; uikit's queue to UIKit, its windows and the frame
  link's passes per app; the headless input, edit and test-hook state per app main thread.
- `[x]` Every app in the VM gets `Application.onCreate`, its providers and its receivers through
  `ATLLoadedApp.start` (:=multi-app::MA2a=:'s path), several per VM. A package starts once per VM: a second start
  of it is refused until :=multi-app::MA4=:'s drop.
- `[x]` The embedded host and `dine_atl_run` start a second app; cfrunloop's quit per app; the dev
  screen starts a second APK over the first, and a running app's tile brings it to front
  (`tools/dine test interpreter --ios -f '^apps:two-apps$'`, with a dialog answered in each, a
  night change both hear and one app's end).
- `[x]` The native library table keyed by (path, loader); on Apple a library resolves only the
  `Java_*` names of its own archive (`art_register_jni_symbols`, lists from
  `tools/libexec/jni-symbols.sh`).
- `[x]` The headless test mode: each `--instrument CLASS` or `-l ACTIVITY` opens an app with the
  APKs after it; a finished instrumentation ends only its app (`host_app_end`) and the VM exits
  after the last; each Instrumentation line carries `[<package>] ` (the user's answer); test hooks
  per app; `tools/dine test framework --one-vm`.
- `[x]` ART's daemons keep no app and run no app code; each app's finalizers and `Cleaner`s run on
  one cleanup thread per app in its group (`CleanupDomain`), on every backend, started on the
  first object and exiting when idle (the user, 2026-11-03: "retagging really doesn't make sense,
  we need to run all app-related threads with that app's tag, do as you recommend"). On a thread of
  no app `Looper.myLooper() == Looper.getMainLooper()` stays true:
  :=bug-tracker::ATL-41=:.
- `[x]` Per-app AsyncTask executors behind the static `THREAD_POOL_EXECUTOR` (still a
  `ThreadPoolExecutor`) and `SERIAL_EXECUTOR`. Shared lazily created threads need no code: each
  worker of a shared pool takes the group of the thread that creates it (`design.md` "App record").
- `[x]` The cost of an Android main thread per app: `findings-runtime.md` "Memory" (Linux RSS per
  idle app, the phone's `phys_footprint` at each start).
- Moved to :=multi-app::MA7=:: a service of another package runs in its caller's app, but its `getApplication()`
  is that package's Application, which no host started (the user: decide in :=multi-app::MA7=:).
- Moved to :=multi-app::MA3=:: target SDK and package name per app in ART (one VM-wide value each, unset today).
- Done when: two framework suite APKs instrumented side by side in one headless VM each pass. Met
  2026-11-03: `tools/dine test framework --one-vm` runs all five suites in one VM at their
  expectations.

## MA3: containment

Plan: `notes/done/MA3.md`. As built: `design.md` "Containment", "The end of a run", "The stop".

- `[x]` An uncaught exception ends its app, also one that an upcall printed and went on from (measure, draw, input, click, a
  dialog's result; :=general-todo::ATL-148=:).
- `[x]` `System.exit`, `Runtime.halt` and `Process.killProcess` end the calling app.
- `[x]` ART's fatal errors that an app can cause end that app: too many JNI references, `-Xcheck:jni` errors. A suspension
  timeout is no longer fatal.
- `[x]` A finalizer over its limit ends its app: each app's cleanup thread has a watchdog.
- `[x]` A watchdog for hung apps and a stuck VM, with its windows in Dine; the limits measured under `-Xint` on the phone.
- `[x]` Native code that calls into an app deals with a pending exception after each call.
- `[x]` libcore's VM-wide statics, the TLS defaults and the provider list per app, and ART's target SDK, package name and data
  directory.
- Moved to :=multi-app::MA4=:: what a thread that can't be stopped holds, and what an ended app leaves in memory.
- Done when: on headless-one each failure kind in one app leaves the other app running (a test per kind). Met 2026-12-28:
  the `crash`, `ends`, `fail` and `failures` rows of `tools/dine test interpreter --one-process`, and those that run on the phone.
