<!-- SPDX-License-Identifier: MIT -->
# MA4 and B1: decisions and details kept for later

What was decided and found for :=multi-app::MA4=: and :=multi-app::B1=: while they were being prepared (2026-12-25 to
2026-12-29). On 2027-01-01 the user took both out of the run that does :=atl-port::M8a=: and :=atl-port::M8b=:; neither has a
plan or code. The tasks are in `todo.md`, the design in `design.md`, the facts on native faults in `findings-native-faults.md`.
Where this file and `design.md` differ, this file is the later one.

"The user" marks the user's decision. The rest was chosen by the session that directed the run and may be changed with a
reason. Code facts were read on 2026-12-25 to 2026-12-29: check them again first.

## MA4

### Close

- The user: `onPause` and `onStop` get up to 3 s, then the app ends with its music and services; no confirmation. It is in the running
  apps list and in the tile's menu.
- An app in the list has run `onStop` already (`Navigator.openAppsList` sends it to the back first), and `atl_app_close` runs no callback.
  So Close only waits for an `onStop` that still runs, up to those 3 s.
- The user: each app's memory stands in the list, in MB, in release builds too. It is what closing the app would give back: its own
  memory, without what apps share and without caches.
- The crash window gets "Open again".
- The user, 2027-01-01: :=atl-port::M8a=: builds a simple Close, "for now, no isolation, optimizations etc.", and it is reworked here. Left for this
  stage: the memory in the list, and what an end leaves behind in threads, memory and descriptors.

### When memory runs short

- The user: Dine closes apps by itself, without a question, when an app is opened or iOS warns about memory; unsaved input in them
  is lost, and the user knows it. Caches are emptied first. Then the app unused for longest goes, apps that play sound or run a
  service after idle ones, the one on screen last.
- The user: a closed app stays in the running apps list, marked, and a tap opens it fresh. The app on screen gets a short message
  when it is closed for memory.
- An app that is being opened is refused, with a message, only when nothing is left to close.
- The user: leaving Dine also empties the caches and, when much memory is in use, closes all apps but the one used last, so that iOS
  ends Dine later. It happens shortly before iOS suspends Dine, so a short look into another app costs nothing; coming back stops it.
- Open: what "much" is (a number measured on the phone), and whether closing fits into the time that iOS still grants. One app's end
  takes 3 to 7 s, so they close all at once, without callbacks for stopped ones.
- The user: no button for emptying caches; dev builds get a command for tests.

### Limits per app

- The user: each app has its own limit, so an app that grows fails alone.
- The user: up to 1 GB of Java heap in total, 64 to 256 MB per app, adjusted by measurements.
- Later finding: Android 10's compatibility document (3.7) wants at least 128 MB on a normal screen of 480 dpi, which is the iPhone
  13's density here. So the cap follows Android's table and is more with `largeHeap`; it doesn't depend on the memory of the moment,
  or one app would get another cap by the order of opening. `design.md` "Memory control" still says the older way. To look up: what
  Android phones give for `largeHeap`.
- Today: no `-Xmx` is passed (`native/artbridge/artbridge.cpp`), so all apps share ART's default of 256 MB;
  `ActivityManager.getMemoryClass` and `getLargeMemoryClass` return 20.
- The user: a huge picture near the limit gives that app an `OutOfMemoryError`. Bitmap pixels are malloc'd (`src/shared/bitmap.c`).

### Memory after an app's end

- The user: "any loss is bad". Lost memory (never freed, used by nobody) goes to zero. "a 20kb cache of symbols or records or whatever
  that is that speeds up apps is fine - it's not a loss. But we must have an ability to free the cache at any point." Caches aren't
  emptied at each app's end.
- Each cache gets a way to free it while apps run, and one call empties all of them. What can never be used again, such as the
  `ApkAssets` and the record of a removed APK, isn't a cache and goes at once. `ApkAssets` can't be freed today: string pools and sources
  lead into it without a count.
- The plan lists every process-wide cache with its size, bound, what it speeds up (measured) and how it is freed.
- Two cases to measure apart: one app opened again and again, and many different apps.
- Eleven real apps opened and closed one after the other took Dine's footprint on the phone from 32.5 to 56.9 MiB (2026-12-28). The
  named parts explain about 1 MiB of it. The ledger has to name the rest, each as lost, cache or allocator; a second and third pass
  over the same apps shows whether it still grows.
