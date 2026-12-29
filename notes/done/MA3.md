<!-- SPDX-License-Identifier: MIT -->
# :=multi-app::MA3=:: containment of every app failure

Stage :=multi-app::MA3=: of `notes/multi-app-support/todo.md`. Its tasks are in the namespace `MA3`
(`notes/README.md`). Written for an orchestrated run (`/orchestrate notes/MA3.md`): one background session
per task, each starting with no context but this file. A task reads the shared sections (everything before
"Tasks") and its own section. Paths without a repo prefix are in the superproject
`/static/projects/mine/dine`; `dine-atl/` and `dine-art/` are the forks (submodules, branch `dine`);
`S` = `dine-atl/src`, `J` = `S/api-impl`, `I` = `dine-atl/tests/interpreter`, `R` = `dine-art/art/runtime`,
`L` = `dine-art/libcore`, `D` = `apps/Dine/Sources/Dine`, `H` = `tests/harness`,
`recon/` = `out/handoff/ma3-b1/recon/` (reports of 2026-12-26, not in git: lists of sites with file:line).

## Context

Dine runs every Android app in one process and one VM. Today an uncaught exception, `System.exit`, some errors
inside ART and a hung main thread end or freeze Dine with every app in it. After this stage each such
failure ends or concerns only the app that caused it, Dine says what happened, and the other apps go on.
Native faults (SIGSEGV, SIGBUS, `abort`) are :=multi-app::B1=:'s. Closing and reopening an app, and freeing
its memory, are :=multi-app::MA4=:'s, which reuses this stage's way of stopping an app's threads.

## Task, in the user's words

From the launch message (2026-12-25): "let's implement MA3, M8a, MA4, B1. I'll be away for a long time [...]
whenever you need to answer a question - do your best. [...] strongly adviced against any workarounds". The answers this stage carries out:

1. "if it's oom crashed, then don't disrupt the current one. If it's crashed because of some real error - show
   the dialog on top of the current one. (but we'll see if this is a good idea, so don't make this code too
   rigid)". Crash windows and install questions share one queue, one at a time; a crash window never covers an
   open install question; several crashes of one app make one window.
2. Crashed apps stay in the running apps list as "stopped" until closed; normal exits disappear.
3. An app's own crash handler that exits: silent in release, the window in dev builds.
4. Crash reports are private in Dine, the newest 20 are kept, release builds too. The window says "<App> has
   stopped", with details and Copy in release too; dev builds also return the errors to us (log, file, tests fail).
5. Hung means on screen and a touch, key or Back unanswered past the limit, or a start that never finishes.
   Never in the background. A Wait / Close dialog; after "Wait" it returns after another full limit. Limits are
   measured on the phone. It never shows while a debugger is attached.