- `struct atl_app` isn't freed: JNI's reference owners, late threads and `ATLLoadedAppManager.claims` use its address.

### Threads that don't end

- The user: "I hope this doesn't mean we'll not clean such threads at all?" So, in this order: each known kind gets its own way out; one
  that still runs is suspended for good and what it can't reach is freed; then the thread itself is discarded (`design.md` "Freeze and
  drop"). Memory that a thread can still run into isn't freed.
- Count what stays after the first two steps, with real apps. Whether the third step is built is then asked with the numbers.
- Descriptors: `shutdown` for sockets, for the rest `dup2` of a neutral one. Only closing the number would let another app's file
  get it while the old thread still writes. The number is free once no thread of the run is left.
- Delivery to the app stops before one of its threads is suspended, or sensors and network callbacks stall for all apps.
- Locks: `design.md` "Locks of a thread that stays". Two independent reviews before it is built.

### A malloc zone per app

- The first task is a probe on the phone. In a link test (2026-12-26, not run on the phone) a `malloc` defined in Dine's image caught our
  static code; `strdup` and its kin (71 uses) still went to libSystem. `operator new` (225 objects of libart, 20 of androidfw) goes
  past it, and overriding it may reach Apple's libraries (unchecked).
- The zone follows the data's owner, not the calling thread, and is the shared one by default: ART's map table, the text cache and ICU
  allocate on apps' threads.
- UIKit can outlive the zone: picture copies that CoreGraphics frees by callback, windows whose release is queued. Drain these first.
- The ledger, caps and counting exist only in the one-process mode (the user).

### Speed

- The user: MA4 and B1 together slow an app on the phone by at most 5 % in starts, scrolling and heavy code. Above it: optimize, then
  ask. No protection is dropped without asking.
- The baseline is the last commit before MA4's first change, for B1 too, built again in a private copy. The phone's own state moves
  start times by about 6 % between single rounds, so both builds are measured in turn, with the same rest. Commands:
  `tests/probes/speed/README.md`.

## B1

### What is contained

- A fault is contained only on an app's thread, in native code, with no shared lock held. Faults in Apple's frameworks and ICU are
  contained too, though their locks can't be seen: the hang rule covers what that breaks. Everything else ends Dine, since going on
  with damaged shared memory could destroy other apps' data.
- First a list of the known native crashes, each marked as contained or not. It shows what the stage would give.
- An APK's own native code doesn't load on iOS (:=general-todo::DINE-12=:). So until that changes, native faults there come only from
  Dine's, ART's and Apple's code.
- "Contained" never hides a fault: the app ends with its window, code and report. iOS still writes its crash report for each fault
  that ends Dine.
- The user: Dine quits 10 s after a hang that follows a fault in Apple's code, adjusted by measurements.
- The user: an app that touches another app's memory by address closes; on a thread of no app an error is thrown.
- The address checks only log at first, over all test apps, before they may end one: a region that was never registered would end a
  correct app.
- The user: the work isn't iOS's alone. One-process mode is a build option that any backend can take, Linux too.

### After a crash

- The user: an app may be opened again after a native crash. After the second one in one session Dine suggests a restart; iOS
  apps can't restart themselves, so the window says to close Dine and open it again, and can be declined.
- The user: when Dine itself crashed, the next start says so and names the app that was open, without blame. When Dine ended on screen
  and no crash was recorded, it says "Dine was closed unexpectedly". A swipe away, an end in the background, an update and a restart of
  the phone give no message. What can't be told from a swipe away gives none either.
- This needs one record of why Dine ended, which its own quits write too: Quit in the window for a stuck VM is `_exit(0)` without a mark.

### Our own SQLite

- The user: built into Dine "JUST FOR NOW", so one build option, and no code outside it depends on the copy. Dine and ATL use the same
  copy. The reason: only in our own copy can SQLite's locks be counted.

### Traps

- lldb takes a fault before our handler. Tests on the phone run with it detached, and `blank.sh` attaches it.
- sigchain gets handlers on iOS through `AddSpecialSignalHandlerFn`; in a static link it can't intercept a plain `sigaction`.
- artbridge's `OnAbort` allocates and calls `os_log`, which a signal handler must not do, and it always ends Dine.
- `sun_misc_Unsafe.cc` throws on a bad size in three places and doesn't return.
- No call of `NewDirectByteBuffer` was found in dine-atl.