6. The whole VM stuck: a native window without Java, "Quit Dine / Wait"; unanswered for a limit: save a report, quit.
7. "Both, as Android": each app has its own limit for native references, so a leaking app closes alone and
   before the shared table is full. (Closing by memory use is :=multi-app::MA4=:'s.)
8. After `System.exit` the window closes at once and exit hooks get 5 s.
9. Swallowed exceptions: Android's way, except where an app that starts today would stop starting: ticket.
10. "let's then add a "property" to backends - some support one-process apps, some don't, some support only one-process".
    A compile-time choice; gtk is per-process only in this run (ticket for more).
11. An act refused on a thread of no app: an error is thrown there.
12. Tests that encode old behaviour are updated, each listed. One-app runs on Linux keep exit code 10.
13. Dine's new windows are in English and Spanish; error details stay as the code gives them; each kind of failure
    has a short stable code, shown in the window and the report.
14. The gtk desktop build gets the crash window too, also for an app started from the menu; the process still ends.
15. An app that can't run because its native code is missing: the window says that.
16. The drop's exception waits for the end of an app's `synchronized` block on a shared object; if that never
    ends, the thread is stopped for good. A lock the app's own code took is released by force; if shared code took it, Dine quits
    (this part: :=multi-app::MA4=:).
17. No interim solution for what a later stage of this run replaces ("we already implement the whole pack of these
    stages, so no need for tmp solutions"). "Safety before speed, then optimize."

18. On this plan (2026-12-26): "also there's a game testing in bg on PC, so speed tests are not too reliable - better test on the phone in the first place.
    Also this ref counting should be optional, e.g. we don't need it in multi-process mode obviously".

## What the user will notice

- One app crashing, exiting, leaking references or hanging no longer takes the others down.
- A window "<App> has stopped" with a code, details and Copy, in Dine and on the Linux desktop; a window "<App> isn't
  responding" with Wait and Close in Dine; a window "Dine isn't responding" with Quit and Wait.
- Exceptions in a click, touch, draw, measure or dialog callback, printed and ignored until now, close the app, as Android does.
- Present limit, not decided here: a stopped app can't be started again until Dine restarts. That is today's "a package starts once per VM", a defect :=multi-app::MA4=: removes.

## Approach

### Two modes, chosen when ATL is built

- Meson option `process_mode`: `per-process` or `one-process`. Each `host` backend declares the modes it supports in one table in
  `dine-atl/meson.build`: `gtk` per-process, `cli` both, `embedded` one-process. The first supported mode is the default;
  an unsupported choice stops the configure step. C gets `ATL_ONE_PROCESS` (0 or 1); Java asks a native,
  because every build shares one `api-impl.jar`.
- No code tests for iOS where it means the mode.
- A second headless build dir, `out/linux/build/dine-atl-headless-one`, is the one-process build on Linux. It takes the jars and
  generated headers of `dine-atl-headless`, as the iOS build takes the Linux build's, so it compiles no Java. It always runs `-Xint`: only the
  interpreter polls for a stop (Facts).
- In the per-process cli, more than one app on the command line is refused; `framework --one-vm` uses the one-process build.

**What only the one-process mode needs is off in the other.** ART and libcore are one build for both modes. The embedder passes a VM option, `-Xone-process`, when it creates the VM: ATL's `startup.c` under `ATL_ONE_PROCESS`,
and artbridge. A bare `dalvikvm` and the per-process builds don't have it. ART keeps it as a field of `Runtime`; libcore reads it once into a `static final`. Without it:

| Part | Without `-Xone-process` |
|---|---|
| owners, counts and limits of native references | no owner array is allocated, nothing is counted, one table of today's size; the reference paths test the option at most once, outside the table's loops |
| the stop | `art_stop_app` refuses; no thread ever gets the stopping flag. With the option it is one more bit in the thread's flags word, which loops and suspend checks read already (`R/thread-inl.h:41-49`). A thread that isn't stopping pays at most one test of that word per method entry, for the new poll there; :=MA3::T5=: measures it |
| the tag's lock, the creator's tag, refused starts and attaches | today's paths |
| a finalizer watchdog per run | today's one `FinalizerWatchdogDaemon`, and the process ends |
| pools per app; Locale, properties, TLS and the other values per app | the VM's own fields and pools, behind one test of the `static final` |
| `jc_*` wrappers, `atl_app_of` and guards in C | compiled out (`ATL_ONE_PROCESS` 0) |
| hang watchdog, end of a run beside others, exit hooks per run | not started; the process ends as today |

What both modes have, with the reason: ATL's hook for uncaught exceptions and exits, codes and reports (the gtk window needs them; they run only when an app fails); the corrected exit code path (:=bug-tracker::ART-38=:); the fixes of plain ART defects (:=MA3::T9=:.3 and 4: suspend timeouts, clocks on Apple, the broken
zip, stack sizes); the helper after a park in `java.util.concurrent`, one test of the `static final`; a class loader of its own for another package's code, since a second copy is what Android gives. :=MA3::T4=: adds the option; each later task tests its part with and without it.

### Stopping an app's threads (a proposal until :=MA3::T5=: and :=MA3::T6=: pass)

`design.md` "Freeze and drop" has an exception that app code can catch, and a parked thread when it does. The proposal: once a run has
ended, its app frames are popped without running their handlers. `design.md` changes only after the tests of :=MA3::T5=: and :=MA3::T6=: pass. If they show
that popping can't be made safe, the tasks after them wait for a new design. :=multi-app::MA4=:'s drop uses the same stop.

**A run.** What ends is one run of an app, never the package: the same app must be able to start again in the same VM (:=multi-app::MA4=:).
Each run has its own `ATLLoadedApp`, `ThreadGroup`, `struct atl_app` and `CleanupDomain`. The ended flag is a field of the run's
`CleanupDomain`, which is made together with the group and before its tag is set (today `ATLLoadedApp.start` makes it, after subgroups may exist), so all of them see it. ART keeps no list of ended apps.
The struct's address selects a run's live threads and its entries in the reference tables. The small struct itself is never freed, only what it points to, so no later run gets an ended one's address.
A thread takes its tag under ART's thread list lock and then reads the flag: a new thread before its `run`, which is skipped in an ended run; an attach and a join of a group, which fail there.
Attaches without a group have an app only in the per-process mode: in one-process that default would outlive its app and refuse the next one's threads.

**The stop.** `art_stop_app` marks the domain ended, then gives each live thread of the tag a stopping flag and a `ThreadDeath` (preallocated, no
suppression, no writable stack trace) as its async exception, in a checkpoint. ART's own thread repeats it in kicks; callers ask `art_app_threads`:
every 100 ms up to the deadline (5 s), every 100 ms for 2 s more, since some rules let a thread go only after the deadline, then once a second, from one thread for all ended runs, while any of their threads is left. A thread that can't be suspended in time stays unmarked and is tried again at later kicks: it holds up neither the rest of its run nor another run's stop.

**Held or not.** Rules 1 and 2 hold a thread back, and a thread that sleeps or waits can't work that out itself. So the checkpoint that sets the stopping flag also looks for held monitors of shared objects and for a shared initializer, before anything interrupts the
thread; for a suspended thread the caller runs it (`R/monitor.cc:1423` reads another thread's locks the same way). The answer is kept on the thread. It is worked out again only when the frame that holds the monitor releases it or ends, when an app frame enters another monitor, or when the
initializer ends: finding a frame's monitors runs the verifier on its method, too slow for every poll. A held thread gets the flag and no kick until the deadline; rule 2 holds after it too.

A kick interrupts, unparks and wakes, for threads that aren't held, and takes native steps only: the interrupt flag, notify, unpark, waking monitor contenders. A thread inside a channel or selector operation has a `Thread.blocker`, whose
step ends the operation and runs Java code, some of it the app's: an override of `interrupt()`, `implCloseChannel`, a selector's `wakeup`. Each kick, the later ones too, looks for a blocker it hasn't handled yet and gives each one a helper thread of its own, through
`Thread`'s own implementation, not an override. The helper has the run's tag, is stopping itself, and is the one exception to the refused start. Nobody waits for it, so one that hangs delays only its own thread.

On a stopping thread the async exception stays set. The decision below is made inside `Thread::ObserveAsyncException`, so that every poll follows it, those of `invoke-polymorphic`, `VarHandle` and `invoke-custom` too. Two callers don't decide: `Monitor::Wait` with
`interruptShouldThrow` false (rule 5), and the instrumentation exit (`R/entrypoints/quick/quick_trampoline_entrypoints.cc:1197`), where nothing may suspend.

1. **While any app frame on the stack holds the monitor of a shared object** (answer 16) and the deadline hasn't passed, the thread isn't treated as stopping at all: no kick interrupts it, its handlers and `finally` blocks run, it
   waits for monitors as usual. The stop takes effect when the monitor is released or at the deadline. A shared object is a `Class` of a shared loader, or one that a static field of a shared class leads to in at most four references (a value in a static map is
   four away). The search is made once for all monitors a run holds and lets others suspend it. One that lies deeper isn't seen: a limit, :=MA3::T5=: files the ticket. A shared class is one of
   the boot loader or the system loader, which holds api-impl; every other class is the app's. This rule is for a stop that comes from outside the thread. A thread that ends its own run (`System.exit`, `halt`,
   `killProcess`, an uncaught exception, the reference limit) gets no such delay: on Android its code doesn't go on after those either.
2. **While a shared class's initializer is on the stack**: the same, with no deadline, since a failed initializer breaks the class for every app. This also holds for a thread that ends its own run there: it waits in the call that ends it.
   Shared initializers that can run app code are removed at the source (below). A thread that still stays in one is reported as left over, and an app that needs the class waits for it: a limit of this stage. :=multi-app::MA4=: ends it by answer 27's rule:
   when another app blocks on the class past the deadline, Dine quits with a report.
3. **An app frame on top**: the exception is raised, no handler of that frame runs (no `catch`, no `finally`), its monitors are released and the frame is popped. An
   app frame reached by any other exception is popped too. Polls: before an invoke, at `monitor-enter`, `throw`, `goto` and, new, at every backward `if-*` and `switch` branch and on entry to an app frame, before its
   first instruction: shared loops call app code that has no other poll (`IntStream.iterate(0, x -> x + 1).allMatch(x -> true)`).
   `monitor-exit` never polls first on a stopping thread: it releases, moves to the next instruction, then decides.
4. **A shared frame on top**: polls raise nothing. In the first second the thread is only interrupted, so shared code meets an ordinary
   `InterruptedException` and runs its own cleanup for it (`CyclicBarrier` breaks its barrier there). The second counts per thread, from the first moment rules 1 and 2 don't hold it back. An idle loop of shared code that swallows
   the interrupt asks for the stop itself and leaves at once (`ThreadPoolExecutor.getTask`, `TimerThread.mainLoop`, apache-http's `RefQueueWorker.run`). After the second, other code that swallows interrupts gets the `ThreadDeath` in place of an `InterruptedException`, `InterruptedIOException` or `ClosedByInterruptException`, where one is thrown by an
   instruction, by a native or by `Monitor::Wait`.
5. **ART's own locks and waits** ignore the stop: `ObjectLock` (class resolution, verification, initialization, the end of a thread), waits with `interruptShouldThrow` false, JNI `MonitorEnter`, synchronized natives. Their callers take the monitor for held.
6. **The interpreter's `monitor-enter`** uses an entry of its own that says "acquired" or "not acquired". With an app frame on top a stopping thread gives up and doesn't own the monitor. In a shared frame it goes on waiting, unless it is chosen to break a deadlock (below).
   The reacquire inside `Object.wait` (`Lock<kForWait>`) never gives up: its caller needs the monitor to go on.
7. **Uninterruptible waits in `java.util.concurrent`.** Called straight from an app frame, with nothing but `java.util.concurrent.locks` and `Semaphore` frames between: the thread leaves at the next kick, through `cancelAcquire`; no shared code depends on the result, as in rule 6. Called from
   shared code: it goes on waiting, since `LinkedBlockingQueue`'s signals and `ThreadPoolExecutor`'s bookkeeping go through the same acquire and leaving there breaks what other apps share. It leaves only when the lock's owner is a thread that has ended, or when it is chosen to break a
   deadlock. The reacquire of a condition in shared code never leaves; a writer there that waits for readers stays and is reported as left over. After the deadline `awaitUninterruptibly`, `CompletableFuture.join`, `Phaser` and `StampedLock` leave as their
   interruptible variants do. An idle worker of an app's own `ForkJoinPool` leaves through the pool's deregistration.

**Breaking a deadlock.** Only after the deadline, and only by the kick, with all threads suspended and the thread list lock held, so that every owner it reads is alive and the picture is one moment's. It suspends only when a stopping thread is blocked in a wait without a time limit. A thread
waits for the object of `GetMonitorEnterObject` (marked first during concurrent marking, as `R/monitor.cc:1387-1393` does), or, when `acquireQueued` or `doAcquireShared` is parked on top of its stack, for the synchronizer in its `parkBlocker`;
a timed acquire doesn't count, and an interruptible one without a time limit counts only when its thread isn't stopping (`LinkedBlockingQueue.put`). A closed cycle can't end by itself,
whoever is in it: another app's thread too waits there for good. One stopping thread of the cycle that isn't held by rule 2, in a wait that may give up (rule 6 or 7), is told to leave. The order holds for that one wait: it is gone when the wait ends in any way, and nobody else in the cycle gets one while it
is open. The next kick looks again. A cycle without such a thread is left alone, and so is an open chain: its last owner may still go on.

A thread never ends holding a monitor: popped frames release theirs, and `Thread::Destroy` releases JNI's. That is why a monitor needs no rule for an owner that has ended, and it must hold: a thin lock keeps only a thread id, which the next new thread gets. :=MA3::T5=: tests it after
every case. The storm of 2026-11 left such a monitor (`notes/multi-app-support/findings-runtime.md`, the paragraph on `System.getProperties()`); rule 3's `monitor-exit` is thought to be the cause, unproven.

**Shared initializers that run app code.** `LogManager`'s creates the class named by a system property from the context class loader (`L/ojluni/src/main/java/java/util/logging/LogManager.java:575-592`). With `-Xone-process` such a class is initialized before any app starts, or takes
no app class. :=MA3::T5=: lists them in libcore and api-impl.

**A run's thread runs no other run's code, and runs share no app class.** Today the workers of a shared pool take the group of whichever app made the pool grow, so a stop of that app would pop another app's frames there, and an exception would end the wrong app.
:=MA3::T7=: gives each app its own pools before anything stops threads outside a test; the threads of pools that stay shared are made in the system group and run no app code.
A context for another package with its code (`createPackageContext`, `CONTEXT_INCLUDE_CODE`) gives the class loader of that package's one record, so two apps share its classes, statics and locks when both use it. On Android each process has its own
copy. :=MA3::T7=: gives each run its own loader for each package whose code it loads.

**Locks left held.** Because no `finally` of app code runs, an app frame popped between `lock()` and `unlock()` leaves its lock held. Every `java.util.concurrent` lock that apps share is a private field of shared code, whose own `finally`
does run (a grep of libcore, okhttp, conscrypt, icu4j, apache-http, bouncycastle and api-impl for the lock classes, `recon/review1-art-b.md`). Pool threads run one app's code only (:=MA3::T7=:). So a lock left held is the app's own, and only its threads wait for it: rule 7 lets them out. No lock is
released by force. :=MA3::T6=: checks the grep and adds the case; if it finds a lock that apps share and app code can take, it stops and reports.

**Other ways out.** A thread an app's thread makes in a group without a tag (`group.getParent()` is public) keeps its creator's tag and domain; libcore's own threads
opt out through a hidden constructor. `Thread.start` in an ended run throws, an attach to it fails. A stopping thread's end calls no uncaught handler. A thread in a native call
(a socket read) stays until the call returns: a limit until :=multi-app::MA4=: shuts descriptors down.

**Threads left over, and what they hold.** Three kinds stay: one in a native call, one held by a shared initializer or by a wait that must not give up, and one in a shared loop that never blocks and calls no app code. Such a thread keeps the locks it holds. When one of them is shared
(an app frame in `synchronized (shared)` around a socket read), another app that needs it waits for good: a present limit, and the reason why :=multi-app::MA4=: shuts descriptors down and then lets Dine quit with a report when another app really blocks (answer 27). A thread left over is logged with its name, its
place and the shared locks it holds.

JNI: an app's own native code that runs on after a stop (Linux only) gets errors that are logged and otherwise ignored.

### The end of a run, in one place

`ATLLoadedApp.end(reason)` over C's `atl_app_end`: finished, exited (status), failed (code, details), closed from outside. The first caller decides the reason. Every later caller on a thread of the run is marked stopping too, or never
returns; one on another thread returns at once. It also works for a run that
has no record, group or loop yet: an `ending` flag in `struct atl_app` under `insets_lock` is checked at each step of the start, and a start that finds it goes to the end instead of on (no `exit(1)`).

1. On the caller's thread: the host hears `ending(app)` and its window closes. A caller on a thread of the run that failed is marked stopping before `end` returns, so
   nothing of the app runs after it.
2. The rest runs on a worker thread of no app, one per ending run, so a slow end never delays another app's. `System.exit`: the app's own shutdown hooks, up to 5 s,
   started by a thread with the run's tag, since `start()` and `run()` are app code; the worker only waits; its caller waits for them,
   as in Java, unless an app frame of it holds a shared object's monitor, or a shared frame lies between two app
   frames of it (a lambda in `computeIfAbsent` of a shared map) and may hold a lock: then it is popped at once; a crash, `halt` and `killProcess` run none.
3. The stop with its kicks. Beside it the C services end (`end_services`: some of them hold threads the stop wants), and the run's pools and channel groups (`CleanupDomain.closeServices()`, :=MA3::T7=:: a handler in `epoll_wait` leaves only through it). It can hang on a lock that a left-over thread holds: a thread of its own, with a deadline.
   Steps 4 to 6 start when the run's threads are gone, after 7 s at the latest; the slow kicks go on beside them.
4. Java cleanup (`ATLShell.appEnded`, codecs, tracks, audio focus, Loopers) with a deadline, after the stop, since the app's threads may hold the locks it takes. One that doesn't end is logged and left; it blocks nobody else.
   Once the run's threads are gone, `CleanupDomain.cleanUpEnded()`, which has a thread of no app run the finalizers left, and `ThreadGroup.destroy()`; without them the run stays in memory (:=MA3::T8=:).
5. The records window is closed by the app's main thread as its last act. When that thread never returns, the surface is detached under a lock that every reader takes, and queued UIKit blocks keep it alive.
   A failed run's host hears `failed(app, failure, report)` before all this, as soon as the report is written.
6. The host hears `ended(app, failure or NULL, status)`. The listener is copied into `struct atl_app` (today it points into memory that the main thread's return frees). Threads left over are logged with what they hold.

The gtk build ends its app on its GTK thread as today.

### C after a failure

`exit_on_exception`, one-process: clears the exception; dispatches to the app's uncaught handler; when that didn't end the run, ends it itself (A01, also when the handler returned or
threw); returns with the thread marked stopping. On a Java thread whose own or default handler returns, the app goes on, as on Android. A handler that ends the run itself is A03.
Each app has its own `atl-device` thread, in its thread group (:=MA3::T22=:): its jobs post to the app's `MessageQueue`, whose monitor the app can hold for good, so a hang or a failure there is that app's alone. In the per-process mode the process ends with 10, as today.

C then goes on as if Java had returned:

- The generated `jc_*` wrappers of methods and constructors return 0 or NULL on a stopping thread without entering Java. Wrappers of fields run no app code: they work on, and give 0 for a NULL object.
- `atl_app_of` gives `atl_app_current()` when it finds nothing.
- The `ui` slot's shared callers and the records backends ignore a NULL view, and calls for a closed window.
- Every site that uses a result, and raw JNI on one, is guarded: the list is in `recon/atl-c-exceptions.md` and `recon/review1-atl.md` finding 1.

### Failures

- One shared C module, `S/shared/failure.{c,h}`: the codes, their texts in English and Spanish, the report. Dine and the gtk window take their texts from it.

| Code | Failure |
|---|---|
| A01 | uncaught exception |
| A02 | out of memory |
| A03 | the app's own crash handler ended the app |
| A04 | JNI misuse (CheckJNI) |
| A05 | too many native references |
| A06 | a finalizer over its limit |
| A07 | not responding, closed by the user |
| A08 | a start that never finished, closed by the user |
| A09 | needs native code that isn't there or can't run here |
| A10 | couldn't be started (its package can't be loaded) |
| D01 | the whole VM is stuck |
| D02 | an exception on a thread of no app; the apps go on |
| D03 | the VM couldn't be made, so no app can run (:=MA3::T20=:) |

  :=multi-app::B1=: adds its own. A code never changes its meaning.
- D02 never ends an app, and no shared service dies of it silently: the loop of a thread that every app needs (ART's daemons, the kick thread, a pool that stays shared) catches the failure and goes on, or the thread is made again. Where
  neither works, Dine quits after the report, as with D01. The same D02 again within a short time only counts up in the log line, with no new report and no second window. The per-process mode ends the process, as today.
- A report is a text file `<prefix>/reports/<time>-<code>-<package>.txt`: code, app, package, version, time, thread, the stack
  trace, the threads for A06 to A08 and D01. The newest 20 stay.
- Both modes make reports: ATL sets libcore's hook (:=MA3::T8=:) in both, so a crash on any thread of a per-process build is seen too. Only a bare `dalvikvm` has no hook.
- A dev build and every Linux build print one line, `atl: app failed: <code> <package>: <summary>`. It is one of the harness's `FAULTS`, so a
  suite fails on it unless the row expects it. The per-app default handler prints Android's own block, `FATAL EXCEPTION: <thread>`.
- Which failure shows what, and where, is one Swift function in Dine (answer 1).

### ART errors

Each is ended at its source, not in the abort hook, where locks are held (`recon/art-fatals.md`). ART reports it through one
embedder hook that only queues the report for the end above.

- Global and weak references (only with `-Xone-process`): every entry has an owner; a run may hold 51200 of each kind, Android's limit per process. The shared tables get 1048576 entries (16 MB of address space each; only
  touched pages cost memory). At the limit the hook is called once per run, after the table's lock is released, and the offending thread is marked stopping at once; the reference is
  still handed out, so no caller sees a null it doesn't expect. (Past twice the limit JNI's own functions give NULL to a thread that is already unwinding: a native loop must not fill the shared table.) Holes are used before the table counts as full. Entries of no app have no limit. An ended run's entries stay until :=multi-app::MA4=: frees them:
  a limit of this stage, room for about 20 leaking runs in one process.
- CheckJNI: the abort hook ends the app of the failing thread; on a thread of no app the error is reported (D02), the failed call gives 0 and the VM goes on. The few callers that carry
  on with bad data after the hook returns get a return. Without CheckJNI (release builds) `DecodeJObject`'s and `AbortIfNoCheckJNI`'s errors go to the same hook.
- `SuspendThreadByPeer`: its timeout is no longer fatal. Suspend-all on Apple waits on an address with a timeout instead of
  spinning, and logs who isn't suspended, as Linux does. `NanoTime`, `MicroTime` and `MilliTime` become monotonic on Apple; `InitTimeSpec`'s absolute wall time stays, `TimedWait` needs it.
- Finalizers (only with `-Xone-process`): a watchdog per `CleanupDomain`; over the limit the app ends with A06.
- A zip with a broken dex no longer writes through a null pointer; a negative thread stack size counts as 0, the default.

### Watching for hangs

`S/shared/watchdog.c`, only in the one-process mode: a native thread that never attaches to the VM. It sleeps unless an app on screen has an unanswered input or start.

- Each input posted to an app's loop (touch, key, Back, text, scroll, click, dialog and menu answers) counts up when posted and when done, refused or dropped. The watched value is the age of the oldest unanswered
  one, and it starts anew whenever one is answered, so a slow app under a long drag isn't hung.
- On screen is a flag of the host, set on the caller's thread when it shows or hides the app's window or asks for the task's move; the app's own `task_front` changes only when a hung main thread runs.
- Time is counted in ticks of 250 ms, not by a clock: when iOS suspends Dine or lldb stops it, no ticks pass. A tick that comes more than 1 s late
  starts the count again. With a debugger attached (`P_TRACED`; `TracerPid` on Linux) nothing is reported.
- When an app is over half its limit, a VM-attached thread of no app is asked to answer. If it doesn't within the limit, the VM is stuck:
  the event is `vm_stuck`, not `hung`. Before the VM exists only the start is watched.
- Events go to the host's listener on the watchdog's own thread. Closing a hung app is `ATLLoadedApp.end` through the end above.
- On Linux the one-process cli prints them and takes the answer as a command; the limits are settable in builds with test hooks.

### libcore's values per app

With `-Xone-process`, an app's own values live in `CleanupDomain`, beside the hostname verifier. Threads of no app share values of their own from the first run on; until they set one they read the VM's. The groups, with
readers and writers in `recon/libcore-statics.md`: uncaught handlers; Locale and TimeZone with ICU's copies; system
properties (each app starts with a copy, its `java.io.tmpdir` is its cache dir); URL, socket, cookie, proxy, response
cache and authenticator defaults; SSL context, factories and Conscrypt's caches of them; the network security policy; shutdown hooks and
`DeleteOnExitHook`; the common pool, `CompletableFuture`'s delayer and the default channel group; HttpURLConnection's connection pool and okio's timeout thread, since both close sockets that an app's own `SocketFactory` may have made;
`java.util.prefs`' event queue and thread. The security provider list: an app's changes are its own, on top of the VM's list, to which ATL adds its provider. Native ICU's default locale stays the VM's:
an app's `Locale.setDefault` doesn't touch it, and its native readers get a locale passed. ART's target SDK, package name and data dir are looked up through the thread's group.
A value that is one static reference is marked with `@AppStatic` (:=MA3::T15=:): ART gives each run its own; a table is a `PerApp` (:=MA3::T7=:).

### Windows in Dine

- One queue, `DineWindows`, in its own `UIWindow` above the apps and below the debug blank window: crash, hung, stuck; the install
  questions of :=atl-port::M8a=: join it.
- `RunningApp` gets a state (starting, running, stopped with its failure). :=atl-port::M8a=: builds the list's rows from it.
- The stuck window makes no call into ATL or the VM.

## Rejected

- Parking a thread at a deadline (`design.md`): it holds its locks and memory for good.
- An uncatchable marker class for the exception: `d8` writes `catch (Throwable)` with the same handler type as `finally`
  (checked with `d8` and `dexdump`, 2026-12-26), so the class can't tell them apart. The thread's state can.
- Throwing out of `LockSupport.park`: `ConditionObject.await` has no handler around its park, so a dead node would stay in a condition queue
  other apps use (`AbstractQueuedSynchronizer.java:2059`).
- Handling ART's fatal errors in the abort hook: `abort_lock_` and often other locks are held there.
- Early returns at all sites of `exit_on_exception`: each leaves C state half done (`recon/atl-c-exceptions.md`).
- A watchdog in Java: it stops with the VM.
- Releasing `java.util.concurrent` locks by force, after a look through the heap or by counting them: the only locks left held are the ended app's own.
- Each waiting thread judging by itself whether its lock is lost: it reads the owners one by one while they change, and a monitor's owner may be freed meanwhile.
- A list of ended apps in ART, by address: it could take a later run for an ended one.
- Every `jc_*` wrapper returning 0, fields too: a NULL root view then crashes on UIKit's thread (`S/backends/ui/uikit/view.m:1117`).

## Facts (checked 2026-12-26 by reading, unless a command is named)

- The switch interpreter polls `ObserveAsyncException` before every invoke, at `monitor-enter`, `monitor-exit`, `throw` and `goto`
  (`R/interpreter/interpreter_common.h:146`, `interpreter_switch_impl-inl.h:758,772,911-951`), and `Monitor::Wait` does (`R/monitor.cc:1262`).
  Compiled code doesn't. The handler of a `synchronized` block covers its own `monitor-exit` (`dexdump`), so a stop raised there must not run it again.
- Backward `if-*` and `switch` branches don't poll, only allow suspension (`HandleBackwardBranch`, `:288`): `do { i++; } while (i != -5)` compiles to such a loop with no `goto` (`d8 --release`, `dexdump`).
- `Monitor::Wait` makes its `InterruptedException` in C++ (`R/monitor.cc:892`), and natives throw `InterruptedIOException` (`L/luni/src/main/native/libcore_io_Linux.cpp:239`, `io_util.c`); the rest of libcore uses the `throw` instruction.
- The class linker waits through `Monitor::Wait` with `interruptShouldThrow` false and loops until the state changes (`R/object_lock.cc:37`, `R/class_linker.cc:4501-4511,5478-5500`).
- `VisitMonitors` iterates a vector from which `DoMonitorExit` erases (`R/interpreter/lock_count_data.h:57`), so `UnlockHeldMonitors` is unusable for methods that count locks. `DoMonitorEnter` takes a pending
  exception as "entered" and exits again (`R/interpreter/interpreter_common.h:76-82`).
- Static pools whose workers take their creator's group: `ForkJoinPool.common`, `CompletableFuture`'s, the asynchronous channels' two (`sun/nio/ch/ThreadPool.java:93`, `SimpleAsynchronousFileChannelImpl.java:44`), okhttp's and okio's (`recon/libcore-statics.md` section 9).
- A package that is only loaded (`createPackageContext`) has an `ATLLoadedApp` too, and `CleanupDomain.of` prefers its loader's domain when that isn't null (`J/android/atl/ATLClassLoader.java`).
- `createPackageContext` with code takes `app.class_loader` of the package's one record (`J/android/app/ContextImpl.java:283-286`, `ATLLoadedAppManager.java:22-42`).
- `ObjectLock` and `JniMethodStartSynchronized` go on as if the monitor were held (`R/object_lock.cc:26-34`, `R/entrypoints/quick/quick_jni_entrypoints.cc:82-85`); a pending exception there is fatal.
- `Monitor::owner_` is a raw `Thread*`; `Monitor::Lock` reads it after another thread may have ended (`R/monitor.cc:476`). Thread ids are given out again, lowest first (`R/thread_list.cc:1545`).
- `AbstractInterruptibleChannel.begin` looks at the interrupt flag once, before the operation; the flag alone doesn't end a read that has begun.
- `Runtime.exit` calls `hook.start()` on its caller (`L/ojluni/src/main/java/java/lang/Runtime.java`).
- Java's `Thread.interrupt()` runs `blocker` code on the caller, under `blockerLock` (`L/ojluni/src/main/java/java/lang/Thread.java:942`).
- `acquireQueued` serves `acquire` (`AbstractQueuedSynchronizer.java:1223`) and the reacquire of every `await` (`:2000,2063,2106,2148,2194`).
- `Object.wait` takes its monitor back through `Lock<kForWait>` (`R/monitor.cc:901`).
- `Thread.init` takes any group the app passes; the app's group sits under the root group (`J/android/atl/ATLLoadedApp.java:129-132`).
- A thread's tag comes from its `ThreadGroup.embedderTag` (`R/thread.cc:4366`); `R/art_embedder.h` is the C API.
- Uncaught exceptions of Java threads reach `Thread.dispatchUncaughtException` from `R/thread.cc:2568`. The built-in default handler prints
  and calls `System.exit(10)` (`L/ojluni/src/main/java/java/lang/Thread.java:1854-1861`), which runs the hooks: :=bug-tracker::ART-38=:.
- `Runtime.exit` holds the `Runtime` monitor and the VM-wide `shuttingDown` through every hook (`Runtime.java:139-172`). `Process.killProcess` is
  `System.exit(0)`. ATL ends the process itself through `atl_exit` (`S/shared/startup.c:334`), also `System.exit`.
- `exit_on_exception` is `S/api-impl-jni/util.c:178`. If the handler throws, the exception stays pending there. No call site holds a C lock.
- `atl_app_end` (`S/shared/app.c:170`) ends services and quits the main loop; it stops no thread, doesn't run `ATLShell.appEnded`, and queued work of a loop that quit is
  never run or freed.
- The cli host refuses `-c` with more than one app (`S/backends/host/cli/main.c:345`); its commands name no app.
- `AddGlobalRef` is fatal after it dropped its lock, `AddWeakGlobalRef` while it holds it; the tables hold 51200 entries of 16 bytes
  and never move (`R/jni/java_vm_ext.cc:69-71,701-740`).
- A larger table fits: an index has all bits of a reference but 4 (`R/indirect_reference_table.h:335-348`), the cap is 128 MB (`indirect_reference_table.cc:79`). "Must fit in 16 bits" beside `kGlobalsMax` no longer holds: :=MA3::T9=: corrects the comment.
- VM options come from two places: ATL's `S/shared/startup.c:216-233` (Linux) and `native/artbridge/artbridge.cpp:139` (iOS). `ignoreUnrecognized` is false, so an ART that doesn't know an option refuses to start.
- Present defect: a package starts once per VM (`J/android/atl/ATLInstaller.java:491-494`). :=multi-app::MA4=: removes it; no code or test of this stage may rely on it.
- Nothing in Dine or ATL acknowledges a touch, a key or Back. UIKit's thread makes no JNI call and never waits for an Android one; Android
  threads wait for it in two places (`S/backends/ui/uikit/view.m:1445`, `dialog.m:545`).
- `ui_window_close` ends an app after its last activity (`S/backends/ui/records/ui.c:399`), so an app ends when its last activity finishes. On Android its process, threads and services go on: a present limit, not decided here; :=MA3::T12=: files a ticket (owner :=multi-app::MA8=:).
- Highest ticket codes in use: ATL-478, DINE-22, ART-53, TOOL-55.
- Baseline of the unedited tree: `out/handoff/ma3-b1/baseline/` (counts in "State").

## Unverified (the task that meets one checks it and records the answer)

- Popping itself, and each rule of the stop: only read, never run (:=MA3::T5=:, :=MA3::T6=:).
- JNI `MonitorEnter` held across a pop; okhttp's and okio's wait loops (:=MA3::T6=:).
- Which shared classes besides `LogManager` run app code or block in their initializer (:=MA3::T5=:).
- The cost of the search for shared objects on the phone (:=MA3::T5=:).
- Whether the phone's build uses the read barrier (:=MA3::T5=:).
- What finalizers of shared classes do when they call an app's override (:=MA3::T8=:).
- That no shared object hands app code a `java.util.concurrent` lock: a grep for the lock classes, nothing run (:=MA3::T6=:).
- That iOS delivers no ticks while Dine is suspended and one late tick after it (:=MA3::T17=:).
- That every Android crash site of `recon/anticipator.md` section 4 really ends an Android app (:=MA3::T14=: reads `ViewRootImpl`).
- The effect of the larger reference tables on memory and time (:=MA3::T9=:).
- That a helper process can show the gtk crash window when the app was started from the menu (:=MA3::T19=:).
- The time real apps need to start on the phone (:=MA3::T20=:).

## Rules every task follows

- `/static/projects/mine/dine/CLAUDE.md` in full, `.orchestrator/main-ma3-b1/common.md` "Deciding" and "Checkout, builds, phone", and
  `.orchestrator/main-ma3-b1/answers.md`, which wins over this plan where they differ (tell the orchestrator).
- One checkout. No git writes. The orchestrator hands out three locks, one task at a time each: the Linux ATL builds, the ART build and its install, the phone.
  After a Linux ATL build comes `tools/dine ios build-atl`, before phone work `tools/dine ios run`.
- Speed: the phone's numbers decide. A game runs on the PC, so its timings are hints, marked "game running", and never pass or fail a task; counts that don't depend on load (instructions, allocations) may be compared there. A task that needs the phone only for its speed step
  asks the orchestrator for it. A suite that fails on the PC by a timeout alone is rerun before it counts as a failure.
- What only the one-process mode needs is off, or free, without `-Xone-process` (the table in the Approach). A part that can't be: stop and ask.
- Never two Linux ATL builds at the same time.
- A present limit is written down as a limit, with the stage or ticket that removes it, never as a design; no code or test depends on it. `design.md` changes only for what is built and proven.
- After phone work: `tools/dine dbg start-server; tools/dine dbg fresh; bash .orchestrator/main-ma3-b1/blank.sh`. Never lock the phone, never change its
  brightness. A certificate prompt is answered no and reported.
- License: only AOSP (Apache), MIT, BSD or public domain code comes in; ported AOSP code gets its row in `licensing/AOSP.md`. Never open upstream ATL's GPL code
  or pre-rewrite versions in git history.
- C calls Java only through `jc_*` (`S/jni_calls/jni_calls.list`). UIKit's thread never waits for an Android thread.
- The one-process mode is never written as an iOS feature. The per-process mode keeps its behaviour, except what the answers change.
- A test counts only after a run where it fails without the change; name that run in the result file. Each changed old test is listed with its answer number.
- After adding or fixing tests: `--update-expectations`, with a reason per changed entry.
- Long runs go to the background, independent suites side by side (`out/handoff/ma3-b1/linux-all.sh DIR` runs all Linux ones). Nothing heavy beside a phone suite.
- A workaround is not taken: stop and ask the orchestrator. Defects outside the stage get a ticket.
- Code comments: `~/.claude/rules/comments.md`. Notes cite IDs as `notes/README.md` says.

## Tasks

Order: :=MA3::T1=: first, alone. Then two lanes: :=MA3::T2=:, :=MA3::T3=:, :=MA3::T10=: (dine-atl, harness) and :=MA3::T4=:, :=MA3::T5=:, :=MA3::T6=:, :=MA3::T7=:, :=MA3::T8=:, :=MA3::T9=: (dine-art). :=MA3::T11=: after :=MA3::T4=: and :=MA3::T10=:, beside the dine-art lane. :=MA3::T23=:, then :=MA3::T19=:, then :=MA3::T24=:, after :=MA3::T11=:, beside the dine-art lane. :=MA3::T22=: after :=MA3::T8=:, :=MA3::T9=:, :=MA3::T11=: and :=MA3::T19=:. :=MA3::T12=: after :=MA3::T3=:, :=MA3::T7=: and :=MA3::T22=:. :=MA3::T13=: after :=MA3::T12=:.
:=MA3::T14=: and :=MA3::T17=: after :=MA3::T13=:; :=MA3::T15=:, then :=MA3::T16=:, after :=MA3::T13=:; :=MA3::T18=: after :=MA3::T17=:; :=MA3::T25=: after :=MA3::T16=:. :=MA3::T20=: after all of them; :=MA3::T21=: last. :=MA3::T8=: also comes after :=MA3::T3=: and :=MA3::T10=:: it edits harness files of the other lane. The locks come before the lanes: a task that needs one another task holds waits for it. A new ART is installed only while no suite of the other lane runs.

### T1: Speed before the first edit

Repos: superproject (a benchmark under `tests/`). Holds the ART lock and the phone.
1. A small dex benchmark for `dalvikvm` and Dine's dev control `art` verb: interpreter loops (`while`, `do`/`if`), `synchronized`, `ReentrantLock`, `System.getProperty`, `Locale.getDefault`,
   `NewGlobalRef`/`DeleteGlobalRef`, GC pauses (`VMDebug.getRuntimeStat`) under an allocating load. Each runs under a minute, five times, median and spread.
2. Numbers of the unedited tree, on the phone first; on the PC counts of instructions and allocations where they can be had, for the per-process mode's "costs what it costs today". Start times of the bundled apps from the phone's log.
Done when: the numbers are in the result file with the commands to repeat them, and two runs on the phone agree within their spread.

### T2: The one-process mode as a build property

Repos: dine-atl, superproject. Holds the Linux ATL build lock.
1. `process_mode` and the table of supported modes, as in the Approach; `ATL_ONE_PROCESS` in C; a native for Java.
2. The one-process cli always passes `-Xint -Xusejit:false`; the per-process cli refuses a second app with a message that names the other build. `atl_app_take_attaches` is called only in the per-process mode.
3. `atl-headless-one` in `tools/libexec/build-linux-stack.sh`, after `atl-headless`, in the default list. A native build that compiles no Java needs a switch (`meson.build` skips Java only for cross builds). `RUN_FROM_BUILDDIR`
   reads `api-impl.jar`, `test_runner.jar`, `res/framework-res/framework-res.apk` and the library from the working directory: links to the headless build's.
4. `framework --one-vm` runs on it; the harness's freshness check (`_test_harness`, `require_fresh` in `tools/py/dine/cli.py`) covers it and the jars it links. `tools/dine` help, `CLAUDE.md`, `README.md`, `dine-atl`'s docs.
5. Ticket: gtk in the one-process mode (answer 10).
Done when: all three Linux builds and the iOS one build; a test reads the mode in C and Java on each; gtk as one-process fails to configure with the message; all Linux suites at the baseline's counts.

### T3: Two apps driven by the harness

Repos: superproject (`H`, `tools/py/dine`, `D/Dev`), dine-atl (`S/backends/host/cli`, `I`). Holds the Linux ATL build lock, then the phone.
1. One-process cli: `-c` with several apps; a line `@<n> <command>` goes to app n (from 1), a line without it to app 1. A line per event with the app's package: started, ended with its status. The exit status is that of the first
   app that ended with a status other than 0.
2. `Scenario`: several `Start`s, `on(n, step)`, all APKs built; a target `headless-one`, run by `tools/dine test interpreter --one-process`, with its own expectations; the one-app rows run on it too.
3. iOS: the dev control's verbs take an app; a verb `apps` lists the running ones.
4. Rows with two apps that both work, on headless-one and iOS: each gets its own commands, and one ends normally while the other goes on.
Done when: the rows pass on both targets with a mutation run (a command sent to the wrong app); the per-process suites and `framework --one-vm` at the baseline's counts.

### T4: A run and its threads

Repos: dine-art, dine-atl (`ATLLoadedApp.java`, `S/shared/startup.c`), superproject (`native/artbridge`). Holds the ART lock and, for the ATL part, the Linux ATL build lock.
1. The VM option `-Xone-process`: ART, libcore's `static final`, `S/shared/startup.c` and `native/artbridge` pass it. A build of ATL that passes it needs the new ART first.
2. The run's `CleanupDomain` made with its group in `ATLLoadedApp`'s constructor, before the tag. `ATLClassLoader.domain` is still set in `start`: a package that is only loaded leaves its classes' objects with the app that uses them.
3. The ended flag; the tag written under the thread list lock for new threads, attaches and `art_join_thread_group`, then the flag read; a new thread's check before its `run`; the creator's tag and domain in a group without one; the hidden constructor for libcore's own threads.
4. `art_stop_app` as far as marking and refusing goes, `art_app_threads(...)` (names of those left), `art_thread_is_stopping()`, `art_stop_current_thread()` in `art_embedder.h`.
5. A test directory in `dine-art/tests/` that `tools/dine test runtime` runs, two runs in one VM: a `Thread` object made before the end and started after it; a subgroup made before the app's start; a thread in `group.getParent()`; threads that start
   threads, attaches and joins in a loop while the run ends; an object of a class from a package context is finalized in the app that loaded it.
Done when: these pass with a mutation run each (the check before `run`, the tag's lock, the creator's tag, the refusals); without the option `art_stop_app` refuses and threads start as today; `test runtime`, `framework` and `interpreter` at the baseline's counts; `tools/dine ios build-art` and `build-atl` build.

### T5: The stop in the interpreter and monitors

Repos: dine-art. Holds the ART lock, and the phone for its speed step.
0. Before code: the relayed consilium. Its plan holds a table, each rule against each place a thread can be in (running, sleeping, waiting, parked, entering a monitor, in a native, in a channel, in an initializer; app or shared frame on top; before and after the first second and the deadline), with what the
   kick does and which test shows it. A reviewer reads it, then the orchestrator.
1. The checkpoint with the stopping flag and "Held or not"; the kicks with their three phases, native steps only, a helper per `blocker`; the decision in `ObserveAsyncException` and on entry to an app frame.
2. Rules 1 to 6 of "The stop", "Breaking a deadlock" for monitors, no uncaught handler for a stopping thread, and the throw replacement at instructions, natives and `Monitor::Wait`. For a frame that counts locks: `CheckAllMonitorsReleasedOrThrow` releases them, then
   the `ThreadDeath` is set again. For the others the pending exception is set aside around `FindLocksAtDexPc`. `Monitor::Lock` no longer reads an owner that may be gone.
3. The shared classes of libcore and api-impl whose initializer can run app code or block, listed; each is initialized before the first app or takes no app class. One in api-impl: ask the orchestrator for the ATL build lock.
4. Tests in :=MA3::T4=:'s directory. Threads of app one in:
   - wait; sleep; both loop shapes; `catch (Throwable)` and `finally` loops; `invoke-polymorphic`, `VarHandle` and `invoke-custom` in a loop; reflection, a proxy and a method handle between; an app initializer;
   - a deadlock of two threads on `synchronized`, one of two `Vector`s that call each other, a cycle of three; two threads that trade two locks quickly past the deadline (no deadlock: neither is chosen); a recursive lock held by two frames; unbalanced locks (smali);
   - a block on a shared object that ends, that calls a method that loops, that waits and catches, that throws and catches, that enters a second contended monitor, that never ends, that makes a thousand invokes; that already sleeps or waits when the stop comes, and one that reads from a channel past the deadline; on an object in a shared static map; the own-thread stop inside such a block;
   - app code without a poll of its own under a shared loop: the endless stream of rule 3, a `HashSet` filled from an endless app iterator;
   - a cycle that app two's thread closes; one with a member in a shared initializer; an order to leave that arrives as the lock comes free: a later wait for the same lock isn't cut;
   - a `CyclicBarrier` reached after 2 s in a block on a shared object: the barrier breaks;
   - a shared `wait` whose reacquire is contended past the deadline; the first use of a shared class while app two holds `synchronized (SharedClass.class)`; a synchronized native and a JNI `MonitorEnter` contended by app two;
   - a `Thread` subclass whose `interrupt()` loops, a channel whose `implCloseChannel` never returns beside a second one: this run's other threads and a second run's stop still end;
   - an app frame in `synchronized (shared)` around a native read: the thread is left over and logged with that lock (what app two then sees is the limit named above, not asserted);
   - a wait for a shared class that app two initializes, one it verifies.
   After each: the threads are gone, no app `finally` ran (except inside rule 1's blocks), no thread ended holding a monitor (a test native looks through the heap's lock words and the monitor list), app two uses the same objects and classes, no `FATAL EXCEPTION` block.
   Shared initializers have results of their own: one that already sleeps when the stop comes ends normally and the class works for app two; one that calls app code which returns, the same, and the thread is gone afterwards; one that never ends: its thread is left over and named, the stop and the end still finish, app two works without that class;
   `LogManager` with an app's manager class: the initializer never runs app code.
5. **The same code again:** stop a run, start the same dex as a new run while app two goes on, ten times; the new run works fully and is never stopped by the old one's end, also when a thread of the old run is still blocked in a native call.
6. The storm of `tests/probes/multi-app` with the new stop: 100 rounds, no broken shared state, no monitor without a living owner (`rc=` lines, not the exit status).
Done when: these pass on Linux, and a mutation run per rule fails its case (at least: the handler skip, the monitor release, the replacement, rule 1 with its own-thread exception and its search through a map, rule 2, `ObjectLock` giving up, rule 6, `kForWait`, the second look of a cycle that isn't one, the `if-*` poll, the decision at `invoke-polymorphic` and on entry, the look before the first interrupt, `Monitor::Wait`'s poll in rule 5, one helper per run instead of per blocker, the order's binding to one wait, the second per thread, Java's `interrupt()` in the kick, the deadline, the kicks after it); :=MA3::T1=:'s interpreter
numbers on the phone unchanged beyond their spread; `tools/dine ios build-art` builds; the search for shared objects and the look for held monitors are measured on the phone, and above 10 ms they go to the orchestrator. If a rule can't be made to hold: stop, report, no weaker rule.

### T6: The stop in `java.util.concurrent`, and locks left held

Repos: dine-art. Holds the ART lock.
0. The table of :=MA3::T5=: extended by the waits of `java.util.concurrent`, reviewed the same way.
1. Rule 7 and "Breaking a deadlock" for synchronizers: `acquireQueued` for `acquire` apart from the reacquires, `doAcquireShared`, their `Long` twins, `awaitUninterruptibly`, `waitingGet`, `Phaser`, `StampedLock`, `ForkJoinPool.awaitWork`. After a park, one helper asks
   whether the thread is stopping; only then does it look at its callers and for an order to leave. The kick reads the cycle from the suspended stacks, another app's threads included.
2. "Locks left held": the grep again, also for shared objects guarded by other means (`Semaphore`, own subclasses of the shared class). A lock app code can take and other apps wait for: stop and report.
3. The list of shared `catch (InterruptedException)` sites that swallow or repair (libcore, okhttp, okio, api-impl; a start is in `recon/libcore-statics.md` section 9 and `recon/review1-art.md`): each is read and noted with what happens to it in the first second and after.
4. Tests as in :=MA3::T5=:, with app two on the same objects: a frame of the ended run popped between `lock()` and `finally { unlock(); }`, with other threads of the run in `lock()`, `tryLock` with a time and a condition: all leave; a deadlock on two `ReentrantLock`s; the same two through shared code, and a cycle of three; a deadlock of one monitor and one `ReentrantLock`; a cycle that app two's thread closes; two threads that trade two locks quickly past the deadline; a condition's reacquire in shared code on a write lock that app two's reader holds past the deadline: it waits, then goes on; a `LinkedBlockingQueue` whose `takeLock` app two holds past the deadline while two stopped threads want both locks: no wake-up is lost; a condition queue; a
   `CyclicBarrier`; a `ThreadPoolExecutor` whose queue both use, each with its own workers; a stop while a shared lock changes hands in a tight loop; an app's own `ThreadPoolExecutor` and `ForkJoinPool`, idle and busy; `CompletableFuture.join`; `Phaser`; a timed wait.
Done when: these pass with a mutation run each (the look at the callers, the ended owner, the choice in a cycle, the reacquire, the kicks after the deadline and the first second among them); each kind of thread that can stay is named with its reason and ticket. The result file says whether an app can leave a lock held that other
apps wait for: that decides the lock part of answer 27 in :=multi-app::MA4=:, and goes into the stage's final report.

### T7: Pools and loaded code per app

Repos: dine-art, dine-atl (api-impl, tests). Closes the pool half of :=bug-tracker::ART-30=:. Holds the ART lock, and the Linux ATL build lock for api-impl.
1. Per app, in its `CleanupDomain`: the common pool, `CompletableFuture`'s pool and delayer, the default channel group, `SimpleAsynchronousFileChannelImpl`'s executor (its completion handlers are app code), okhttp's connection pool (`ConfigAwareConnectionPool.getInstance`, with its cleaner thread) and okio's timeout queue with its thread (`AsyncTimeout.head`): both close sockets of an app's own factory. A thread of no app uses the VM's. A call shuts a run's pools down.
2. Pools that stay shared run no app code and make their threads in the system group: `UNIXProcess`' reaper, Conscrypt's log thread. Each entry of `recon/libcore-statics.md` section 9 is read and put in one of the two groups, api-impl's own static executors too. The result says whether a queue in shared code still serves two apps after that; one that does is fixed here.
3. A class loader per run and package for `CONTEXT_INCLUDE_CODE`, kept in the run that asked, with that run's domain; the package's own run keeps its own. The own package answers with its context as before. The same for gstub.jar: `ATLGStub.Loader.SHARED` is one loader for all apps, whose classes the stop takes for an app's though two apps can share their statics and locks. Native libraries: ART's table is keyed by path and loader, so each loader binds the library again, but its
   C globals are shared and hold what the last `JNI_OnLoad` stored: a present limit with a ticket; no APK we have is touched.
   The rest of a foreign package's record (services, constructor caches, `Application`) is per run too, in both modes.
4. Tests, two runs in one VM: a package runs while another app loads its code: statics and locks are separate, and the end of either leaves the other working; each run's tasks run on threads with its tag, for each pool, whoever used it first; a stop of one run leaves the other's tasks in every pool running; without the option everybody gets the VM's pools; the storm of :=MA3::T5=: with pools.
Done when: these pass with a mutation run per pool and for the loader; `test runtime`, `package`, `framework` and `interpreter` at the baseline's counts.

### T8: Exit and uncaught exceptions in libcore

Repos: dine-art (`L`), dine-atl (`I/crash.py`), superproject (harness strings). Holds the ART lock.
1. One hidden hook the embedder sets, in both modes: an exit (status, whether hooks run) and an uncaught exception. Without it (a bare dalvikvm) today's paths stay, except that the built-in handler ends with `Runtime.halt(10)`
   (:=bug-tracker::ART-38=:) and prints Android's `FATAL EXCEPTION: <thread>` block. The name `hacky_uncaught_exception_handler` goes, in the same task from `I/crash.py`, `H/{apps,scenario,test_apps}.py` and `tools/py/dine/smoke.py`.
2. `Runtime.exit`, `halt` before the `shuttingDown` latch: in one-process an app's thread goes to the hook and doesn't return to app code; a thread of no app gets an `IllegalStateException` (answer 11). A hidden way for ATL to end the process for real, for `atl_exit`.
3. With `-Xone-process`, per run in `CleanupDomain`: the default uncaught handler, shutdown hooks, `DeleteOnExitHook`'s files.
4. With `-Xone-process`, `Cleaner`'s `System.exit(1)`, `Daemons`' `System.exit(2)` and the other `System.exit` calls of `recon/art-fatals.md` section 3 go through the run's failure.
5. With `-Xone-process`, a finalizer watchdog per domain, counting the time one finalizer runs, in ticks; the limit is Android's 10 s until :=MA3::T20=: measures it.
6. After a run's end its domain runs finalizers of shared classes on a thread of no app and drops those of app classes; `CleanupDomain.run` leaves `thread` clean when it is stopped, and no cleanup thread starts in the ended group: its references go to the other thread before anything is enqueued.
Done when: `test runtime`, `test unit`, `interpreter` and `apps` at the baseline's counts; a test with a mutation run for each of 2 to 6, among them an object of a shared class that becomes unreachable after the end; 3 to 5 also without the option, where today's behaviour stays.

### T9: ART's fatal errors

Repos: dine-art. Holds the ART lock, then the phone.
1. `art_set_failure_hook(...)` and the changes of the Approach's "ART errors"; with `-Xone-process`, an owner per entry in an array beside the table, changed under the writer lock; deletion counts for the entry's owner; the larger tables. Without it no array, no counting, today's table.
2. The callers that carry on after `JniAbort` (`recon/art-fatals.md` section 2): `CheckMethodArguments`, `CheckReferenceResult`, `CheckNoHeldMonitors`, `kFlag_CritGet`, `DecodeJObject`; `AbortIfNoCheckJNI`.
3. `SuspendThreadByPeer`; `SuspendAllInternal` on Apple with `os_sync_wait_on_address_with_timeout` and a wake in `PassActiveSuspendBarriers` that ignores errors (the counter is on the waiter's stack); the clocks.
4. `art_dex_file_loader.cc:447`; negative stack sizes; `Os.kill` of the own process on an app's thread ends the run.
5. Tests for each: with the option both tables with CheckJNI on and off; without it no owner array (its size is asserted), a full table is fatal as today, and as many instructions per `NewGlobalRef` on Linux as in :=MA3::T1=:, one test of the option aside; a leaking loop that goes on after the limit, a JNI error, a thread that stays runnable, the broken zip, the stack size. On the phone: suspend-all with a thread
   that stays runnable logs, waits without using a core, and goes on when it returns.
Done when: these pass with a mutation run each; `test runtime` on Linux and iOS at the baseline's counts; :=MA3::T1=:'s reference and GC numbers on the phone no worse beyond their spread.

### T10: Failure codes, texts and reports

Repos: dine-atl, superproject (`D/Dev`, `tools/py/dine`). After :=MA3::T3=:.
1. `S/shared/failure.{c,h}` as in the Approach: codes, texts in both languages, reports, the newest 20, the log line. Out of memory is found in the chain of causes. Missing native code: an
   `UnsatisfiedLinkError` from a library of the APK, or a library that isn't there. The report's memory is reserved ahead, so a full Java heap doesn't stop it. D01's report holds what is known without the VM: the
   apps, their states and the names of threads, which the caller passes in (:=MA3::T17=: connects it).
2. A dev control verb and `tools/dine ios reports` print the phone's reports.
3. Native tests: every code has both languages; the 21st report removes the oldest; a report with a broken text.
Done when: these pass with mutation runs.

### T11: C after a failure

Repos: dine-atl. "C after a failure" of the Approach, with one app. Needs only :=MA3::T4=:'s marking and :=MA3::T10=:; what needs the stop itself and :=MA3::T8=:'s hook is :=MA3::T22=:.
1. The check in `build-aux/jni_calls.py`'s output; `clear_app_exception`; `atl_app_of`; the guards of each listed site and of the `ui` slot; `atl-device` jobs with their run; the unchecked call at `S/shared/upcall.c:113`.
2. `exit_on_exception`, one-process: clears the exception, reports it with :=MA3::T10=:'s module, marks the thread stopping and returns. Until :=MA3::T22=: it is used only when the test hook of 3 is on; otherwise the process ends with 10 as today. It is one function: :=MA3::T22=: takes the condition away and adds the dispatch.
3. A test hook that makes the n-th upcall of an activity's start, stop, back, layout and input paths fail, run over every n; after the path the process ends in order.
Done when: that sweep passes on headless-one under CheckJNI, with the ART that is installed; a mutation run per kind of guard; the per-process suites and `framework --one-vm` at the baseline's counts.

### T12: The end of a run

Repos: dine-atl, dine-art (no `JNI_OnUnload` for an ended run's libraries), superproject (`native/artbridge`, `D`).
1. "The end of a run" of the Approach: every way to end goes through it, `ui_window_close`, `Instrumentation.finish` and `abort`, `Process.killProcess` and :=MA3::T8=:'s and :=MA3::T9=:'s hooks included. The end during each step of the start.
2. The leftovers of `recon/anticipator.md` item 1 that belong to an end (toasts, plain dialogs over other apps, pending UIKit work, `SoundPool`'s loads, receivers and installer callbacks of ended runs in `loaded()`); the ones that need the run's memory freed are named for :=multi-app::MA4=:.
3. The listener in `struct atl_app` by value, with `ending` and `ended` for `exited`; artbridge, `Navigator` and the cli host follow. The cli waits for `ended`, not for threads, so a main thread that never returns doesn't keep the process.
4. `atl_app_close(app)`, the cli's command `close`, and `RunningApp`'s state in Dine (starting, running, stopped with its failure).
5. The `exit(1)` calls an app can reach (`recon/atl-c-exceptions.md` section 4) become A10. The ticket on an app ending with its last activity (Facts).
6. The turns of `ATLTestHooks` that a run holds are given back at its end (:=bug-tracker::ATL-484=:).
Done when: an ended run of a real ATL app is garbage (its `CleanupDomain` and class loader, by weak references after a collection) but for what the test names, each with its owner; on headless-one and the phone an app that crashes, exits, or is closed at each step of its start ends alone while a second one goes on; two that end at once do; so does one whose second thread crashes during the exit hooks, or whose hook calls `System.exit`; an app that calls `System.exit` with a slow hook inside `computeIfAbsent` of a shared map leaves the map free for the other at once; an app with a looping `Thread.interrupt()` override doesn't delay another's end; an exit hook whose `start()` never returns: `ended` still comes; a hung cleanup of one doesn't delay the other's window; an app with a thread in a native read: `ended` comes and the thread is logged as left over with what it holds; mutation runs, among them the hooks started on the worker and the `System.exit` caller kept waiting inside the shared map. The per-process suites and `framework --one-vm` at the baseline's counts.

### T13: One app fails, the other goes on: rows, and the changed tests

Repos: superproject (`H`, `tools/py/dine`), dine-atl (`I`).
1. `FAULTS` stay for the whole log and know the `atl: app failed` line; a row names the lines and the code it expects from the app that is to fail, and a step checks that the other app still answers.
2. Rows on headless-one and iOS, each with a second app that must go on: every row of `I/crash.py`, `System.exit` with hooks (one that never ends), `halt`, `killProcess`, `System.exit` on a pool thread and
   under `finally`, a crash on another thread, one in the background with a dialog open, an endless loop at the end, too many references, a JNI error, a slow finalizer, missing native code, a failed start.
3. The crash APK also built under generated package names, for "twenty failures in a row" of "Checks for the whole stage": different kinds, one process, the last app still works. The names are needed only while a package starts once per VM; :=multi-app::MA4=: replaces them by restarts.
4. Changed tests, each with its answer number: `crash.py`, `H/{scenario,interpreter,apps,framework,runios}.py`, `tools/py/dine/smoke.py` and their unit tests (the list is in `recon/harness.md`).
Done when: the rows pass on both targets with mutation runs; the per-process suites pass; `framework --one-vm` stays at the baseline's counts. No row expects a second start of a package to be refused.

### T14: Exceptions that were printed and ignored

Repos: dine-atl. Closes :=general-todo::ATL-148=:.
1. Each site of `recon/anticipator.md` section 4: checked against AOSP, then `exit_on_exception` where Android crashes; the ones Android logs stay (speech, SQL functions, `queueIdle`). gtk's own callbacks alike.
2. Services that fail to be created or bound crash the app as Android does. `ATLProvider`'s failing `onCreate` stays logged: ticket (answer 9). A receiver's exception that reaches the sender: ticket.
3. Before the change: every suite log and phone log at hand is searched for `atl: app exception cleared` and `Unable to get provider`; each app found is named in the result file.
4. `crash.py`'s `measure` and `draw` rows expect the end; new rows for click, touch, key, dialog answer, text watcher, scroll, popup menu, global layout, pre-draw.
Done when: rows pass on headless, headless-one and gtk; `apps`, `apps --gtk` and `apps --ios` at the baseline's counts, or each difference is a ticket the orchestrator agreed to.

### T15: libcore's defaults per app, part 1

Repos: dine-art, dine-atl, dine (artbridge). Handlers and hooks are :=MA3::T8=:'s.
1. Locale (with display and format), TimeZone, ICU's Java copies and the native readers of ICU's default; system properties as in the Approach (`user.dir` too: the default NIO file system fixes it when it is made, a limit with a ticket), `TempFileHelper`'s cached dir;
   ATL's `Log.setWtfHandler`, `Bitmap.setDefaultDensity`, `ValueAnimator.setDurationScale` and `setFrameDelay`, `LocaleList`;
   `-Djava.io.tmpdir` leaves artbridge; URL, `URLConnection`, socket factories and defaults; `CookieHandler`, `ProxySelector`, `ResponseCache`, `Authenticator`, `followRedirects`; `System.setOut`, `setErr`, `setIn`.
   `DriverManager`'s drivers and `Preferences`' factory (with `AbstractPreferences`' event queue and thread, today the first listening app's for all), each loaded through the app's loader (`META-INF/services`) at the app's first use: :=MA3::T5=: initializes both classes before any app, which no longer finds an app's own.
2. The target SDK, package name and data dir per run: `art_set_app_info(...)`, `VMRuntime`'s setters and getters.
3. A framework suite `statics` and `statics-other`, two apps under `--one-vm`: each sets every value and finds its own; a thread of no app finds neither app's.
4. `ObjectStreamClass`'s two caches: a waiting thread no longer depends on the handler of the thread that failed (:=bug-tracker::ART-62=:), with a case that hangs before.
Done when: the suite passes with a mutation run per group; `test runtime` at the baseline's counts on Linux and iOS; without the option every value is the VM's; :=MA3::T1=:'s `getProperty` and `getDefault` numbers on the phone, with any change explained.

### T16: libcore's defaults per app, part 2: TLS and providers

Repos: dine-art, dine-atl (tests). Closes the rest of :=bug-tracker::ART-30=:.
1. `SSLContext`'s default, the two socket factories, `HttpsURLConnection`'s, okhttp's copy, Conscrypt's caches (`DefaultSSLContextImpl`, `SSLParametersImpl`, `TrustManagerImpl`), the trust store properties, `NetworkSecurityPolicy`, the provider list, `Security.setProperty`.
   With nothing set, an app gets the VM's; nothing one app sets weakens another's checks.
2. The connection pool of `HttpURLConnection` is per app since :=MA3::T7=:; here the case that an app's trust can't reuse another's connection.
3. Tests as in :=MA3::T15=:: a lax trust manager set as default in one app doesn't let the other's connection to a self-signed server through, also from the common pool; a provider one app adds isn't in the other's list.
Done when: these pass with mutation runs; `runtime --network` on Linux and the phone.

### T17: Hung apps and a stuck VM

Repos: dine-atl, superproject (`native/artbridge`, `H`).
1. `S/shared/watchdog.{c,h}` as in the Approach. The counted posts on uikit: `input.m:101,257,301`, `view.m:677,759,1805,1903`, `dialog.m:188`, `S/shared/android_widget_PopupMenu.c:52`, `S/shared/activity.c:412`; headless alike. The "start finished" mark after the first resume; the VM thread that answers.
2. Listener events `hung(app, start)`, `answered(app)`, `vm_stuck()`, `vm_answered()`; host calls `atl_app_wait(app)`, `atl_app_on_screen(app, bool)`. `answered` withdraws the question.
3. The one-process cli prints them and takes `wait`; test hooks set the limits and hold the VM (a native that stays runnable).
4. Rows, each that expects nothing with a control in the same row that does get the event: an app that sleeps in a click handler; one that never finishes `onCreate`; a deadlock of two of its threads; the VM held; Wait, then the event again after another full limit;
   hung, then Home: nothing until it is back on screen; hung in the background, then brought to front: the event; slow but under the limit; a long stream of slow moves, each answered; `SIGSTOP` and `SIGCONT` for longer than the limit; the other app goes on during each.
Done when: rows pass with mutation runs; the watchdog doesn't wake while nothing is unanswered.

### T18: Dine's windows, connected

Repos: superproject (`D`, `native/artbridge`). After :=MA3::T24=:, which builds the windows, and :=MA3::T17=:.
1. The windows get their real events: `ended` with a failure, `hung`, `answered`, `vm_stuck`, `vm_answered`; Wait and Close act on the app. The state of `RunningApp` in the list; a stopped app's row data for :=atl-port::M8a=:. `Navigator.run` looks at the state: an app that stopped isn't
   brought to front as a dead window; until :=multi-app::MA4=: a tap on it only logs (the user, 2026-12-26: "Just do nothing with ended icons until MA4").
   The crash window opens from `failed(app, failure, report)`, at most 2 s after the crash, not from `ended`, which can come later (:=MA3::T12=:).
2. The hung window goes when the app answers. The stuck window counts its own time and quits Dine after the limit, with D01's report.
3. Suspension: ticks stop and start as :=MA3::T17=: expects, checked on the phone by sending Dine to the background.
4. `test smoke` scenario `failures`: a crash on screen, in the background and on the launcher, out of memory in the background (no window), an app's own handler (window in dev), hung with Wait and Close, stuck with Wait. The release build is built and its bundle check
   passes; it isn't installed.
Done when: the scenario passes; `smoke` and `interpreter --ios` pass.

### T24: Dine's windows by themselves

Repos: superproject (`D`, `native/artbridge` where a text or a type has to cross). After :=MA3::T10=: and :=MA3::T19=:; beside the dine-art lane. :=MA3::T18=: connects them.
1. `DineWindows` as in "Windows in Dine": the queue in its own `UIWindow` above the apps and below the debug blank window; the crash, hung and stuck windows; a report's details, scrollable, with Copy. The one policy function (which event shows a window, by where the app is and what kind of build it is) is a pure
   function with a table of its cases as its test.
2. What :=MA3::T18=: will call is an interface of this task: one call per event, with the app, the failure's code and the report's path; the answers Wait and Close as callbacks. The stuck window makes no call into ATL or the VM: its texts are read before.
3. English and Spanish from `failure.c`, as on gtk (:=MA3::T19=:), `CFBundleLocalizations`; VoiceOver labels; Dynamic Type; light and dark; portrait and landscape.
   The look is the system alert's of iOS 27: a glass card, left-aligned title and text, two equally wide grey capsule buttons side by side, no accent colour; the expandable Details between text and buttons (the user, 2026-12-26). It holds for every window that Dine shows itself.
   D02's window shows in release builds too, with the same Details and Copy as a crash (the user, 2026-12-26).
4. Dine's dev control shows each window with given values, one after another and several at once, and reads what is shown. No other caller until :=MA3::T18=:.
Done when: a `test smoke` scenario drives each window through the dev control (texts, Details, Copy, Wait, Close, the queue's order, touches that don't reach the app under it, the debug blank window above), with mutation runs; screenshots of each window in both languages, light and dark, are in the run's dir and were looked at;
`smoke` and `interpreter --ios` pass; the release build is built and its bundle check passes.

### T19: The crash window on the Linux desktop

Repos: dine-atl. The window itself; :=MA3::T22=: connects it to a real crash.
1. `atl_crash_window(report)`: starts `/proc/self/exe` again with the report's path (`posix_spawn`); `main` branches to the window before GtkApplication and the VM, with no application id of its own. Until :=MA3::T22=: only a test hook calls it.
2. The same texts as Dine's, from `failure.c`; the report's details, scrollable, with Copy; the language from the environment.
3. An environment switch, set by the harness, keeps the window away, except in the rows that test it.
Done when: the rows pass on the hidden display with a mutation run: the window in both languages, a report that can't be read, the app's process gone before the window opens; `test interpreter --gtk` and `apps --gtk` pass.

### T22: C after a failure, with the stop

Repos: dine-atl. After :=MA3::T5=:, :=MA3::T8=:, :=MA3::T9=:, :=MA3::T11=: and :=MA3::T19=:; before :=MA3::T12=:.
1. `exit_on_exception` as in the Approach, for every failure and not only the test hook's: it dispatches to the app's uncaught handler through :=MA3::T8=:'s hook, and ends the run itself when that didn't.
2. The wrappers against :=MA3::T5=:'s answer to `art_thread_is_stopping`: a thread that rule 1 or 2 holds still enters Java. :=MA3::T9=:'s failures (JNI misuse, too many references) reach C the same way.
3. gtk: when an app fails on any thread, :=MA3::T8=:'s hook writes the report and starts :=MA3::T19=:'s window; the app's process ends with 10 as today. Rows: a crash on the main thread and on another, of an app started by its `.desktop` entry.
4. The device delivery thread (`S/shared/device_delivery.c`) is made per app, attached to the app's group, at its first job; one stays for jobs of no app. A failure on it is a failure on any thread of the app (item 1), and its jobs are still freed after the app's end, late ones by the thread of no app. Rows: the one that :=MA3::T11=:'s result describes, and a job that never returns; a second app gets its events in both.
5. D02 from :=MA3::T8=:'s and :=MA3::T9=:'s hooks: the report, the count of repeats, and the end of the process where the hook says that the VM can't go on. A row: a service that fails at every event gives one report, a counted line, and both apps go on.
6. `atl_vm_init` checks for an exception after each of its two early classes (`S/shared/startup.c`; :=MA3::T5=:'s reviewer).
7. gtk: the call of `atl_crash_window` comes from the host (shared code has no gtk header), through a function of the `host` slot, after the report is written. The window's process takes over the calling thread's nice value: call it from a thread of normal priority where there is one. A report that can't be written passes NULL.
8. ATL's natives that use the NULL or 0 of a JNI call that has just failed (:=bug-tracker::ATL-486=:): every unchecked `Get*Chars`, `Get*ArrayElements` and `GetPrimitiveArrayCritical` of `src/`; with a row for `AssetManager.openNonAsset((String) null)` where one app fails and the other goes on.
Done when: :=MA3::T11=:'s sweep passes on headless-one with the stop and, for `create`, `start`, `resume`, `layout` and the paths with a NULL root view, on the phone (headless can't show those: its `records_root_*` are empty); a mutation run for each of 1 and 2;
the per-process suites at the baseline's counts.

### T23: Leftovers of T11, and api-impl's initializers

Repos: superproject (harness), dine-atl. After :=MA3::T11=:.
1. Harness: a request that never reached Dine's control gets its own error, is noted in the row's log and sent once more, as an agent's request is (:=bug-tracker::TOOL-13=:); one that was sent and got no answer leaves every thread's stack beside the row's log.
2. :=bug-tracker::ATL-482=:: `media:main`'s APK holds its AudioTrack until the marker.
3. api-impl's initializers, as :=MA3::T5=: did libcore's: its scan over api-impl.jar (69 classes may call an app), each class read and put on `initialized_early` in `S/shared/startup.c` or on a judged list, a test in dine-atl that fails on a new class, and an app with a trap everywhere that initializes all of them.
Done when: unit tests with mutation runs for 1; 2 hangs before and passes after with a forced collection; 3's test fails with a class taken off either list and with a trap that is reached; the suites at the baseline's counts.

### T25: An app's overflow in a shared class's initializer

Repo: dine-art. Closes the overflow part of :=bug-tracker::ART-85=:. Reads :=MA3::T16=:'s result (the sweep and its numbers).
A `StackOverflowError` in the initializer of a shared class marks the class erroneous, so one app's deep recursion, even a caught one, can take any shared class from every app (:=MA3::T16=:, by a sweep on Linux: all 1421 boot classes that the VM's start doesn't initialize).
1. With `-Xone-process`, before a shared class's status changes: when the thread has less stack left than such an initializer needs, `StackOverflowError` is thrown and the class stays as it was, so a later touch tries again. Only for the outermost initializer on the thread, since the same throw in a nested one would break the outer class.
   The amount comes from a measurement (at most 66.3 KB on Linux, nested ones included), taken on the phone and over api-impl's classes too. A thread whose whole stack is small (a native one may attach with 48 KB, an app may ask for a small one) can still initialize what works on it today, with a row for it: how, is the plan's first question.
   If one fixed amount can't meet both, the other way is looked at first: the class goes back to uninitialized after a `StackOverflowError`. The plan says why the chosen way is better; a second run of a half-done initializer has risks of its own.
2. An `OutOfMemoryError` there has the same effect and no such check. The plan says what it would take; what this task doesn't close stays in the ticket with its owner.
3. :=bug-tracker::ART-89=:: `ResourceBundle`'s cache in libcore, one for the VM: an app that asks first with a `Control` of its own through the system class loader gives its bundle to every other app under that name. With `-Xone-process` the app is part of the cache's key, and its entries go with its end.
   If the key alone doesn't do it, or the product code grows past about 50 lines: stop and ask. Done when a row shows that a second app gets its own or the platform's bundle, and fails without the fix; the other row, that an ended app's bundle is gone.
Done when: the sweep, as a runtime test, leaves no shared class erroneous and fails without the check; a second app uses each class that the first one overflowed on, on Linux and on the phone; app classes and the mode without the option behave as before; the start and :=MA3::T1=:'s numbers on the phone don't move.

### T26: A thread that never started frees its parent's signal stack

A defect the phone round of :=MA3::T25=: and :=MA3::T18=: found (2026-12-28): `dine-0036-app-stop-juc` aborts on the phone, 6 of 6 runs, "pointer being freed was not allocated" in `Thread::TearDownAlternateSignalStack` under `~Thread`. `Thread::~Thread` tears the signal stack down whether or not `Thread::Init` ran, and `sigaltstack` works on the calling thread. When `CreateNativeThread` fails, or :=MA3::T25=:'s `StartAppBirth` refuses the thread of an ended run, the parent deletes the child: it loses its own signal stack, which is freed again at the parent's end.

1. The cause checked by a run, on Linux too: does the parent there go on without its signal stack?
2. The fix at the source: only a thread whose `Init` set the stack up tears it down. The rest of `~Thread` and of `CreateNativeThread`'s failure path is read for more that acts on the calling thread or on state `Init` sets.
3. A runtime row that fails without the fix on Linux: after a refused start and after a failing `pthread_create` the parent still has its signal stack, survives a `StackOverflowError` and ends. It runs on the phone too.
4. What else of :=MA3::T25=:'s change runs differently on Darwin is named, with the row that covers it.

Done when: the row is red without the fix and green with it, `dine-0036-app-stop-juc` and the whole runtime suite pass on the phone.

### T20: Limits, speed and whole-stage runs on the phone

Repos: superproject, constants in dine-atl, dine-art for 5. Holds the phone.
First the sum of all starts against :=MA3::T1=: (each task added 0 to 4 %), and this list sorted by what a user notices; only then anything is optimised.
The order (decided 2026-12-28), numbers as in the list below:
- The starts on the rested phone after :=MA3::T18=: are not later than after :=MA3::T17=: (measured 2026-12-28), so no task is looked for there.
- 4's VM made when Dine opens: Dine's memory with the VM and no app, on the phone, decides; D02's missing window before the first app is closed with it.
- 5's pause beside a stop, with the control, at least 30 runs each way. A run over 10 ms is this stage's defect only when the control shows it less often. If the limit is missed, the cause is looked for; the limit isn't raised to fit.
- The rest: 1 with the watch's limits, what is left of 4 and 5, 6, 7.
- At the end, on the final build: 2, 3 with `test apps --ios`, and the release build's bundle check.
The sum so far, mean of the medians of 11 apps, phone, first app in a fresh Dine (`out/probes/speed/results/starts-*.json`):

| round | "vm created" | "resumed" | from the VM to "resumed" |
|---|---|---|---|
| :=MA3::T1=: (`20261226-022642`) | 149 ms | 471 ms | 322 ms |
| :=MA3::T5=: (`20261226-073115`) | 297 | 545 | 248 |
| :=MA3::T15=: (`20261227-053526`) | 308 | 571 | 263 |
| :=MA3::T16=: (`20261227-184818`) | 300 | 570 | 270 |
| :=MA3::T17=: (`20261227-235137`) | 302 | 577 | 275 |
| :=MA3::T25=:, :=MA3::T26=:, :=MA3::T18=: (`20261228-034556`, the phone warm from 20 minutes of suites) | 307 | 584 | 277 |
| the same build (`20261228-044605`, the phone rested about 12 minutes) | 290 | 550 | 259 |

The phone's state alone moves the sum by up to 8 % (the last two rows are one build), so the small steps between the rounds above prove nothing. A comparison takes both builds in turn, the phone rested the same time before each round.

So by the last row an app opens 79 ms later than before the stage (how rested the phone was in :=MA3::T1=:'s round isn't known). The VM's creation takes 141 ms more, since :=MA3::T5=:'s shared initializers run in it; an app's own part is 63 ms shorter. A VM made when Dine opens takes the first part away from the person's tap.

With the VM made when Dine opens (:=MA3::T20=:, 2026-12-28; both builds in turn, 12 minutes of rest before each round, Dine open for 3 s before the tap; mean of the medians of 11 apps, from the tap):

| round | build | "resumed" | the first layout |
|---|---|---|---|
| 1 | before it | 519 | 548 |
| 2 | with it | 291 | 321 |
| 3 | before it | 518 | 547 |
| 4 | with it | 292 | 322 |

These rounds begin at the tap in a Dine that is open for 3 s, so they aren't comparable with the table above, whose Dine is fresh.

1. The watchdog only logging: starts of the bundled apps, first and later; `apps --ios` and `interpreter --ios`: the longest unanswered input and start. Limits: at least three times the longest seen and
   not under Android's 5 s for input. The finalizer limit alike. The numbers go to `notes/decisions.md`.
   The stuck window's 30 s until Dine quits, and 30 s from Wait until it opens again (`DineWindows.stuckLimit`), are first values too (:=MA3::T18=:).
   The watch counts from the last answered input, Android from each input: an app that answers each one just under the limit is never asked about. Decided with the measured times: whether a queue of inputs gets a limit of its own.
   The watch's message per input costs the app's main thread 95,600 instructions per move (142,347 without it) and 52,500 per tap (736,231) on Linux (:=MA3::T17=:, a view that does almost nothing). Its time per move on the phone is measured; if it shows, a move sends none while one waits unanswered: the watch needs only the oldest open one.
2. :=MA3::T1=:'s benchmark and start times again on the phone; on Linux its counts, without `-Xone-process`.
3. "Checks for the whole stage", every suite on every build and the phone. The release build with its bundle check, once the forks' commits are pushed (a release links published source only): :=MA3::T24=:'s result names what to look for.
   No row covers gtk's hover, scroll, input method, WebView and media session places of :=MA3::T14=:: changed by reading only, named so in the report.
4. The first app's start. The shared initializers run in the VM's start (:=MA3::T5=:; 142 to 163 ms on the phone before any change). Why `FtpClient`'s alone takes 41 to 49 ms, and the other slow ones of :=MA3::T5=:'s list. Dine is to make the VM as soon as it opens, so that no first tap waits for it (the user, 2026-12-26), unless the memory speaks against it: measured here, Dine's memory with a VM and no app against none, and the time won. Built here if it is simple and safe, else in :=atl-port::M8a=:.
   With a VM and no app yet, a failure of no app (D02) has a report and a log line but no window: the listener comes with the first app (:=MA3::T18=:). To be closed with it.
   An app's first start in a fresh Dine takes 88 ms longer up to onResume than in :=MA3::T1=: (median of 11 apps, 59 to 124; 2026-12-26 after :=MA3::T5=:): 56 ms are the shared initializers, measured on and off in one build; the other 32 are looked for before anything hides them (the start measured on the commits of :=MA3::T5=:, :=MA3::T10=: and :=MA3::T11=: one by one). GC: 10 % fewer rounds, each 17 % longer (3.4 to 4.0 ms), 5 % more time in all: why. After :=MA3::T15=: every app starts another 1 to 4 % later than after :=MA3::T5=: (5 to 20 ms, of them 6 in the VM's start; `starts-20261227-053526.json` against `starts-20261226-100429.json`), and a read of the default locale takes 67 instructions more. After :=MA3::T12=: they came 1 to 3 % later again, the VM's start 2 % (`starts-20261227-072507.json`; the phone may have been warm). The next round had both back, 2 to 3 % and 4 % earlier, with no change to a start's path (`starts-20261227-123940.json`): so two rounds differ by up to 4 % by themselves, and a difference below that needs runs of both builds in turn. Small steps add up: the sum is measured against :=MA3::T1=: too. All end explained, none is accepted yet.
   By a reading of the files (2026-12-27, to be checked): from :=MA3::T1=: (`starts-20261226-022642.json`) to :=MA3::T12=:, "vm created" went from 149 to 315 ms and "resumed" is 80 to 136 ms later. If both count from the same origin, an app's own part got shorter and the VM's creation has all of it. So three times are measured apart: the VM's creation, an app's start with the VM up, a second app's start in the same Dine. "vm created" has a spread of 15 % in the last file: what makes it comes first, small differences after.
   The first use of TLS: since :=MA3::T16=: the platform's root certificates are read there and not at the VM's start. forecastie, the only app of the list that opens https at its start, is laid out 41 ms later on the phone (751 to 792, `starts-20261227-184818.json`), and "vm created" got no shorter (302, 300 ms); on Linux it did. Measured: what the read takes on the phone, and reading the roots ahead on a thread of no app once the VM is up, which must make neither "vm created" nor the first app's start slower. A run keeps 121 KB for its providers, 230 KB with all of them used: part of item 6's sum.
5. The stop's search for shared objects on the phone: 7.9 to 9.7 ms in the median, 12.4 ms at worst, at 27000 to 31000 objects (the search ends after 200000 references, about 60 ms by today's rate) (:=MA3::T5=:, 2026-12-26). Again with several apps running and with a large collection in a shared static; a cheaper table for the seen objects, if it is faster.
   The look for held monitors takes 7 us in the median, but 1.7 to 3.9 ms once in each round with Gravity Defied: why.
   The others' longest pause beside a stop (dine-0036's `WaiterAndRunnable`, wanted: at most 10 ms): 5.1 ms after :=MA3::T8=:; after :=MA3::T9=: 5.5 to 8.1 ms in five runs and 17.9 in one. After :=MA3::T17=: 10.6 ms, then ten more: 3.5 to 10.8, median 7.9, two over the limit. The probe has no control: measure the same loop with
   no stop beside it, at least 30 runs each, and once beside an ATL app, whose watch threads the probe doesn't have; then either the stop is not the cause, or it is fixed. The limit stays, and the stage isn't pushed before.
6. Memory after an app's end: the bytes that stay per end, measured; why an ended app's dex file can stay mapped, and its fix (:=bug-tracker::ART-66=:); what still holds an ended run after :=MA3::T12=:, by the names its `garbage` row prints; of real apps' runs still held (2026-12-27): `Enum.sharedConstantsCache` and `AnnotationFactory.cache`, both libcore's, so the row needs an app with an enum and an annotation of its own; a record per app and package it uses.
7. :=bug-tracker::ATL-501=:, with a row where nothing else draws.
Done when: counts per suite beside the baseline's, each difference explained; nothing slower on the phone beyond the spread, or the reason is agreed; the per-process counts as in :=MA3::T1=:.

### T21: Docs as built

Repos: all. `design.md` ("Containment", "Freeze and drop": the stop as built and proven, with its limits), `todo.md`, `handoff.md`, `notes/steps.md`, `decisions.md`, `dev-reference.md`, `tests/README.md`, `H/README.md`, `I/README.md`, `README.md`, `CLAUDE.md`,
`dine-atl/doc/`; trackers: :=bug-tracker::ART-30=:, :=bug-tracker::ART-38=:, :=general-todo::ATL-148=: closed, :=general-todo::ART-25=: gets "after the JDK code is replaced"; every ticket and limit the tasks named. This plan moves to `notes/done/`.

Also (MAIN, 2026-12-28):
1. Lines of `todo.md` under MA4 and B1 that this stage made untrue go: ART-26, what T20 did about :=bug-tracker::ART-66=:, records and dex files that no longer stay. Each present limit names its owner stage.
2. Memory after an app's end in the user's terms. Lost: never freed, and nobody uses or owns it any more; MA4 brings it to zero. Kept: a cache or record that is still owned; it may stay, but each has to be freeable at any time (:=bug-tracker::ATL-82=:).
3. The line on a monitor that a parked thread holds is older than the settlement of answer 27 (force release when the app's own code took it, else Dine quits, and only when another app blocks on it): corrected in `todo.md` and `design.md`.
4. The phone's numbers on the final build, with the commands that make them, in `tests/probes/speed/README.md`: app starts (`speed.py starts`), heavy code (`speed.py phone`), scrolling. MA4 and B1 together may cost at most 5 % against them (the user, 2026-12-28). `speed.py` has no scrolling measure yet: it gets one that scrolls a list in a test app of ours by script and prints the time per frame and the late frames. It is seen getting worse once, by a deliberate delay in the row's draw of about 5 % of a frame's work. The phone's state alone moves starts by about 6 %, so the numbers come with this stage's last shas: MA4 and B1 compare by building those again and measuring both builds in turn with the same rest, with enough rounds that the spread is well under 5 %. On 2026-12-29 the user dropped the last measuring ("I guess we can avoid speed checks for it now, there's nothing much changed since last time"): the README has the numbers of the build before :=MA3::T27=:, and MA4 starts with the baseline on this stage's last shas and with the proof by the deliberate delay.
5. The freeze of background apps moves from MA4 to MA8, since nothing before MA8 would use it (the user, 2026-12-28): `todo.md`'s MA4 item "Freeze" (with resume, thaw, delivery to a frozen app) and the frozen app's footprint. MA4 keeps suspending a left-over thread for good, stopping delivery to an app that is being closed, and the query whether an app plays sound. From MA8 to MA4 go automatic closing with iOS's memory warning, and `-Xmx` from the granted memory. The stage names in the tables of `todo.md`, `notes/steps.md` and `notes/atl-port.md` follow, and the tickets whose owner line means the freeze; `design.md` "Freeze and drop" stays as the design.
6. Each limit and rule in the docs (10 s, 30 s, 10 ms, the stop's deadline) has one reason beside it and whose choice it is.
7. The test docs (`tests/README.md`, the harness's and the suites' READMEs, the test parts of `CLAUDE.md` and `README.md`) are kept true, not restructured or polished: a rework of the tests follows after this stage's push, before M8a, and writes them anew.
8. The baseline for that rework, on exactly the commits that get pushed, logs and the time of every suite in one directory named in the stage's report: a full phone round, and on Linux framework, `--gtk`, `--one-vm`; interpreter, `--gtk`, `--one-process`; package; native; unit. If T21 changes only docs, the round on T20's final build counts.

Done when: a reviewer who checks the docs against the code finds nothing this stage made untrue, and no limit described as a design.

### T27: The findings of the whole-stage review

- Reads: T5, T9, T12, T15, T16, T17, T18, T20. After T21's phone work.
- Input: `out/handoff/ma3-b1/final/findings.md`, the findings of the independent reviews of the whole stage (2026-12-28),
  each with its place, its sequence and a proposed fix. Each is checked in the code first; one that doesn't hold is
  answered with the reason.
- Settled (the orchestrator, 2026-12-28): a run starts with the VM's values from before the first run, not with
  present ones: system properties, and also the defaults that a run now reads through until it sets its own (cookies, proxy,
  authenticator, response cache, URL and socket factories). Reason: a thread of no app beside apps can be an app's native
  one, and what it sets must not count for other apps; provider lists and security properties already work so.
  Two checks (MAIN): the VM is made when Dine opens, so nothing that Dine or ATL sets itself on a thread of no app may come
  after the frozen copy; and an object that can change (a `CookieManager`, a `ResponseCache`) is made per run, never shared.
- The use after free (A1): a red run first (ASan, or a second thread that quits the loop), then a sweep for the same pattern
  in every other refused post. A launch of Dine that the test engine repeats says so in the log.
- Fixes at the cause, each with a test that is red without it. For the test engine: a stale build and a Dine that dies while
  the VM is made have to be seen red once.
- Done when: every finding is fixed or answered, the suites of the touched parts pass, and one more review of this task's
  diff finds nothing serious.

## Checks for the whole stage

- Each failure of the table in "Failures" up to A10 and D01 happens in one app while a second one, driven before and after, goes on: on headless-one and on the phone.
- The per-process builds: every suite at the baseline's counts, exit code 10 for a crash.
- Twenty failures in a row in one process, of different kinds and apps, and the last app still works (:=MA3::T13=:); the threads left over are listed.
- No condition on iOS where the mode is meant (a grep in the final review).

## Review focus

- Can app code run after its run's end? Can a stop leave a shared lock, class, pool or C structure broken? Can a later run be taken for an ended one?
- Any path left that ends the process for one app's failure in the one-process mode.
- Any wait of UIKit's thread, or of the stuck window, on ATL or the VM.
- The per-process mode: unchanged where the answers don't change it, and nothing of the one-process mode costs it time or memory.

## State

- Done 2026-12-29: dine-art ed12495f, dine-atl bdc8587d, dine de64834. Linux on these commits: apps 10/16 (6 expected failures), --gtk 13/16 (3);
  native 37/37, --gtk 58/58; package 121/121; interpreter 156/156, --one-process 312/312, --gtk 91/91; unit 226 and 413 OK; framework and
  --one-vm 1580/1630 (50 expected), --gtk 1628/1630 (1 expected, 1 flaky); runtime 639 pass, 20 expected failures. Phone, before the last
  small fixes: runtime 35 pass (2 need the network), interpreter 122/122, apps 11/16 (5 expected), smoke passed.
- Baseline 2026-12-26, before the first edit (dine e6118d9, dine-atl 19b5fca2, dine-art b1f9fdc9): apps 10/16 with 6 expected
  failures; apps --gtk 13/16 (3 expected); native 28/28; native --gtk 48/48; package 110/110; interpreter 126/126; interpreter --gtk 54/54;
  unit 359 OK; framework and framework --one-vm 1546/1595 (49 expected); framework --gtk 1593/1595 (2 expected); runtime all as expected with 20
  expected failures; phone: toolchain 15/15, runtime --ios --network 14/14, apps --ios 11/16 (5 expected), smoke passed,
  interpreter --ios 47/48: `media:codec-ios` lost a stretch of its log, again when run alone (:=bug-tracker::TOOL-47=:).
