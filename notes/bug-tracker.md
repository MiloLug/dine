<!-- SPDX-License-Identifier: MIT -->
# Bug tracker

Open defects in Dine, dine-art and dine-atl: misbehaviour of what is built, suspected defects nobody
has checked, startup noise of our own, and fixes that wait on upstream. Non-defect work (ideas,
checks to run) is in `notes/general-todo.md`. Work a stage of `notes/atl-port.md` owns stays in
that stage; atl-port and the other notes cite an entry here by its ID (`notes/README.md`).

- **A new find:** a defect found outside a stage's own work gets a code here, with an Owner line
  when a stage will fix it. A stage's own leftovers stay in its section (its "Open:" lines) while
  it is open; at its close each gets a code or goes to an open stage (`notes/README.md`, "Done
  work").
- **Codes:** `ART-` dine-art, `ATL-` dine-atl, `DINE-` the app and its native libraries (artbridge,
  BoringSSL, the bundle), `TOOL-` dev tools (lldb, builds, accord). Numbers per area are shared with
  `notes/general-todo.md` and never reused: a new entry takes the highest number of its area in
  either file and in `notes/done/`, plus one:
  `grep -rhoE '^### ATL-[0-9]+' notes | sort -t- -k2 -n | tail -1`. An item that moves between the two files keeps
  its code; its mentions take the other file's namespace.
- **Fixed:** the entry moves to `notes/done/bug-tracker.md`, keeps its heading, and shrinks to one
  line: title, date, commit. A discarded entry moves there whole.
- **References:** `:=bug-tracker::ART-3=:`, in the format of `notes/README.md`.

Entry lines, where they apply: State (open; unchecked: suspected, never tested; blocked: waits on
upstream), Where, Repro, Workaround, Fix, Owner (the stage that fixes it), Also in (another doc
that keeps the same fact as a rule or record).

## ART

### ART-1

**On Apple the suspend barrier spins, and `WakeupToRespondToEmptyCheckpoint` is fatal.**
- State: open, not reached today: only the CC collector calls the wakeup, and dine-art runs CMS.
  `ART_USE_FUTEXES` is Linux-only; on Apple only park and unpark use os_sync, ART's mutexes,
  condition variables and RW locks are pthreads.
- Where: `dine-art/art/runtime/thread_list.cc` `ThreadList::SuspendAllInternal` (the `#else`
  spin wait); `art/runtime/base/mutex.cc` `Mutex::WakeupToRespondToEmptyCheckpoint` and
  `ReaderWriterMutex::WakeupToRespondToEmptyCheckpoint` (`Non futex case isn't supported.`).
- Fix: the barrier on os_sync wait and wake. Moving the remaining locks onto os_sync turns
  `ConditionVariable::RequeueWaiters` (`FUTEX_REQUEUE`) into a wake-all.

### ART-7

**The Apple arm64 asm carries no CFI: lldb can't unwind through the quick stubs, and a C++ or ObjC
exception thrown inside a native can't unwind through the trampoline and terminates the app.**
- State: open for lldb; the exception case is unchecked.
- Where: `dine-art/art/runtime/arch/arm64/asm_symbols_arm64.h`: `CFI(...)` expands to nothing on
  Apple. Mach-O starts an atom at every label without an `L` prefix, CFI can't advance across
  atoms, and these files use `.L` labels.

### ART-9

**The invoke stub and the generic JNI trampoline point x29 at an address that holds no frame
record.**
- State: unchecked. Apple requires one, so frame-pointer walks (`backtrace()`, crash reports)
  through native calls go wrong.
- Where: `quick_entrypoints_arm64.S`: `INVOKE_STUB_CREATE_FRAME` and
  `art_quick_generic_jni_trampoline` (`mov xFP, sp`).

### ART-10

**A deep native frame hits the stack guard page, and nothing turns that `EXC_BAD_ACCESS` into a
`StackOverflowError`.**
- State: unchecked. With implicit checks off, natives run in the explicit-check reserve
  (`ART_STACK_OVERFLOW_GAP_arm64`, 16 KB in dine-art's make build), and ART installs no signal
  handlers on Apple.
- Fix: a handler that recognises the guard page. First a probe, without a debugger attached, of
  whether an iOS app can catch SIGSEGV at all (`notes/art-findings.md` "Signals").

### ART-11

**Parts of `java.nio.file` and the asynchronous socket channels fail on iOS: `DefaultFileSystemProvider` picks the
Linux provider, and Darwin builds leave out some of its natives.**
- State: open, by reading for what fails. Seen to work on the phone (2026-12-27): `Paths`,
  `Files.isWritable`, `FileChannel.open` with `CREATE_NEW`, and with them `java.util.logging.FileHandler`
  (`dine-0046-app-logging`); a read of an `AsynchronousFileChannel` (`dine-0037-app-pools`);
  `Files.createTempFile`, `createDirectory` and `delete` (`dine-0041-app-statics`). The rest is unchecked.
- Where: `dine-art/libcore/ojluni/src/main/java/sun/nio/fs/DefaultFileSystemProvider.java` picks by
  `os.name`, which is `Linux` for apps; `libcore/NativeCode.mk` leaves `EPoll.c`,
  `LinuxNativeDispatcher.c` and `LinuxWatchService.c` out on darwin, so their natives throw
  `UnsatisfiedLinkError`. Selectors use `PollSelectorProvider` and don't reach them.
- `UnixConstants.java` has Linux's `AT_SYMLINK_NOFOLLOW` (0x100) and `AT_REMOVEDIR` (0x200); iOS has 0x20 and 0x80. By
  reading, `fstatat` and `unlinkat` get wrong flags there (`UnixFileAttributes`, `UnixSecureDirectoryStream`).
- Fix: a Darwin file system provider.
- Once `EPoll`, `LinuxNativeDispatcher` and `LinuxWatchService` have their natives on Darwin, or are gone from the jars,
  `expected-ios-arm64.txt` of `dine-0055-initializer-overflow` and the last two lines of its `info.txt` go.

### ART-12

**On iOS the Linux-only `Os` calls throw `ErrnoException(ENOSYS)`, netlink and packet sockets are
compiled out, and the 41 `OsConstants` iOS lacks keep their Java default 0.**
- The ENOSYS calls: capget, capset, prctl, sendfile, posix_fallocate, ucred.
- `new DatagramSocket()` always threw `EINVAL` there until :=MA3::T15=:: libcore set `IP_MULTICAST_ALL`, one of the 41. It is
  set only where it exists now. Unknown: whether iOS gives a socket the multicast packets of a group that only another
  socket has joined, which the option turns off on Linux.

### ART-13

**Linux-only calls and `/proc/self` readers remain in the code iOS builds.**
- State: unchecked which of them iOS reaches.
- Where: `/proc/self` in 16 non-test files of `dine-art/art/runtime` and `art/libartbase` (memory
  maps, stack dumps, `oat_file`, GC diagnostics); `memfd_create`, `prctl` or `gettid` in 9
  (`libartbase/base/memfd.cc`, `mem_map`, `utils`, `thread_pool`, `runtime`, JIT).

### ART-14

**The interpreter skips the access-check error on `instanceof` of null that compiled code throws.**
- Repro: runtime suite `536-checker-needs-access-check` (expected failure).

### ART-15

**Invisible annotation lookup returns null.**
- Repro: runtime suite `005-annotations` (expected failure); whether ART or libcore 8.1/9 is at
  fault is unknown.

### ART-16

**ICU charset lookup throws `IllegalCharsetNameException` for `x-UTF-16,version=1`.**
- Repro: runtime suite `062-character-encodings` (expected failure).
- `Charset.availableCharsets()` throws the same for every app, so no test covers it for an app's own character set (`Charset.put`,
  :=MA3::T16=:). The fix needs a row: the app sees its own set there, other apps don't, and a set whose name the platform knows as an
  alias isn't listed at all, as `forName` says.

### ART-17

**libcore 8.1/9 lacks Java APIs that ART 10 expects.**
- Repro: runtime suite expected failures 710, 712, 713 (`MethodHandles` VarHandle factories), 656
  (in-memory `DexFile`), 688 (`DelegateLastClassLoader` with shared libraries, the 4-argument
  constructor; the 3-argument one exists),
  `071-dexfile-get-static-size`, 100 (`String`'s declared methods), 959 (`unreflectSetter` on a
  static final field). Reasons per test: `dine-art/tests/runtime/expectations/linux-x86_64.json`.
- Fix: libcore brought up to ART 10's level (a libcore rebase in dine-art); a later ART bump
  needs libcore to follow again.

### ART-18

**On Apple `parkUntil` becomes a timeout at entry: device sleep delays it, and a wall-clock change
after the call doesn't move it.**
- Where: `dine-art/art/runtime/thread.cc` `Thread::Park`: os_sync's only clock is mach absolute
  time.
- Also in: `notes/decisions.md` (dine-art).

### ART-24

**On Apple, closing a socket doesn't wake a thread blocked reading it.**
- State: unchecked through libcore. On the phone (iOS 27, 2026-11-02, plain C in
  `native/artbridge/dev_multiapp.cpp`) `close()` from another thread wakes a thread blocked in
  `read()` on a TCP socket at once with `EBADF`, and `shutdown(SHUT_RDWR)` wakes it with 0, so the
  effect below is likely absent. On Linux a plain `close()` doesn't wake it.
- Where: `dine-art/libnativehelper/AsynchronousCloseMonitor.cpp` wakes blocked threads with
  `__SIGRTMIN + 2`, defined there as 34 when the platform has no `__SIGRTMIN`. Darwin's `NSIG` is
  32 (`sys/signal.h`), so signal 34 can't be installed or sent. NIO channels use SIGIO on Darwin
  and are not affected.
- Effect (unchecked): `Socket.close()` from another thread (OkHttp's `Call.cancel`, a timeout)
  leaves the reader blocked until data arrives or its socket timeout fires.
- Fix: a signal below 32 that nothing else uses, or `shutdown(fd, SHUT_RDWR)` before the close.
- Owner: :=multi-app::MA4=: (dropping an app needs it).

### ART-29

**On Apple `MilliTime`, `MicroTime` and `NanoTime` read the wall clock (`gettimeofday`), not a
monotonic one.**
- State: open, from a code read (2026-11-09). The `__linux__` guard predates `clock_gettime` on
  Darwin, which iOS has had since 10; `NanoTime()` has 89 call sites outside tests in
  `art/runtime`, `libartbase` and `openjdkjvmti`.
- Effect (unchecked): a wall-clock change shifts the durations and deadlines ART computes from them.
- Where: `dine-art/art/libartbase/base/time_utils.cc`.
- Fix: `clock_gettime(CLOCK_MONOTONIC)` on every platform. Darwin's `CLOCK_MONOTONIC` counts device
  sleep and Linux's doesn't (unchecked whether any caller cares).

### ART-32

**Unchecked: `Os.getifaddrs` reads an IP entry's netmask without a null check.**
`Linux_getifaddrs` passes `*netmaskAddr` on for each AF_INET and AF_INET6 entry, on the libcore
comment's word that it is never null; whether Darwin (a point-to-point or tunnel interface) ever
gives none is unknown. A null one would end Dine.
- State: unchecked; found 2026-11-15 (overhaul A2's review, pre-existing code).
- Where: `dine-art/libcore/luni/src/main/native/libcore_io_Linux.cpp` `Linux_getifaddrs`.

### ART-36

**A `record` in dex built with min API 35 fails: libcore has no `java.lang.Record`.** `d8` leaves the
record on that superclass there, and ATL runs an app whose minSdk is above 29 with a warning
(`PackageParser`), so such an app gets as far as the class.
- State: open, found 2026-12-14 on the Linux `dalvikvm`; iOS unchecked.
- Where: `dine-art/libcore/ojluni/src/main/java/java/lang/` has no `Record.java`.
- Repro: a class with `record P(int x, int y)` and a `main` that makes one, `javac --release 17`,
  `d8 --min-api 35` (9.2.4), `dalvikvm -Xint -cp classes.dex T`: `NoClassDefFoundError: Failed
  resolution of: Ljava/lang/Record;`. Built with `--min-api 27` it runs.
- Fix: `java.lang.Record` in libcore. The failing dex names no `ObjectMethods`; whether the class
  alone is enough is untested.

### ART-39

**A serializable lambda from an `invoke-custom` can't be written to a stream.** The object is an instance of
`Serializable`, but nothing gives it a `SerializedLambda`: `LambdaMetafactory.altMetafactory` passes no
`samMethodType` and no `instantiatedMethodType` on. Every lambda from an `invoke-custom` is an instance of `Serializable`, marked or not,
because `java.lang.reflect.Proxy` is.
- State: open, from a code read (2026-12-25). Reached only by dex that d8 didn't desugar.
- Where: `dine-art/libcore/ojluni/src/lambda/java/java/lang/invoke/LambdaMetafactory.java`.

### ART-40

**A `MethodType` that the runtime makes itself has no `form`**, so `asType`, `asSpreader`, `erase` or `hasPrimitives` on the type of a
call site or of a constant method handle throws NullPointerException. Seen in a run.
- State: open; found 2026-12-25, :=GPL-parallel::P8=:.
- Where: `dine-art/libcore/ojluni/src/main/java/java/lang/invoke/MethodType.java`. A `form()` that makes it when it is needed mended it
  in a trial.

### ART-41

**A constructor's method handle breaks after `asType`:** it allocates the wanted return type (`Object`) in place of the class. Seen in a
run. By the code, primitive arguments are copied without a conversion too.
- State: open; found 2026-12-25, :=GPL-parallel::P8=:.
- Where: `dine-art/libcore/ojluni/src/main/java/java/lang/invoke/Transformers.java` (`Construct`).

### ART-42

**A method handle that unboxes an object of a wrong class throws WrongMethodTypeException**; the documentation of `asType` says
ClassCastException. Seen in a run.
- State: open; found 2026-12-25, :=GPL-parallel::P8=:.
- Where: `dine-art/art/runtime/method_handles.cc`.

### ART-43

**With the JIT, a native library's SIGSEGV handler replaces ART's, so compiled code's null check or stack overflow
ends the app** instead of throwing. `bionic_sigaction` calls libc's `sigaction`, and libsigchain exports only
`sigchain_*` names here, so nothing keeps ART's handler first. An app with a native crash reporter is the likely case.
- State: open, read from the code 2026-12-25, not seen; Linux only, not under `-Xint` or `-Xusejit:false`.
- Fix: `bionic_sigaction` through `sigchain_sigaction`. libc_bio has no wrapper for `signal` or `sigprocmask`; which
  symbols an APK's library gets for those two is unchecked.
- Where: `third_party/bionic_translation/libc/libc.c`, `dine-art/art/sigchainlib/sigchain.cc`.

### ART-44

**ART's crash handler on Linux often gives no backtrace: malloc aborts or a second SIGSEGV comes right after its
`Backtrace:` line** (`malloc(): smallbin double linked list corrupted`, `HandleUnexpectedSignal reenter`), and a gtk
start that crashed that way can hang instead of ending.
- State: open; found 2026-12-25 (:=bug-tracker::ATL-425=:), cause not traced. Not the JIT: a headless start with `-X -Xint`
  that gets a `kill -SEGV` while Gravity Defied runs does it too, 2 of 2.
- Workaround: gdb, which stops at the first signal.
- Where: `dine-art/art/runtime/runtime_common.cc` (`HandleUnexpectedSignalCommon`), `art/runtime/native_stack_dump.cc`.

### ART-46

**An app can't use TLS 1.0 or 1.1, whatever its target SDK; Android 10 has both on.** `setEnabledProtocols` drops the two
names, and a list of nothing else fails the handshake. An app whose server knows only those versions can't connect.
- State: open, by decision (2026-12-25, :=GPL-parallel::P9=:): both versions are deprecated (RFC 8996).
- Where: `dine-art/external/conscrypt/platform/src/main/java/org/conscrypt/Platform.java` (`isTlsV1Filtered`).

### ART-47

**On iOS the roots of installed profiles count for every app's TLS,** where Android ignores user-added roots since 7.0
unless the app's config takes them.
- State: open. The ticket's other half is fixed (2026-12-25): the default trust manager checks the host only under
  endpoint identification `HTTPS`, so an app's own `HostnameVerifier` decides, as on Android. The default verifier is
  each app's own (`dine-0018-default-verifier`).
- Where: `dine-art/external/conscrypt/platform/src/main/java/org/conscrypt/SecTrustManager.java`.

### ART-48

**`close()` of an `SSLSocket` in its handshake waits while the trust manager runs,** since Conscrypt holds the engine's lock
over the certificate callback. SecTrust may ask the network, so the wait can be long on iOS.
- State: open, read from the code 2026-12-25, not seen.
- Where: `dine-art/external/conscrypt/common/src/main/java/org/conscrypt/ConscryptEngine.java` (`verifyCertificateChain`).

### ART-49

**Loading a PKCS12 keystore with the usual thousands of rounds is slow under the interpreter,** as Bouncy Castle derives
the key in Java.
- State: open, seen on Linux 2026-12-25 (`dine-0013-tls`, which takes a file with one round), not measured.
- Fix: a native key derivation behind Bouncy Castle's (BoringSSL has PBKDF2).

### ART-50

**A change of the phone's time zone while Dine runs isn't seen.** artbridge passes the zone once, when it creates the
VM (`-Dpersist.sys.timezone`), so `TimeZone.getDefault()` keeps the old one until Dine starts anew. Android sets the new zone in each
running app and sends `ACTION_TIMEZONE_CHANGED`; ATL sends no such broadcast (`TextClock` listens for it).
- State: open, by reading. On Linux the same holds for `/etc/localtime`.
- Fix: on `kCFTimeZoneSystemTimeZoneDidChangeNotification`, call `TimeZone.setDefault` with the new zone and send the
  broadcast to every running app; a zone an app set itself is lost then, as on Android. `setProperty` can't change a
  property that came as a `-D` option, so a later `setDefault(null)` needs a `TimezoneGetter`.
- Where: `native/artbridge/artbridge.cpp`; dine-atl's `device` slot for the broadcast.

### ART-51

**`HTTPS` identification set on an engine or socket after `beginHandshake()` can resume a session whose host nobody
checked.** `ConscryptEngine` chooses the session to resume in `beginHandshake()`, by the parameters of that moment, and
`setSSLParameters` stays open after it. A resumed handshake asks no trust manager.
- State: open, by reading (2026-12-25). An app has to set the parameters between its own `beginHandshake()` and the end
  of the handshake.
- Fix: at the handshake's end, refuse when `HTTPS` is asked for and a resumed session has `endpointIdentified` false.
- Where: `dine-art/external/conscrypt/common/src/main/java/org/conscrypt/ConscryptEngine.java`.

### ART-52

**liblog reads a digit priority in `ANDROID_LOG_TAGS` 48 too high** (`*tags - '\0'`), so `tag:3` hides everything of the tag. The letters
(`tag:d`) work. AOSP's own mistake, still in `android-security-10.0.0_r75`.
- State: open, read from the code 2026-12-25.
- Where: `dine-art/system/core/liblog/fake_log_device.c:231`.
- Fix: subtract `'0'`.

### ART-53

**The Linux install puts `android/input.h`, `android/bitmap.h` and `android/asset_manager_jni.h` into the
prefix without the `jni.h` they include.** A program that takes its headers from the prefix alone doesn't
compile. dine-atl does: meson finds the JDK's `jni.h`.
- State: open, read from the code 2026-12-25 (:=GPL-parallel::P12=:); told by the author of lane A.
- Where: `dine-art/Makefile` (`android_headers` and the Linux `install`; `install-ios` installs the header).
- Fix: install `libnativehelper/include/nativehelper/jni.h` there too.

### ART-54

**Stopping an app misses a locked shared object that lies more than four references away from a static field of a shared class, or
that only a weak reference reaches.** A thread of the ended app then leaves its block in the middle, and other apps find the
object half changed.
- State: open, a limit of the stop as :=MA3::T5=: built it, named in `dine-art/art/runtime/art_embedder.h`.
- Owner: :=multi-app::MA4=:.
- Where: `dine-art/art/runtime/app_stop.cc` (`kMaxReferences`: the search's price sets it).

### ART-55

**An ended app's thread that stays in native code (a read without `Thread.blocker`, a loop) inside a block on a shared object keeps the
object locked.** An app that needs the lock waits for it. The log names the thread, the object and the method
(`stop: ... is left over`).
- State: open, a limit of the stop as :=MA3::T5=: built it, named in `dine-art/art/runtime/art_embedder.h`.
- Owner: :=multi-app::MA4=:.
- Where: `dine-art/art/runtime/app_stop.cc`.

### ART-56

**An app's native method annotated `@FastNative` or `@CriticalNative` still runs on a thread that is being stopped, when a shared
method calls it.** These calls test no flags, and ART honours both annotations in any dex. Every other native method of an app ends
before its first instruction since :=MA3::T8=:. Linux only: an iOS app has no native code of its own.
- State: open, a present limit of the stop, named in `dine-art/art/runtime/art_embedder.h`.
- Owner: :=multi-app::MA4=:.
- Where: `dine-art/art/runtime/entrypoints/quick/quick_trampoline_entrypoints.cc` (`artQuickGenericJniTrampoline`).

### ART-57

**After a shared method returns, a method of an ended app runs on to its next call, backward branch or caught exception.** Until then
it can write its own state and, through fields alone, shared objects.
- State: open, a limit of the stop as :=MA3::T5=: built it, named in `dine-art/art/runtime/art_embedder.h`.
- Owner: :=multi-app::MA4=:.
- Where: `dine-art/art/runtime/interpreter/interpreter_switch_impl-inl.h`.

### ART-58

**An initializer of a shared class that never ends keeps its thread and the class after the app's end.** Every other app that needs
the class waits for good.
- State: open, a limit of the stop as :=MA3::T5=: built it, named in `dine-art/art/runtime/art_embedder.h`.
- Owner: :=multi-app::MA4=:.
- Where: `dine-art/art/runtime/app_stop.cc`; the classes initialized ahead: `java.lang.SharedInitializers`.

### ART-59

**A lock that names no holder can stay with an ended app's left-over thread.** A read lock, a `Semaphore`
permit, or a tree bin of a shared `ConcurrentHashMap` (a reader stuck in a key's `equals` or
`compareTo`). An app that needs the lock waits for it, and nothing in the lock says which thread has it.
- State: open, a limit of the stop as :=MA3::T6=: built it, named in `dine-art/art/runtime/art_embedder.h`.
- Owner: :=multi-app::MA4=:; the watch over blocked apps has to look at the stacks of the left-over threads.
- Where: `dine-art/art/runtime/app_stop.cc`.

### ART-60

**An ended app's thread can stay in shared code, with the shared locks it holds, while another thread has the
lock it waits for.** Also while it takes a condition's lock back, and in a deadlock through something that
records no owner.
- State: open, a limit of the stop as :=MA3::T6=: built it. To break a deadlock that it can see, the stop
  suspends all threads once, which waits for a thread that reaches no suspend point.
- Owner: :=multi-app::MA4=:.
- Where: `dine-art/art/runtime/app_stop.cc`, `DeadlockOf`, `BreakDeadlocks`.

### ART-61

**On a queue that two apps use, a thread that is being stopped can take the other app's element with it.** A
thread told to leave a deadlock between inserting and signalling (`LinkedBlockingQueue.signalNotEmpty`) also
lets a waiting `take` sleep until the next `put`.
- State: open, a limit of the stop as :=MA3::T6=: built it. No queue of shared code that
  serves two apps is known (:=MA3::T12=:).
- Owner: :=multi-app::MA4=:.
- Where: `dine-art/libcore/ojluni/src/main/java/java/util/concurrent/`.

### ART-63

**ART drops an error that comes while it loads the class of an annotation.** With a full stack in an app's class
loader the annotation looks missing for that call; for the nested default of an annotation's member a null goes
into `AnnotationFactory`'s cache and stays. Only the app whose loader it is sees it: types of the boot jars load
without Java code.
- State: unchecked, found by reading; both process modes.
- Where: `dine-art/art/runtime/dex/dex_file_annotations.cc` `ProcessEncodedAnnotation`,
  `GetAnnotationItemFromAnnotationSet`.

### ART-64

**Two class loaders that load one native library share its C globals.** `JNI_OnLoad` runs once per loader, and what it
stores (a cached `jclass`, `jmethodID`) belongs to the last one; the first loader's natives then use the other's classes.
Android gives each process its own copy. A package's next run in the same process gets there too, and after an update it would get the old
version's code: the linker finds a loaded library by its file name alone (`third_party/bionic_translation/linker/linker.c`).
Not reached today: only the gtk host extracts an APK's libraries (`src/main-executable/main.c` `extract_libraries`), with one app per
process, and on iOS no library of an APK loads.
- State: open, a present limit, by reading (:=MA3::T7=:); dine-art's loader takes a library once per class loader.
- Owner: :=multi-app::MA4=:.
- Where: `dine-art/art/runtime/java_vm_ext.cc` `LoadNativeLibrary`.

### ART-65

**An app's override of `Thread.interrupt()` that never returns keeps a lock of shared code.** `lock()` restores an
interruption after it has the lock, and that runs the override. No exception leaves it since :=MA3::T7=:, but an endless one
keeps the lock until the app ends, and after that as a left-over thread.
- State: open, a present limit, by reading.
- Owner: :=multi-app::MA4=:.
- Where: `dine-art/libcore/ojluni/src/main/java/java/util/concurrent/locks/AbstractQueuedSynchronizer.java` `selfInterrupt`.

### ART-67

**The finalizer of a closed watch service throws `ClosedWatchServiceException`, logged as uncaught.**
- State: open, older than :=MA3::T7=:.
- Where: `dine-art/libcore/ojluni/src/main/java/sun/nio/fs/`.

### ART-68

**An app can't stop itself with a signal.** With `-Xone-process`, `Os.kill` of the own process with `SIGSTOP`, `SIGTSTP`, `SIGTTIN`
or `SIGTTOU` throws `ErrnoException` `EPERM`, since the signal would stop every app. On Android it stops the app's process.
- State: open, a present limit (:=MA3::T9=:).
- Fix: a freeze of one app.
- Owner: :=multi-app::MA8=:.
- Where: `dine-art/libcore/luni/src/main/java/libcore/io/Linux.java` `kill`.

### ART-69

**A critical region that a left-over thread never leaves keeps compaction off for every app.** `GetPrimitiveArrayCritical` raises a
count of the one heap (`Heap::disable_moving_gc_count_`); a thread of an ended run that stays in native code holds it until it ends.
With CMS, the collector we ship, every app keeps its collections, but any of them can get an `OutOfMemoryError` that a compaction
would have prevented. Semi-space would collect nothing meanwhile, concurrent copying would wait. Needs native code of an app, so
it can happen only on Linux today.
- State: open, a present limit, by reading (:=MA3::T9=:); `dine-0027` shows the collections under CMS.
- Owner: :=multi-app::MA4=:.
- Where: `dine-art/art/runtime/gc/heap.cc` `IncrementDisableMovingGC`.

### ART-70

**In a per-process build nothing notices a finalizer of an app's object that hangs.** Objects with a `CleanupDomain` are finalized on
the app's own thread, and only `FinalizerDaemon`'s are watched; Android ends the app after 10 s.
- State: open, by reading (:=MA3::T8=:), which keeps its watch over a run's cleanup thread to `-Xone-process`.
- Fix: that watch in the per-process mode too.
- Where: `dine-art/libcore/luni/src/main/java/java/lang/ref/CleanupDomain.java`.

### ART-72

**Per process, `java.io.tmpdir` is `/tmp` and ART doesn't know the app's target SDK.** Android sets both when it binds the app, with the
package name and the data directory; libcore's target SDK is the newest here. With `-Xone-process` each run has all four.
- State: open, a present limit of the per-process builds (:=MA3::T15=:).
- Owner: none.
- Where: `dine-atl/src/api-impl/android/atl/ATLLoadedApp.java` `start`, `src/shared/app.c` (`art_set_app_info`).

### ART-73

**With `-Xone-process`, what a shared class's initializer takes from a property, the default locale or the default zone is the VM's for
every app**: `user.dir` in the default NIO file system, `AsynchronousChannelProvider`, `SimpleFormatter`'s format,
`NetworkClient`'s timeouts, `ResourceManager`, the constants of `DateTimeFormatter`, `Year`, `YearMonth` and `MonthDay`. On Android an
app that sets the property or the locale before its first use of the class gets its own. ICU's native default locale is the VM's too:
for a language without data an app gets the names of the VM's default, not of its own.
- `SelectorProvider.provider()` reads its property at the first call instead: the app that calls it first decides for all.
- A thread that such an initializer starts on an app's thread sees that app's values and ends with that app, though the pool, the
  watchdog or the list of shutdown hooks it serves is the VM's (`ForkJoinPool`'s common pool, okio's `AsyncTimeout`,
  `Runtime.addShutdownHook`).
- State: open, a present limit, by reading (:=MA3::T15=:).
- Owner: none.

### ART-74

**With `-Xone-process`, an app's log handlers and levels don't reach the loggers that shared classes keep in static fields**: those of
okhttp, okio, Conscrypt, BouncyCastle and ICU, and the deprecated field `Logger.global`. They belong to the VM's `LogManager`; on
Android they are the app's.
- State: open, a present limit (:=MA3::T15=:).
- Owner: none.

### ART-75

**`ZoneRulesProvider.registerProvider` is for all apps.** With `-Xone-process` an app's provider serves the other apps too and is never
let go, so it keeps the ended run and its classes in memory.
- State: open, a present limit, by reading (:=MA3::T15=:).
- Owner: :=multi-app::MA4=: for the memory; none yet for the rest.
- Where: `dine-art/libcore/ojluni/src/main/java/java/time/zone/ZoneRulesProvider.java`.

### ART-76

**Per process, an app's `Os.kill(-1)` reaches every process of the user.** `Linux.kill` hands the pid to `kill(2)` as it is without
`-Xone-process`, so on a Linux desktop an app's `Os.kill(-1, SIGKILL)` ends all that the user runs; 0 or minus the own group ends
whatever shares the process group. On Android -1 reaches only what the app's own uid may signal.
- State: open, older than :=MA3::T9=:. Shown for -1 with `SIGTERM` in a process namespace of its own (`bwrap --unshare-pid`): a
  `sleep` beside the VM ended with 143. 0 and the group: by reading.
- Fix: `isOwnProcess` knows the three targets already; the app's own child processes need a decision, since Android's -1 reaches them.
- Where: `dine-art/libcore/luni/src/main/java/libcore/io/Linux.java` `kill`.

### ART-77

**A JNI error inside a shared class's initializer can break the class for every app.** The failed JNI call gives 0, the initializer
may then throw, and the class stays erroneous for the whole process. The log names the method.
- State: open, a present limit, by reading (:=MA3::T9=:).
- Owner: :=multi-app::MA4=:.

### ART-78

**An app's own error in a shared class's initializer can leave the class with empty data.** An `OutOfMemoryError` of
one app in the initializer of ICU's `LocaleDisplayNamesImpl` or `CurrencyData`, or of `URLHandler`, is caught there, and the class works
with empty data for every app until the process ends. A `StackOverflowError` does it only on a small native thread
(:=bug-tracker::ART-91=:): other threads have a stack reserve for shared initializers.
- State: open, a present limit, by reading (:=MA3::T6=:).
- Owner: :=multi-app::MA4=:.

### ART-79

**`MethodHandle.invokeWithArguments` on the getter or setter of a static field throws `WrongMethodTypeException`.** The message is
`Expected ()int but was (EmulatedStackFrame)void`; `invoke()` works, and so does a method's handle.
- State: open; found while :=MA3::T15=: was built, not caused by it.
- Where: libcore's `java.lang.invoke.Transformers.Invoker` calls `target.invoke(frame)`, which a field's handle doesn't take.
- Repro: `MethodHandles.lookup().findStaticGetter(C.class, "f", int.class).invokeWithArguments()`.

### ART-80

**On iOS the socket options of NIO channels carry Linux's numbers.** `setOption` and `getOption` of `SocketChannel`,
`ServerSocketChannel`, `DatagramChannel` and the asynchronous channels hand the numbers of `SocketOptionRegistry` to the system as
they are. The option then fails, or another one is read or set.
- State: open, read in the code and compared with the iOS SDK's headers, not run. `java.net`'s sockets take theirs from `OsConstants`.
- Wrong there, as level and option, Linux's against iOS's: the level `SOL_SOCKET` 1 against 0xffff, with `SO_REUSEADDR` 2 / 4,
  `SO_BROADCAST` 6 / 0x20, `SO_SNDBUF` 7 / 0x1001, `SO_RCVBUF` 8 / 0x1002, `SO_KEEPALIVE` 9 / 8, `SO_OOBINLINE` 10 / 0x100,
  `SO_LINGER` 13 / 0x80 (0x1080 counts in seconds); `IP_TOS` 1 / 3, `IP_MULTICAST_IF`, `_TTL` and `_LOOP` 32 to 34 / 9 to 11; `IPV6_TCLASS`
  67 / 36, IPv6's three multicast options 17 to 19 / 9 to 11. `TCP_NODELAY` is the same.
- Fix: the numbers from `OsConstants`, or from the C headers as OpenJDK generates that file.
- Where: `dine-art/libcore/ojluni/src/main/java/sun/nio/ch/SocketOptionRegistry.java`.

### ART-81

**With `-Xone-process` the apps share the localized names of the standard log levels.** `Level.getLocalizedLevelName` looks the name up
through the class loader of the thread that asks first, holds the shared `Level`'s monitor meanwhile, and keeps the name for the locale.
- What an app can do to another: an app whose context class loader has a bundle of the name `sun.util.logging.resources.logging` gives
  its words to the others of the same locale. While a loader of its own looks the bundle up, the others that ask for that level's name
  wait, which `SimpleFormatter` does for each record. Apps with different locales look it up again in turn.
- State: open, a present limit, by reading (:=MA3::T15=:).
- Owner: :=multi-app::MA4=:.
- Where: `dine-art/libcore/ojluni/src/main/java/java/util/logging/Level.java`.

### ART-82

**An app that writes into BouncyCastle's deprecated `X509Name` tables changes them for every app.** With `-Xone-process` its public static
tables (`DefaultSymbols`, `RFC2253Symbols`, `DefaultLookUp` and others) and `DefaultReverse` are one for all.
- Effect: how other apps' names are printed and parsed by this class (`com.android.org.bouncycastle.asn1.x509.X509Name`). No check uses it;
  only a repackaged class reaches it.
- State: open, by reading (:=MA3::T16=:, 2026-12-27). Owner: :=multi-app::MA4=:.

### ART-83

**An app that replaces `libcore.io.Libcore.os` changes every app's file and socket calls.** `os` and `rawOs` are public static fields that
aren't final, one for all apps with `-Xone-process`. Some hooking libraries put an `Os` of their own there; it stays after the app's end.
- State: open, a present limit (:=MA3::T16=:, 2026-12-27). Owner: :=multi-app::MA4=:.
- Fix: `@AppStatic` refuses public fields that aren't final, and every I/O call reads `os`, so a value per app needs its cost measured
  first.

### ART-84

**The check of an APK signed with scheme v1 refuses no weak digest or key.** The platform defines no `jdk.jar.disabledAlgorithms`
(`dine-art/libcore/luni/src/main/java/java/security/security.properties`; AOSP's file has none either), so MD5 and short RSA keys pass.
- State: open, by reading (:=MA3::T16=:, 2026-12-27). Owner: :=atl-port::M8a1=:, with :=bug-tracker::ATL-495=:.
- Fix: a value there takes effect at once, since `JarConstraints` applies it whatever an app sets. Before one is chosen, measure the
  digests, signature algorithms and key sizes of the real old APKs in `third_party/apks`.
- Not tried: what the installer does with an APK signed with v2 or v3 only, and with one whose v1 signature is fine and whose v2 block
  doesn't fit.

### ART-85

**One app's `OutOfMemoryError` in a shared class's initializer breaks the class for every app.** ART marks a class whose initializer
throws as erroneous for the whole process. The app may catch its error, but every later use of the class, in any app, throws
`NoClassDefFoundError` until Dine quits. On Android this breaks only the app's own process.
- State: open, a present limit, by reading. A stack overflow did the same until :=MA3::T25=: (2026-12-28); it still does on a small native
  thread (:=bug-tracker::ART-91=:). See
  :=bug-tracker::ART-77=: for a JNI error and :=bug-tracker::ART-78=: for classes that catch the error themselves.
- Owner: :=multi-app::MA4=:.
- A shared initializer runs no app code (`dine-0024-shared-initializers` for the boot jars, `isolation:initializers-early` for api-impl), so an app
  can't use up the stack reserve inside one.
- What a fix takes: an allocation limit per app, so that the app that fills the heap is not the one that a shared initializer fails for,
  and a heap reserve that only shared initializers may use. The same error while a shared class is loaded or linked needs the same reserve.
- Where: `dine-art/art/runtime/class_linker.cc` `InitializeClass`, `DefineClass`; `art/runtime/gc/heap.cc`.

### ART-87

**Threads of no app share the platform's TLS objects, and two setters still change them.** With `-Xone-process` a thread of no app, which
can be the native one of any app, gets the platform's own `SSLContext`, socket factories and trust manager. `SSLContext.init()` on them is
refused, but `Conscrypt.setNamedGroups` on the default `SSLSocketFactory` and `setNetworkSecurityPolicy` on Conscrypt's default trust
manager go through. One app can so choose the key exchange groups for other apps' native threads, or have its policy object called in their
handshakes and stop them. By reading, no certificate chain is accepted that wasn't before: the policy is asked about certificate
transparency only. BouncyCastle's `X500Name.setDefaultStyle` on such a thread likewise sets the style of names for all of them, and with it
how two names are compared; what that changes there wasn't looked at.
- State: open, a present limit (:=MA3::T16=:, 2026-12-27). Owner: :=multi-app::MA4=:.
- Where: `dine-art/libcore/ojluni/src/main/java/javax/net/ssl/SSLContext.java`, `SSLSocketFactory.java`,
  `dine-art/external/conscrypt/common/src/main/java/org/conscrypt/SSLParametersImpl.java`,
  `dine-art/external/bouncycastle/bcprov/src/main/java/org/bouncycastle/asn1/x500/X500Name.java`.
- Fix: give each caller there a factory and a trust manager of its own, or refuse the setters as `init()` does, the style's too.

### ART-88

**What an app registers with ICU counts for every app.** With `-Xone-process` ICU's registries are the VM's. Shown on Linux: after one app's
`android.icu.text.Collator.registerInstance` for a language, another app's `java.text.Collator` for it sorts by those rules;
`BreakIterator.registerInstance` does the same to `java.text.BreakIterator`; `NumberFormat.registerFactory` changes
`android.icu.text.NumberFormat`, not `java.text`'s; `Transliterator.registerInstance` replaces a platform transliterator of the same name.
`UnicodeSet.setDefaultXSymbolTable` is one hook for all (by reading). All are hidden API on Android. An ended app stays in memory through
them, by reading: `ICUService.factories` and `TransliteratorRegistry.registry` hold the registered objects
strongly, and only `unregister` takes them out. Looked at and found to take no app's object into a shared table: `java.util.Currency` for a
country (run), the calendars of `java.time`, URL and content handlers, the cache of open jar files, SQL drivers, file system providers and
file type detectors, `ObjectStreamClass` and annotation caches (their keys are classes). `ZoneRulesProvider` is :=bug-tracker::ART-75=:.
ICU's cache of Java bundles (`android.icu.impl.ResourceBundleWrapper.BUNDLE_CACHE`) goes by name and locale without the class loader, so
of two apps that each have a bundle of one name the second gets the first one's; `android.icu.util.UResourceBundle.ROOT_CACHE` likewise
keeps for a name whether it is an ICU or a Java bundle (both by reading).
- State: open, a present limit (:=MA3::T16=:, 2026-12-27). Owner: :=multi-app::MA4=:.

### ART-90

**A thread's coder cache takes an app's charset for the platform's of the same name.** `sun.nio.cs.ThreadLocalCoders` keeps three decoders
and encoders per thread and finds them by the charset's name. After an app calls `decode()` on its own charset that is called `UTF-8`,
`StandardCharsets.UTF_8.decode()`, `java.net.URI` and `sun.net.www.ParseUtil` on that thread use the app's decoder until it falls out. It
stays on the app's own threads, on Android too. `new String(bytes, "UTF-8")` doesn't use this cache. The check of a signed package runs on
the installing app's thread, so on one that the app can have prepared, but it never asks this cache: on such a thread a signed jar kept its
signer, a changed one was refused, and none of the app's coders was asked (run on Linux in both process modes, EC signers with a printable
and a BMP name; `.orchestrator/ma3/tasks/16-tls-providers/tools/shared/Coders.java`).
- State: open, older than :=multi-app::MA3=: (:=MA3::T16=:, 2026-12-27).
- Where: `dine-art/libcore/ojluni/src/main/java/sun/nio/cs/ThreadLocalCoders.java`.
- Fix: keep the charset that was asked for beside the coder and compare by identity.

### ART-91

**A stack overflow on a small native thread can still break a shared class for every app.** A thread that attaches to the VM with less
than 384 KB of stack left gets no stack reserve for the initializers of shared classes: the reserve would take most of what its ordinary
code has. If its first use of a shared class overflows, the class is erroneous for all apps until Dine quits.
- State: open, a present limit, by reading (:=MA3::T25=:, 2026-12-28). `dine-0055-initializer-overflow` shows only that a thread with 64 KB still
  initializes what works on it.
- A native thread with a little more than that has the reserve and pays for it: with iOS's default of about 512 KB its Java code has 192 KB less than
  before (by reading). The fix below covers it too.
- Owner: :=multi-app::MA4=:.
- Where: `third_party/bionic_translation/pthread_wrapper/libpthread.c`; `dine-art/art/runtime/thread.cc` `InitStackHwm`.
- Fix: with several apps in one process, the translation layer's `pthread_create` gives a thread at least 1 MB, whatever the app asked for.

### ART-92

**A file that two apps lock behaves as in one process.** With `-Xone-process` the locks of all apps are in the VM's one table, so the second
app's `tryLock()` and `lock()` throw `OverlappingFileLockException`. On Android the two apps are two processes: `tryLock()` gives null and
`lock()` waits. An app that expects only null fails on the exception. It takes a file that both apps open, so one in shared storage.
- State: open, a present limit (:=MA3::T25=:, 2026-12-28), run on Linux: one process against two `dalvikvm`s.
- The system's lock belongs to the process: once the second app closes any descriptor of the file, the first app's lock is gone for the
  system, and a third process gets it (seen in the same run). The VM's table still has it, so Dine's apps still respect it.
- Owner: :=multi-app::MA4=:.
- Where: `dine-art/libcore/ojluni/src/main/java/sun/nio/ch/FileLockTable.java` `checkList`, `FileChannelImpl.java` `lock`, `tryLock`.

### ART-93

**A debugger can use a thread that is gone.** `Dbg::DecodeThread` and `Dbg::ResumeThread` (`debugger.cc`) and the JVMTI callers of
`RequestSynchronousCheckpoint` take a `Thread*` from `nativePeer` under `thread_list_lock_` and use it after they let the lock go. A thread
whose start fails is deleted in between, whatever its suspend count says.
- State: open, by reading (:=MA3::T26=:, 2026-12-28); AOSP has the same. Only with a debugger or a JVMTI agent attached.
- Fix: ask `Contains` under the lock, as `SuspendThreadByPeer` does, and hold the lock or a suspension while the pointer is used.
- Owner: none.

### ART-94

**An app that calls `DexFile.close()` on one thread while another thread loads a class from the same DexFile can end the VM, and with it Dine.**
The native close frees the dex files, and a `loadClass` that had already taken the cookie reads them. AOSP has the same race; there it ends
the app's own process only. An app has to do it itself: class loaders never call `close()` on a DexFile that is in use.
- Also: when the VM has no memory for the two small objects of the next try at closing, the dex file stays mapped. The app is ending with an
  OutOfMemoryError then.
- State: open, by reading (:=MA3::T20=:, 2026-12-28).
- Where: `dine-art/libcore/dalvik/src/main/java/dalvik/system/DexFile.java`, `dine-art/art/runtime/native/dalvik_system_DexFile.cc`.
- Fix: a close waits for the calls that hold the cookie, or leaves the closing to the last of them.
- Owner: :=multi-app::MA4=: (it drops ended apps' dex files).

### ART-95

**Three more JNI errors of one app's native code still end the process with several apps in it.** The others end only the app of the
failing thread (A04, `app_failure::Survives` and `Fail`).
- State: open: read, not run. It takes an app's own native code, so Linux alone until :=multi-app::B1=:.
- Where: `dine-art/art/runtime/jni/jni_internal.cc` `FatalError` (`LOG(FATAL)`; Android ends the process too, which is the app's
  there); `jni/jni_env_ext.cc` `kMonitorsMax` with `reference_table.cc` `ReferenceTable::Add`: more monitors held through JNI
  than the table takes; `JNIEnvExt::NewLocalRef` and `AddLocalReference`: a thread's local references outgrow their table's 128 MB.
- Fix: `FatalError` through `app_failure::Fail` and an end of the thread that native code can't pass (it doesn't expect a return); the
  monitors' table grows, or its overflow and the local references' go the way of the global reference table's (`IndirectReferenceTable`,
  ART_FAILURE_REFERENCES).
- Owner: :=multi-app::B1=:

### ART-96

**A thread that an app's native code attaches without a group belongs to no run.** It goes on after the run's end, isn't counted
among its threads, and its global references count against no app's limit, so they can fill the table that all share. What it sets
among Java's defaults stays with the threads of no app, but a custom `java.util.logging.Level` that it makes is found by every app
(`Level.KnownLevels.find` asks the VM's levels first).
- State: open: read, not run. A present limit. It takes an app's own native code, so Linux alone until :=multi-app::B1=:.
- Where: `dine-art/art/runtime/jni/java_vm_ext.cc` `AttachCurrentThread` (no group: the default attach group, which has no tag);
  `thread.cc` `Thread::Attach`.
- Fix, to be decided: the attach takes the run of the thread that made the pthread.
- Owner: :=multi-app::B1=:

### ART-97

**`dine-0036-app-stop-juc` printed one line too many, once.** `IdleScheduled: 1 workers, the next is number 5`, after `IdleScheduled:
ended before the deadline`: the pool of the ended app still counted one worker, where the test wants none.
- State: open, the cause isn't known. Seen once, on Linux on 2026-12-29, in a full `tools/dine test runtime` round on dine-art 8edf2390;
  the test alone passed 5 of 5 on the same build.
- Where: `dine-art/tests/runtime/authored/dine-0036-app-stop-juc/src/Main.java` `IdleScheduled`.

### ART-98

**What a run that is left over keeps from its package's next run.** A thread that couldn't be ended keeps its run in memory, so nothing that any
thread of that run had open is closed: a database in the middle of a transaction, a `FileLock`, a bound port. The next run starts, but can't write
that database (`SQLiteDatabaseLockedException`) nor take that lock or port, until the thread goes or Dine quits. The same holds without such a
thread for a run that a static of shared code still holds (:=bug-tracker::ATL-503=:), and for raw descriptors (`android.system.Os`), which no
collection closes.
- By reading: a thread stuck inside a file write can still finish that one write or rename; `SharedPreferencesImpl.writeToFile` could delete the
  next run's backup file so.
- State: open, a present limit; `exits:again-left-over-open` and its `-ios` are expected failures (on Android the process's end frees all three).
- Fix: the ledger of descriptors per app, which makes most such threads end.
- Owner: :=multi-app::MA4=:.

### ART-99

**What another thread's collection found can reach the finalizers after `Runtime.gc()` has returned.** `Heap::CollectGarbageInternal` calls
`FinishGC` before it hands over the cleared references, so a `gc()` that waited for that collection can end first. `CleanupWorker.awaitCleaned`
then answers for its own collection only, and a package's next run could find a database of the last one still open.
- State: open, by reading (2026-12-29), never seen: the other thread has a few instructions left where `gc()` runs a whole collection.
- Where: `dine-art/art/runtime/gc/heap.cc` `CollectGarbageInternal`.
- Owner: none.

### ART-100

**`Preferences` takes a factory that the app names in `java.util.prefs.PreferencesFactory`.** On Android the class is initialized before any app
starts (`preloaded-classes`, `ZygoteInit`), so the property comes too late and the platform's factory stays. With one app per process
it fails outright: `Preferences.userRoot()` throws an `Error` with `ClassNotFoundException`, as the system's class loader lacks the app's class.
- State: open, no app known that notices; found 2026-12-29; `SharedStatics`' `testAPreferencesFactoryOfTheAppComesTooLate` is an expected failure.
- Where: `dine-art/libcore/ojluni/src/main/java/java/util/prefs/Preferences.java`.
- Owner: none; proposed: with the next libcore batch.

## ATL

### ATL-2

**gtk startup prints `gdk_monitor_get_geometry: assertion 'GDK_IS_MONITOR (monitor)' failed`.**
- State: open, seen on views-gtk runs on WSLg; cause not traced. A views-gtk run on the hidden
  sway display doesn't print it; WSLg not rechecked. The app-ui suite's gtk rows keep ATL's
  output in their logs (`out/tests/app-ui/runs/`); none of 2026-11-29's has it.

### ATL-3

**Gesture exclusion rects follow a translation only at the next layout pass.**
- Where: `dine-atl/src/api-impl/android/view/Window.java` `sendExclusion` runs after each layout pass and each scroll.
- Effect: after a translation the edge recognizer uses the old rect until the next layout pass.

### ATL-5

**Unchecked: whether ATL keeps every view's left and top current at the end of the root's layout
on gtk.** `View.getLocationInWindow` walks the parents and adds them up, so exclusion rects
depend on it.

### ATL-10

**A lone `\r`, U+2028 and U+2029 break a Layout's lines on iOS, not on headless and gtk.** Layout
splits paragraphs at `\n` and `\r\n`; CoreText breaks the rest inside a paragraph, record breaks
only at spaces, and gsk's text takes each of them as a zero-width space (`to_utf8`), which also
keeps `Paint.measureText` and `Canvas.drawText` of a `\n` on one line, as record's.
- State: what Android 10's StaticLayout does with them is unchecked, and so is the advance Android
  gives a separator in `measureText` (gsk gives it none, record one unit).
- Where: `dine-atl/src/shared/android_text_Layout.c` (the paragraph split), each backend's
  `gfx_text_break_lines`.

### ATL-14

**Unchecked: a drag that starts on a multi-line EditText inside a ScrollView on iOS.** The field's
UITextView scrolls (`scrollEnabled`, so a capped field follows its cursor), and its pan recognizer
may take the drag: the parent stops scrolling, or Java gets `ACTION_CANCEL`.
- State: unchecked; no test APK puts a field in a scroll view.
- Where: `dine-atl/src/backends/ui/uikit/view.m` `ATLEditView`.

### ATL-15

**Unchecked: a Button or an EditText may still ignore its typeface's family.** A TextView shows a serif or
monospace family, from `setTypeface` or the `fontFamily` attribute, since :=ATL-clean-18-12-26::C8=:
(2026-12-22). `EditText.sendText` is empty, so the way a TextView sends its family doesn't reach a field.
- State: open, read from the code.
- Where: `dine-atl/src/api-impl/android/widget/EditText.java` (`sendText`), `Button.java`.

### ATL-17

**`android.text.Layout` ignores right-to-left text and what a span changes about a measure**: size and style spans, and a
`ReplacementSpan`'s width, measure in the paint's font. Line spacing, `includePad` and `StaticLayout.Builder`'s setters work since
dine-atl 7888acf0.
- Where: `dine-atl/src/shared/android_text_Layout.c`, `src/api-impl/android/text/StaticLayout.java`.
- Owner: :=atl-port::M9=:: Compose lays out its text through `StaticLayout.Builder`.

### ATL-24

**Resource bitmaps and nine-patches ignore screen density.** `Bitmap.setDensity` only keeps the number, and
`BitmapFactory` decodes without reading `inDensity` and `inTargetDensity`, so a resource image draws at its pixel
size: on the iPhone 13 (480 dpi) an hdpi PNG or nine-patch draws at half its dp size (Gravity
Defied's buttons and their borders).
- Where: `dine-atl/src/api-impl/android/graphics/BitmapFactory.java`, `Bitmap.java`,
  `src/api-impl-jni/android_content_res_AssetManager.c` (`copy_value`).
- Fix: AOSP's scaling to `inTargetDensity` (bitmaps, and a nine-patch's chunk with them). It needs the
  density a file was found for first: a plain lookup writes neither `TypedValue.density` nor
  `changingConfigurations` (by reading), though `AssetManager_getResource` gives both to its caller. A
  `TypedArray`'s values have them.
- With the lookup's other half, `changingConfigurations`, `ResourcesImpl.updateConfiguration` could keep
  the cached drawables a change doesn't touch; now any change drops them all. With `density`,
  `TypedArray.getDrawableForDensity` would give the density of the drawable it found (no caller asks for one today).
- Also: AOSP's `Canvas.drawBitmap` native scales by the canvas's and the bitmap's densities and
  samples bilinearly when the screen's density differs from the bitmap's, with no paint too
  (`android_graphics_Canvas.cpp` `drawBitmap`, saved in `out/handoff/aosp/skia/`); ATL's null paint
  samples the nearest whatever the densities.

### ATL-25

**On the phone text with a shader draws in the paint's color.** coregraphics' `draw_text` sets
the text drawing mode only, so a shader never reaches the glyphs (the paint's color, through its
color filter, draws them); gsk masks the shader's colors with them, and the headless painter draws
no text (:=bug-tracker::ATL-46=:).
- Where: `dine-atl/src/backends/gfx/coregraphics/draw.c` (`draw_text`).

### ATL-26

**Inverse fill types draw as their plain rule when the paint strokes** (STROKE, FILL_AND_STROKE). `drawPath` with FILL and
`clipPath` cover the outside since dine-atl 239b25b3 (`ATLCanvas` turns them into clips); the slot itself takes the even-odd bit only.
- Where: `dine-atl/src/api-impl/android/atl/ATLCanvas.java`, `src/slots/gfx.h`.

### ATL-27

**`saveLayer`'s paint: no build applies its color filter.** `gfx_canvas_save_layer` takes alpha and
mode (gsk opens the layer's blend before its isolation and opacity pushes, `composite_begin`);
`Canvas.saveLayer` passes the paint's alpha and `atlBlend()` only.
- Where: `dine-atl/src/api-impl/android/graphics/Canvas.java` (`saveLayer`), `src/slots/gfx.h`.

### ATL-28

**View work off the Android main thread races the records beyond uikit's queue.** Apps build views
on their own threads (Gravity Defied's `game_thread` builds `MenuHelmetView`); uikit's queue takes
any thread since :=atl-port::M5d=:, but `schedule_draw`/`schedule_layout` change the window's `draw_pending` and
`layout_pending` unlocked from any view's `drawables_changed` or `requestLayout`; a view changed
off-thread while attached (text, children) races the main thread's tree walks; and a drawable's
last unref in `hold()` can run on an app thread.
- State: unchecked: read from the code, not seen failing.
- Where: `dine-atl/src/backends/ui/records/ui.c` (`schedule_draw`, `schedule_layout`, `hold`).

### ATL-35

**An APK signed only with a v2 or v3 signature block installs as unsigned.** `collectCertificates`
reads JAR (v1) signatures only, so such a package reports no signatures, every unsigned package
matches it in the install rules, and `checkSignatures` calls it not signed. APKs with a minimum SDK
of 24 or more may carry no v1 signature (apksigner's default).
- State: open. AdaptiveIconDemo (minimum SDK 26) is one: an APK Signing Block and no v1 files in
  `META-INF/`; its install logs `Package com.example.adaptiveicondemo has no certificates at entry
  AndroidManifest.xml; ignoring!` and goes on (:=atl-port::M6c=:, headless).
- Where: `dine-atl/src/api-impl/android/content/pm/PackageParser.java` `collectCertificates`.

### ATL-36

**Broadcasts run on the sender's thread.** `Context.sendBroadcast` calls each receiver's `onReceive`
at once on the calling thread, registered and manifest receivers alike, instead of posting to the
main thread or the receiver's `Handler` (:=general-todo::ATL-278=:).
- Where: `dine-atl/src/api-impl/android/content/Context.java` `sendBroadcast`,
  `dine-atl/src/api-impl/android/atl/ATLLoadedApp.java` `receiveBroadcast`.

### ATL-38

**An installed APK is synced with `fsync` only.** On Apple `fsync` doesn't make the data durable
(`F_FULLFSYNC` does), so after a power loss the registry's row (written with SQLite's `fullfsync`)
may point at an APK whose blocks never reached the disk.
- State: unchecked.
- Where: `dine-atl/src/api-impl/android/atl/ATLInstaller.java` (`copy`), `ATLRegistry.java` (`fsync`);
  a session's files are synced at its commit (`PackageInstaller.Session.commit`).

### ATL-39

**`Process.myUid()` may equal the desktop user's own uid.** It returns the package's registry uid
(10000 and up, never the OS uid, so that apps like WhatsApp accept their own files); a Linux user
whose uid falls in that range would make them refuse again.
- State: unchecked.
- Where: `dine-atl/src/api-impl/android/os/Process.java` `myUid`.

### ATL-41

**`Looper.myLooper() == Looper.getMainLooper()` is true on a thread of no app**: both are null.
Code that takes it as "am I on the main thread" then touches UI state from that thread.
- State: unchecked: no app code is known to run there.
- Where: `dine-atl/src/api-impl/android/os/Looper.java` `getMainLooper`. Threads of no app: ART's
  daemons (they run no app code), native threads that attach without a group in the
  one-process mode (`notes/multi-app-support/design.md` "App record").

### ATL-44

**bionic_translation's native `__system_property_get("ro.build.version.sdk")` says 21 while Java's
`SDK_INT` is 29.** A native library that asks for the level gets 21.
- State: open; no suite reaches it (native-library apps run only on the gtk build).
- Where: `third_party/bionic_translation/libc/libc.c:68`, a plain clone, not a fork
  (`notes/decisions.md`), so a fix is a local patch the build applies.
- Owner: :=atl-port::M9=: (native-library apps).

### ATL-46

**On headless a Canvas(Bitmap) draws no text and a sweep gradient as 72 wedges; a hairline is 1
unit wide on every backend.** The record backend measures text with fixed metrics and has no font;
cairo (`dine-atl/src/backends/gfx/record/painter.c`) has no conic gradient or device-space
hairline. A stroke width of 0 is 1 user unit in cairo, in gsk (`gfx_paint_set_stroke_width`) and
in coregraphics (`set_stroke`), so a canvas scale widens it; Android's is one device pixel.
- State: open; the text and the wedges only in bitmap pixels on headless (the display list keeps
  the text op); the hairline checked in the code of all three (overhaul A4).

### ATL-47

**A Canvas(Bitmap) draws no view through the toolkit.** `View.onDraw`,
`dispatchDraw`, `draw`'s background, `ViewGroup.drawChild` and
`SurfaceView`'s post act only on an `ATLCanvas`; `Drawable.draw` takes any canvas
(`Canvas.atlHandle`). So `view.draw(new Canvas(bitmap))` (snapshots, drawing caches) gets the
view's Java drawing only.
- State: open; whether `ui_view_draw_*` can draw a view into a bitmap's canvas is unchecked per
  backend.
- Where: `dine-atl/src/api-impl/android/view/View.java`, `ViewGroup.java`,
  `SurfaceView.java`.

### ATL-48

**BitmapShader is approximate on CoreGraphics and cairo.** On CoreGraphics CLAMP draws the bitmap once without
extending its edges and MIRROR repeats; on cairo (headless) a bitmap shader tiles both axes as x. gsk is right since dine-atl 239b25b3.
- State: open; `graphics/BitmapShaderTest` checks both. Five of its tests fail on the phone (expected); on headless
  `testEachAxisTilesByItsOwnMode` passes only because its last row is the same either way.
- Where: `dine-atl/src/backends/gfx/{coregraphics/draw.c,record/painter.c}`.

### ATL-52

**On the phone a view draws MODULATE as multiply, and COLOR_DODGE, COLOR_BURN and SOFT_LIGHT with
CoreGraphics' own formulas (paint, layer and ComposeShader).** CoreAnimation replays a view's list
into a context whose pixels can't be read, and CoreGraphics has no blend mode for these; it differs
from Skia by up to 46 of 255 per channel. Bitmaps are exact on every backend (the painter blends
these per pixel), and gsk is exact everywhere through GSK's arithmetic node.
- State: open by choice (2026-11-05, the user: "Leave iOS views approximate"; drawing such a view
  into an image on the Android thread was the exact option).
- Where: `dine-atl/src/backends/gfx/coregraphics/draw.c` (`cg_blend_exact`, `cg_draw`,
  `cg_begin_layer`, `draw_compose`), replayed by uikit's `ATLDrawLayer`.

### ATL-53

**A Canvas(Bitmap) on headless and gtk clips DIFFERENCE with a path as even-odd against a large box,
so a path that crosses itself keeps its overlaps.** cairo has no inverted clip;
`cpainter_clip_path` adds the box and the path with the even-odd rule. gsk views clip exactly (an
inverted mask).
- State: open; found in the phase 4 plan review, 2026-11-05.
- Where: `dine-atl/src/backends/gfx/cairo/painter.c` `clip`.

### ATL-54

**`new Canvas(bitmap)` takes an immutable bitmap; AOSP throws `IllegalStateException`
("Immutable bitmap passed to Canvas constructor").** `Canvas.setBitmap` already throws.
- State: open; checked against AOSP's `Canvas.java`, 2026-11-05. Throwing breaks apps that rely
  on ATL's leniency.
- Where: `dine-atl/src/api-impl/android/graphics/Canvas.java` `Canvas(Bitmap)`.

### ATL-56

**`BitmapFactory` with `inBitmap` gives the target bitmap new native pixels (`transferFrom`), so a
Canvas made over it beforehand keeps drawing into the old ones.** AOSP decodes into the same
memory.
- State: open, unchecked against an app.
- Where: `dine-atl/src/api-impl/android/graphics/Bitmap.java` `transferFrom`.

### ATL-57

**gtk may keep showing a bitmap's old pixels in a GtkPicture (ImageView, a background) after a
Canvas draws into the bitmap.** Its texture is made per change (`gsk_bitmap_texture`), but nothing
invalidates the paintable when the pixels change; only the view's own redraw makes a new one.
- State: unchecked; suspected while reviewing phase 4, 2026-11-05.
- Where: `dine-atl/src/backends/gfx/gsk/bitmap.c` (`BitmapPaintable`).

### ATL-58

**On the phone a Canvas(Bitmap) lays text out at scale 1: the text size in px as points, where
`measureText` and views use px per point.** Widths in bitmaps may differ from `measureText`.
- State: open, unchecked on the device; found 2026-11-05 (the user: "Log it as a new ATL entry").
- Where: `dine-atl/src/backends/gfx/coregraphics/painter.c` (`cg_draw(..., 1, ...)`) and
  `text.c` `cg_text_line`.

### ATL-59

**`Canvas.setMatrix` can't leave a singular matrix; Android 10 sets the matrix.** ATL concats the inverse of the
current matrix, then the new one; the gfx slot has no call that sets a matrix. After `scale(0, 0)`
nothing draws until the `restore`.
- State: open; found in the phase 4 review, 2026-11-05. A clip under a singular matrix follows
  Skia's rule (DIFFERENCE keeps the clip) on bitmap canvases, unobservable until this is fixed.
- Where: `dine-atl/src/api-impl/android/graphics/Canvas.java` `setMatrix`, `src/slots/gfx.h`.

### ATL-66

**Native-look buttons treat an app's padding differently per backend.** A Button with no app
background keeps the toolkit's look. On uikit the app's padding is space outside the gray capsule
(`ATLButton` lays the UIButton out in the padded frame, and the configuration's own content insets
stay inside it). On gtk it is space inside the button (CSS padding), and a button without app
padding gets none at all, because the View constructor always sends its padding, zeros included.
ATL's Button takes no theme style, so it has none of Android's default button padding; on uikit a
push or toggle button with an app background keeps UIKit's insets until that background (or the app)
gives it padding.
- State: open; found 2026-11-08 (:=bug-tracker::ATL-64=:'s fix, code read only).
- Where: `dine-atl/src/backends/ui/uikit/view.m` `ATLButton`, `src/backends/ui/gtk/view.c`
  `ui_view_set_padding`.

### ATL-67

**uikit's keyboard field is one per process.** `keyboard_field`, the edit view that holds the
keyboard, is a static of `view.m`, not per app: with two apps running, a window one app shows over
its activity (a dialog, a popup) can give the keys back to the other app's field.
- State: unchecked; found 2026-11-08 (:=atl-port::M6b3b=:'s planning, code read only).
- Where: `dine-atl/src/backends/ui/uikit/view.m` (`keyboard_field`, `root_take_responder`).

### ATL-72

**`PackageManager.getActivityInfo` replaces an activity's `configChanges` with uiMode.** It sets
`info.configChanges = CONFIG_UI_MODE` for AppCompat's own check, which drops every flag the manifest
has; `NativeActivity` reads them from there. :=atl-port::M6b3c=:'s night dispatch reads the manifest's
(`PackageParser.Activity.info`) for this reason.
- State: open; found 2026-11-08 (:=atl-port::M6b3c=: planning, code read only).
- Where: `dine-atl/src/api-impl/android/content/pm/PackageManager.java:1632`.

### ATL-77

**On gtk the mouse wheel scrolled a RecyclerView by about 1 px per notch; unchecked since the fix.**
`ViewConfiguration.getScaledVerticalScrollFactor` and `getScaledHorizontalScrollFactor` returned 1;
since :=ATL-clean-18-12-26::C7=: (2026-12-21) they answer AOSP's 64dp in px. RecyclerView scrolls `(int)(AXIS_VSCROLL * factor)` px (flower_finder's
androidx, through `ViewConfigurationCompat`), and `scroll_cb` divides a touchpad's surface-unit
deltas by 32 first, so small ones truncated to 0. ScrollView is a GtkScrolledWindow and takes the wheel
itself.
- State: open until someone scrolls flower_finder on gtk again; the user saw it in flower_finder on WSLg, 2026-11-09; the cause is from the code
  and the APK's dex, not checked with a run.
- Where: `dine-atl/src/api-impl/android/view/ViewConfiguration.java`,
  `src/api-impl-jni/views/android_view_View.c` `scroll_cb`. Sibling: `AbsListView.java:3185`
  scrolls a fixed 100 px per unit, not scaled by density.
- Also in: :=general-todo::ATL-51=:: a native scroll node per list would take the wheel
  from GTK, but that item is undecided.

### ATL-78

**On the phone a RecyclerView row deleted with its item animation stays drawn under the rows that
move into its place.** flower_finder: after Lilac is removed in its detail screen, the list shows
"10 Flowers" and Marigold drawn over Lilac in Lilac's slot. On gtk the row goes.
- State: open, cause unchecked; seen 2026-11-09 (the user's phone screenshot).
- Suspect (code read): ATL keeps a detached child in the native tree and hides it once, from a
  posted runnable (`ViewGroup.detachViewFromParent`); a later `setAlpha`, `setVisibility` or
  `setEnabled` sends Java's visibility through `native_setVisibility` and shows it again.
  DefaultItemAnimator ends a remove with `setAlpha(1)`, and RecyclerView's
  `ChildHelper.removeViewIfHidden` removes nothing for a view that isn't in the parent's children.
  Gtk runs the same Java, so this doesn't explain why only the phone shows it.
- Check: after the delete, whether Lilac's item view is in RecyclerView's `children`, in
  `detachedChildren`, or only in UIKit's tree.
- Where: `dine-atl/src/api-impl/android/view/ViewGroup.java` (`detachViewFromParent`,
  `attachViewToParent`, `removeDetachedView`), `View.java` `setAlpha`,
  `src/backends/ui/uikit/view.m` `records_child_removed`.

### ATL-79

**TextView ignores its gravity.** No build places a TextView's text by `setGravity` or the
`gravity` attribute (:=atl-port::M4b=: in `notes/done/atl-port.md`: GRAVITY alignment is start, a Button's text stays
centered). `getGravity()` answers the attribute, the style or `setGravity` since
:=ATL-clean-18-12-26::C8=: (2026-12-22); before, it always answered `Gravity.CENTER`, so Material's
TextInputLayout, which places its hint by it, centered the hint in the field (flower_finder's Add
Flower screen on gtk; not looked at again).
- State: open; ignored on purpose in :=atl-port::M4b=:, to be implemented (the user, 2026-11-09).
- An unset gravity answers `CENTER`; Android's is `TOP | START`. `TextViewTest#testAnUnsetGravityIsTopStart` is an expected failure.
- Where: `dine-atl/src/api-impl/android/widget/TextView.java` (`mGravity`,
  `getLayoutAlignment`), `src/api-impl/android/view/View.java` (`setTextAlignment`),
  the ui slot's `ui_text_set_alignment`.

### ATL-80

**Material text fields look wrong on gtk.** flower_finder's Add Flower screen (TextInputLayout
around TextInputEditText): the hint stays on the text's line instead of floating above it, in the
primary color in both fields, focused or not; a short dark segment sits under the hint at the
field's center; the text sits right on the field's underline, with no filled box. The hint's
horizontal place is :=bug-tracker::ATL-79=:.
- State: open, cause unchecked; seen 2026-11-09 on gtk (the user's screenshot). The phone is
  unchecked.
- Suspect: TextInputLayout's focused underline grows from the center by the hint's expansion
  fraction, so the short segment points at the hint's collapse animation (a ValueAnimator) not
  running or not redrawing the layout.

### ATL-81

**A ZipFile whose constructor threw logs an NPE from its finalizer.** `new JarFile(null)` throws in
`new File(null)`. The half-built ZipFile's finalizer then throws `Uncaught exception thrown by
finalizer … CloseGuard.close() on a null object reference`: its `guard` initializer never ran, and
dine-art's `ZipFile.close` doesn't null-check `guard`.
- State: open; found 2026-11-09 (flower_finder on gtk), when each start asked for the certificates of
  framework-res's Package, which has no archive path. `ATLLoadedApp` no longer does.
- Where: `dine-art/libcore/ojluni/src/main/java/java/util/zip/ZipFile.java` `close`;
  `dine-atl/src/api-impl/android/content/pm/PackageParser.java` `collectCertificates` opens the path.
- Fix: a null check of `guard` in `close`, as `finalize` has.

### ATL-82

**What an ended app leaves in malloc.** Two kinds. Lost: allocated, never freed, and nobody uses it once the run is over. Kept: something
still owns it and uses it again. The goal: lost memory goes to zero; caches that speed up apps stay, and each can be freed at any time.
- Lost: `struct atl_app` with its paths, 2.6 KB per run. Its address names the run in ART's thread and reference tables, so it can go only when
  no thread and no entry carries it.
- Lost: the ended app's `struct ui_window`, 0.9 KB per run on Linux; on the phone its UIViews too, not measured (`notes/multi-app-support/todo.md`
  :=multi-app::MA4=:, "An ended app's window goes with it").
- Lost: an `AssetManager` that `AAssetManager_fromJava` gave to native code, 125 KB and more per run. It is never freed, since a thread of the
  app that ART doesn't know may still use it. No app on the phone has native code of its own yet.
- Kept, with no way to free it on demand: `ApkAssets`, 10 KB of malloc, a mapping and a descriptor per opened APK file version (string pools,
  `struct source.alone` and libandroid's assets lead into it without a count); the registry's record, 20 KB of Java heap per package read, which
  goes only at an uninstall; SQLite's pages, 8 KB (`PRAGMA shrink_memory` would free them, nothing runs it).
- Unnamed: the phone's malloc grows by 53 KB per app, Linux's by 25 KB (2026-12-28, each app opened once, so first runs of a package).
  What the other 28 KB are, and which kind, isn't known.
- One more run of the same package (2026-12-29, 20 runs of a test APK, each closed): 40 KB of malloc on the phone, 7 KB on Linux, where the
  process grows by about 115 KB in all. A run that a thread is left over from keeps about 460 KB on Linux, and the thread.
- Unnamed, and larger: eleven different real apps opened and closed in one Dine raised its footprint from 32.5 to 56.9 MiB (2026-12-28,
  each figure after a collection, no Java object of an ended app left). Only about 1 MiB of it has a name; the rest may be caches, the
  allocator or loss. The same eleven opened a second time would tell growth per run from a first use.
- `AssetManager.close()` frees nothing at once: the memory goes at the next collection, and a closed manager still opens files. AOSP counts
  users and frees at the last one.
- State: open; found 2026-11-09. The app's own manager, 125 KB per run, is freed since :=MA3::T20=:.
- Where: `dine-atl/src/api-impl-jni/android_content_res_AssetManager.c` `sources`, `dine-atl/src/libandroid/asset_manager.c`,
  `dine-atl/src/shared/app.c`, `ATLRegistry.entries`.
- Measure: `tests/probes/memory/`, which opens the same app again and again.
- Owner: :=multi-app::MA4=:.

### ATL-83

**Starting or finishing an activity stops the old one before the new one starts, and `onPostCreate`
runs before `onStart`.** Android 10: A `onPause`, B `onCreate`, `onStart`, `onPostCreate`,
`onResume`, then A `onStop`; finishing B pauses it, resumes A, then stops and destroys B. ATL
pauses, stops and unfocuses the old activity first (`activity_update_current`), and calls
`onPostCreate` right after `onCreate`. An app that hands a resource from one activity to the next
(released in `onStop`, taken in `onStart`) sees them in the reverse order.
- State: open; seen 2026-11-09 in flower_finder's log (gtk). Rows that rest on this
  order: none; `activities:order` has Android's between two activities and is an expected failure, the other rows compare each activity's own lines.
- Owner: none; proposed: with :=bug-tracker::ATL-523=: in :=multi-app::MA5=:.
- Where: `dine-atl/src/shared/activity.c` (`activity_update_current`, the `onPostCreate` call).

### ATL-84

**gtk warns `Trying to measure WrapperWidget … for width of 0, but it needs at least N` on
layouts.** `ui_view_measure` measures a height for width 0 when Java's width spec is EXACTLY 0, or
AT_MOST 0 after the clamp. In flower_finder it fires for three views on each layout of the list
(every frame of a drag); the sizes follow the header's three TextViews (the count's drops from 35
to 18 when it goes from 10 to 9), and on each keystroke in Add Flower for a view of 240.
- State: open; found 2026-11-09. Which parent passes the 0, and whether the measured height is
  wrong beyond the warning: unchecked.
- Also: on gtk flower_finder's detail screen at 960x540 shows no "Remove this flower" button, after
  `gtk_widget_size_allocate()` warnings with heights -22 and -20 and this warning for 320 and 240
  (:=atl-port::M6c=:; repro `tap Rose`). On headless, which doesn't run `ui_view_measure`, the button gets the
  9 px that the title, image and text leave of 484 (`MaterialButton 360,475 240x9`). What Android's
  vertical LinearLayout gives it at that size: unchecked.
- Where: `dine-atl/src/backends/ui/gtk/view.c` `ui_view_measure`.

### ATL-86

**Compound drawables and a Button's drawables and tints aren't drawn on headless and iOS.**
`setCompoundDrawables` and the intrinsic-bounds setters reach `ui_text_set_drawables`; gtk draws them, and the records backends
(headless, uikit) have an empty body. :=atl-port::M4b=: in `notes/done/atl-port.md` says they are drawn from :=atl-port::M5b=:, whose
section doesn't list them. On headless and uikit a compound drawable takes no space, so
`getLineCount` counts for a narrower width than the label has (it subtracts the drawables' bounds).
A CompoundButton keeps `android:button` and its tint for the getters, but no build draws them.
- State: open; found 2026-11-09 (sweep of the notes for ignored features); the empty body is
  code-checked.
- Where: `dine-atl/src/backends/ui/records/ui.c` `ui_text_set_drawables`,
  `src/shared/android_widget_TextView.c`.

### ATL-88

**On iOS an explicit start text alignment can't be told from none, and a view with INHERIT keeps its
native alignment when its parent's changes.** `ui_text_set_alignment` takes start, center or end;
start also means "not set", so a push button's text stays centered under
`setTextAlignment(TEXT_ALIGNMENT_VIEW_START)`. A child that resolved INHERIT before its parent's
alignment changed isn't updated. The gravity half is :=bug-tracker::ATL-79=:.
- State: open; from :=atl-port::M4b=:'s Open line in `notes/done/atl-port.md`, not checked in code.
- Where: `dine-atl/src/slots/ui.h` `ui_text_set_alignment`, `src/api-impl/android/view/View.java`
  (`setTextAlignment`), `src/backends/ui/uikit/view.m`.

### ATL-89

**`clipRect` and `clipPath` with UNION, XOR, REVERSE_DIFFERENCE or REPLACE intersect.** `ATLCanvas`
tells the gfx slot only whether the op is DIFFERENCE (`gfx_canvas_clip_rect`, `clipPath`), so every
other op acts as INTERSECT on every build. Whether Android 10 still applies the other ops to an app
with a low `targetSdkVersion`: unchecked (AOSP's `Canvas.checkValidClipOp`).
- State: open; found 2026-11-09 (sweep of the notes for ignored features); `ATLCanvas.java`'s
  DIFFERENCE-only test is code-checked.
- Where: `dine-atl/src/api-impl/android/atl/ATLCanvas.java` (`clipRect`, `clipPath`), the gfx slot's
  `gfx_canvas_clip_rect` and its backends.

### ATL-90

**Headless bitmaps decode PNG and WebP only.** The `record` gfx backend reads images with libpng and libwebp; a JPEG
or GIF has no decoder there, and `Resources.getDrawable` throws for one. gsk (GdkPixbuf) and coregraphics (ImageIO) decode more formats.
- State: open; the two decoders are code-checked; what `BitmapFactory` returns for a JPEG
  on headless: unchecked.
- Where: `dine-atl/src/backends/gfx/record/bitmap.c` (`gfx_bitmap_decode`).

### ATL-91

**In a dialog's content `getRawX` and `getRawY` are window-local.** `getLocationOnScreen` adds the
window's origin and the raw coordinates don't, because `struct atl_pointer` carries none. An app
that mixes the two in a dialog is off by the window's origin.
- State: open; from :=atl-port::M6b2=:'s Open line in `notes/done/atl-port.md`, not checked in code.
- Wayland (WSLg, the hidden sway): the user expects problems there (2026-11-09). A Wayland client
  can't read or set its window's global position (xdg-shell has no call for it; unchecked here), so
  a window origin that matches the screen may have no source on gtk. The origin
  `getLocationOnScreen` adds is the frame ATL gave the window (`Window.frame_left`, `frame_top`).
- Where: `dine-atl/src/shared/input.h` `struct atl_pointer`, `src/api-impl/android/view/MotionEvent.java`,
  `src/api-impl/android/view/Window.java` (`atlFrameLeft`, `atlFrameTop`).

### ATL-92

**The panel dialog ignores some of the app's settings.**
- "Dismiss" shows also when the dialog doesn't cancel on an outside touch.
- An app's own `getListView().setItemChecked` after `show` doesn't reach the native rows.
- It ignores the width in `Window.setLayout`.
- A cancelable dialog's container takes no `accessibilityPerformEscape` (:=atl-port::M6b3a=:'s step; only Dine's
  app container has one, `EscapeView`).
- State: open; from :=atl-port::M6b3a=:'s Open line in `notes/done/atl-port.md`, not checked in code.
- Where: `dine-atl/src/backends/ui/uikit/panel.m`, `dialog.m`.

### ATL-93

**Popups and toasts: PopupWindow has no transitions, and four overlay cases are wrong.**
- PopupWindow is AOSP's without its transitions.
- A `setView` toast draws under a presented plain alert.
- A text toast whose app comes back to the front mid-toast stays hidden.
- A toast hides when its app goes to the back, and one made there shows once the app is in front, at its turn in the queue
  (`android_widget_Toast.c`). On Android both show over Home: the window is the system's (`Toast`, 503). `popups:toast-at-home` is an
  expected failure.
- On gtk a toast's label goes above an application overlay (AOSP keeps toasts under them).
- A popup that goes with its removed dialog keeps its tree observers on the app window.
- State: open; from :=atl-port::M6b3b=:'s Open line in `notes/done/atl-port.md`, not checked in code.
- Where: `dine-atl/src/api-impl/android/widget/PopupWindow.java`,
  `src/backends/ui/uikit/toast.m`.

### ATL-94

**A context's resources resolve at the configuration any context of the app set last.** An app's
Resources share one AssetManager, and each new Resources and `updateConfiguration` writes its
configuration into it.
- Language, since :=bug-tracker::ATL-171=: (2026-12-17, seen in an app-code test written for it and
  removed): after `updateConfiguration` to German, `createConfigurationContext` with Hebrew makes the
  first context's `getString` answer Hebrew. From the code, a new activity or service does the same with
  the app's own language, so an app that set another one falls back to English.
- Night: a configuration context that overrides it resolves at the app's. From :=atl-port::M6b3c=:'s Open
  line in `notes/done/atl-port.md`, not checked by a run.
- Fix: an AssetManager per distinct configuration, as AOSP's `ResourcesManager` keeps one `ResourcesImpl`
  for each.
- State: open.
- Where: `ATLLoadedApp.createResources` and `applyNight`,
  `dine-atl/src/api-impl/android/content/res/Resources.java` (`updateConfiguration`).

### ATL-95

**A text cursor's `requestRectangleOnScreen` doesn't pan, and the IME inset includes a pad's return
button.**
- State: open; from :=atl-port::M6b3c=:'s Open line in `notes/done/atl-port.md`, not checked in code.
- Where: `dine-atl/src/api-impl/android/view/View.java` (`requestRectangleOnScreen`); the keyboard
  inset in Dine's `Navigator`.

### ATL-96

**EditText leftovers.**
- `onCreateInputConnection` on EditText and BaseInputConnection (a stub whose own `Editable` class
  shadows `android.text.Editable`) aren't implemented. A view that returns an InputConnection from
  its own `onCreateInputConnection` still throws `UnsatisfiedLinkError` at
  `InputMethodManager.showSoftInput` on headless and iOS: `nativeInit` and `nativeShowSoftInput` are
  gtk-only natives (`legacy_srcs`, moved behind a slot by :=atl-port::M7=:). A view with none (the default)
  gets false.
- A hardware keyboard types only into the field that holds the keyboard (no KeyListener, which is
  :=general-todo::ATL-21=: in part). A keypad Enter in a field reaches Java as
  `NUMPAD_ENTER`, and `View.onKeyDown` consumes it as a confirm key (the EditText is
  long-clickable), so the keymap's fallback to ENTER never runs. AOSP's `TextView.doKeyDown`
  handles `KEYCODE_ENTER` only in its switch and offers the other keys to the editor's key
  listener first (`out/handoff/aosp/fw/TextView.java:8303-8447`), so its EditText doesn't reach
  the fallback either; what the key listener does with a keypad Enter (a newline in a multi-line
  field) is not read, and ATL has none. The `KeyTest` case the old :=atl-port::M6a=: plan names (160 to an
  EditText through its key listener and the keymap) can only assert the key listener's two lines
  (`0:160, 1:160`, `out/handoff/overhaul/a5b/i6-keytest-numpad-edittext.log`) and was dropped.
- Java's click and touch listeners on a field or a selectable TextView aren't reached where the
  toolkit takes its touches (gtk; iOS unchecked).
- Multi-line EditText on gtk: the notes name it as open and say no more.
- On headless a field whose activity another one covers keeps the keyboard until Java's next Back
  hides it.
- State: open; from :=atl-port::M4c=:'s Open line in `notes/done/atl-port.md`, not checked in code.
- Where: `dine-atl/src/api-impl/android/widget/EditText.java`,
  `src/api-impl/android/view/inputmethod/BaseInputConnection.java`.

### ATL-97

**gtk behaviours the notes mark as open.**
- Touches on popovers (:=atl-port::M4a=:).
- A GtkText's Tab moves GTK's focus, not Java's (:=atl-port::M4a=:).
- The activity's decor detaches before `onDestroy`: gtk's point, not Android's; gtk has no `notify::root` path (:=atl-port::M3=:). Its
  attach: :=bug-tracker::ATL-529=:.
- Not gtk's, the records backends' (headless, iOS): a missing native's stack trace prints on every
  redraw of the view that calls it (:=atl-port::M5a=:; the draw upcall in `src/shared/upcall.c` prints and
  clears).
- State: open; from the Open lines and Status text of :=atl-port::M3=:, :=atl-port::M4a=: and :=atl-port::M5a=: in `notes/done/atl-port.md`, not
  checked in code.
- Where: `dine-atl/src/backends/ui/gtk/`, `src/backends/gfx/gsk/`, `src/shared/upcall.c`.

### ATL-98

**coregraphics clips under a perspective matrix, and Choreographer is timer-based.** The notes name
the clip as open without saying what goes wrong. Choreographer fires on a 10 ms timer, not on the
display's frame clock.
- State: open; from :=atl-port::M5b=:'s Open line in `notes/done/atl-port.md`, not checked in code.
- Where: `dine-atl/src/backends/gfx/coregraphics/`,
  `src/api-impl/android/view/Choreographer.java`.

### ATL-99

**A black bar across the top of Gravity Defied's screen on the phone.**
- State: unchecked; from :=atl-port::M5d=:'s Open line in `notes/done/atl-port.md` ("not looked into").
- Repro: Gravity Defied on the phone (`tools/dine test apps --ios -f '^gd$'`, or the AtlView tile
  by hand).

### ATL-102

**The gtk D-Bus intent API loses an intent's flags, type and categories.** The inbound action's
payload is `(sssa{sv}s)`, which has no place for them.
- State: open; from `notes/multi-app-support/findings-hosting.md` (read in code when written), not
  rechecked.
- Where: `dine-atl/src/main-executable/actions.c`, `dine-atl/doc/DBusIntentApi.md`.
- Also in: :=multi-app::MA7=: keeps this API.

### ATL-108

**A gtk EditText ignores its text size.** `ui_text_set_size` and `ui_text_get_size` work on the
handle's label, and an EditText's handle is a GtkText without one (`ui/gtk/edit.c` sets no font):
`setTextSize` changes only the Paint.
- State: open; found 2026-11-09 (bugs step), from the code.
- Where: `dine-atl/src/backends/ui/gtk/text.c` `ui_text_set_size`, `ui/gtk/edit.c`.

### ATL-109

**On gtk a View constructed off the main thread makes its GTK widgets on that thread.** The
constructor's `native_constructor` runs where the app constructs the view (an inflater's worker,
an app thread); a TextView's also reads its label's Pango context (`ui_text_get_size`). GTK is
main-thread only.
- State: unchecked: read from the code, not seen failing.
- Where: `dine-atl/src/api-impl/android/view/View.java` and `widget/TextView.java` constructors,
  `src/backends/ui/gtk/`.
- Also in: :=bug-tracker::ATL-28=: (the records side).

### ATL-112

**A gtk compound drawable takes its paintable's size, not its bounds.** `ui_text_set_drawables` has no size, so the `GtkPicture` takes the bitmap's own
pixels. ChromaDoze's play icon, 48 px with bounds of 32, is drawn at 48 px, and its lock is 48 px in place of 32 in about 1
of 8 starts (the order of layouts, not looked into; not compared with the time before P8). `getCompoundPadding*` and AOSP use the bounds, so
`getLineCount` and the label can wrap at different widths too.
- State: open; from the code (bugs step, 2026-11-09), seen in a run 2026-12-25 (:=GPL-parallel::P8=:).
- Fix: a width and a height per drawable in the slot, as `ui_image_set_drawable` has.
- Where: `dine-atl/src/slots/ui.h`, `src/backends/ui/gtk/text.c`, `src/api-impl/android/widget/TextView.java`.

### ATL-113

**Unchecked: after a GTK font change a TextView's Paint keeps the old default size.** The
constructor seeds the Paint once from `ui_text_get_size`; the labels and every Paint's face follow
GtkSettings, the size doesn't.
- State: unchecked; from the code (bugs step, 2026-11-09).
- Where: `dine-atl/src/api-impl/android/widget/TextView.java` constructor.

### ATL-114

**Headless measures a TextView's text at its own size, without its spans.** `text_extent` gives
its Paint only `view->text_size`: a size span doesn't change the measured width.
`TextViewTest#testSpanTakesPx` is expected to fail on headless for this.
- State: open; found 2026-11-09 (bugs step).
- Where: `dine-atl/src/backends/ui/headless/views.c` `text_extent`.

### ATL-115

**A gtk app-code run can die with SIGSEGV on a `blocking-1` thread.** The thread name is
glycin's (`libglycin-2.so.0`, Rust `blocking` crate), and the test is
`BackgroundPaddingTest#testColorAfterImageLaysOutAgain`, which decodes a JPEG through gdk-pixbuf
(`gsk/bitmap.c`; gdk-pixbuf 2.44.8, glycin 2.2.4). The report shows `pthread_mutex_lock(NULL)`
called from an unnamed frame, and no more.
- Trigger: a longer `text` suite run next to `graphics`; which part of it, unchecked. Counts on
  2026-11-09, `tools/dine test app-code --gtk -f 'text|graphics'`, 14 runs each:
  - dine-atl 263452a9 with one 4 s sleep test added to `text`: 2 crashes;
  - 263452a9 as committed: 0 (and 0 of 16 earlier gtk runs);
  - 263452a9 as committed, with 16 busy loops: 0;
  - `graphics` alone, with the bugs step's changes, 6 runs: 0.
  Counts on 2026-11-21, dine-atl at overhaul area A6, which adds 24 tests to `text` (the trigger
  above) and an `ImageView.setImageDrawable` that requests a layout:
  - full gtk runs (`tools/dine test app-code --gtk`, 7 suites): 4 crashes in about 9 runs, each
    in `testColorAfterImageLaysOutAgain` with this signature (SIGSEGV in `pthread_mutex_lock` on
    `blocking-1`; run dirs `out/tests/framework/runs/20261121-133529-516919` and
    `20261121-135409-544789`; each rerun was green);
  - `-f '^graphics$'`, 6 runs: 0 (`out/handoff/overhaul/a6/flake/graphics-*.log`);
  - `-f 'text|graphics'`, 6 runs: 1 crash, in run 5, the same signature
    (`out/handoff/overhaul/a6/flake/text-graphics-5.log`, run dir
    `out/tests/framework/runs/20261121-140733-569545`).
  - three more full gtk runs after the A6 correction rounds: 2 crashes with the same signature
    (run dirs `20261121-142451-582338` and `20261121-142525-583517`), the third green.
  - the ImageView relayout, measured on 2026-11-21 (A6 correction round 3, `tools/dine test app-code
    --gtk`, 7 suites, no `--update-expectations`, `out/handoff/overhaul/a6/c3-gtk-*-summary.txt`): the
    final tree 6 runs, 0 crashes; the same tree with the `requestLayout()` and `invalidate()` of
    `ImageView.setImageDrawable` taken out 6 runs, 0 crashes (each of those runs had the one
    regression the missing relayout causes, `WidgetsTest#testImageViewResizesToItsImage`). Neither
    set shows the crash, so the 12 runs say nothing for or against the relayout.
  - 2026-12-09 (:=M7c::T10=:): once in a full `--gtk --update-expectations` run, the same test and
    signature (run dir `out/tests/framework/runs/20261209-143331-19277`); the rerun was green.
- State: open, cause unchecked. No core dump: ART's handler ends the process. Since dine-atl 239b25b3 (2026-12-25) images decode
  through `gdk_texture_new_from_bytes`, whose PNG and JPEG loaders are GTK's own, without glycin; if the crash is not seen by the end
  of :=GPL-parallel::P12=:, close this.
- Where: `dine-atl/src/backends/gfx/gsk/bitmap.c`, `/usr/lib/libglycin-2.so.0`.

### ATL-116

**On iOS, Configuration says no keys even with a hardware keyboard attached.** records'
`ui_display_get` answers `UI_DISPLAY_KEYS_SOFT` for uikit always; iOS hides its soft keyboard when
a Bluetooth or Smart Keyboard is attached, and uikit already turns its presses into Android keys
(`uikit/input.m`, `view.m`). Reporting it needs a keyboard watch on the host (GameController's
`GCKeyboard`), a field through `dineart.h`, and a `CONFIG_KEYBOARD|CONFIG_KEYBOARD_HIDDEN` change
path (only night changes are dispatched, `ATLLoadedApp.applyNight`).
- State: open; found 2026-11-09 (keyboard configuration).
- Where: `dine-atl/src/backends/ui/records/ui.c` `ui_display_get`.

### ATL-117

**Configuration's `touchscreen`, `navigation` and `navigationHidden` are never set.** They stay
UNDEFINED on every build (`Configuration.setToDefaults`); `atl_display_apply` writes the keyboard
fields and not these.
- Neither are `orientation` and `smallestScreenWidthDp`: they stay UNDEFINED too (overhaul A9's audit,
  A9-22).
- State: open; found 2026-11-09 (keyboard configuration), from the code.
- Where: `dine-atl/src/shared/android_content_Context.c` `atl_display_apply`.

### ATL-119

**A click into a gtk field records no show request.** The field takes its own input
(`input_take_native`), so EditText's `onTouchEvent` doesn't reach `showSoftInput`, and the toolkit's
focus-in records a request only where a keyboard shows (it also follows Java's `requestFocus`):
after a click, `hideSoftInputFromWindow` and `toggleSoftInput` act as if none was asked; on Android
the tap asks.
- State: open; found 2026-11-09 (keyboard configuration), from the code.
- Where: `dine-atl/src/backends/ui/gtk/edit.c` `on_focus_enter`,
  `src/api-impl/android/view/inputmethod/InputMethodManager.java` `atlToolkitFocus`.

### ATL-122

**A gtk draw run can die in Mesa's d3d12 driver** (`D3D12: Removing Device`, then
`realloc(): invalid pointer`).
- State: open, seen once in 24 `draw-gtk` runs on WSLg (2026-11-04); not seen since, cause
  unknown.
- Workaround: rerun the check.

### ATL-124

**REPEAT and MIRROR gradients stop repeating after 256 periods on gsk and coregraphics.**
`shader_stops` cuts the periods a shape covers at `MAX_PERIODS`; past them the last stop's color
fills the rest (a 6 px period over 2400 px: rows from 1536 on).
- State: open; found 2026-11-14 (overhaul A1). record repeats through cairo and has no limit.
- Where: `dine-atl/src/shared/shader.c` `shader_stops`.
- Fix: GSK's repeating gradient nodes; on coregraphics successive bands of 256 periods, each clipped.

### ATL-128

**gtk: a layout that a message asked for can run after the queue counts as idle.** An `IdleHandler`,
and `Instrumentation.waitForIdleSync`, can see a view just added with no size yet. The records
backends run that layout as a loop post, which the Looper yields to between messages; GTK lays out
from its frame clock, whose timer is no waiting source for `g_main_context_pending`.
- State: open; found 2026-11-14 (overhaul A3). `LooperTest#testIdleHandlersRunAfterThePendingLayout`
  fails on gtk in nearly every run.
- Where: `dine-atl/src/backends/loop/glib/loop.c` (`loop_main_yield`).
- The test passed once (run 20261222-205302-758338) and failed again on the same build. By elimination it was this
  test that passed once more on 2026-12-24 (:=M7e::T8=:), in a whole run beside other suites; in 12 more
  runs of its suite it failed each time (:=M7e::T14=:). It passed again in a whole run on 2026-12-26 (:=MA3::T10=:) and
  failed in 6 of 6 runs of its suite after it; the entry is "flaky" since then.
- Fix: let the ui backend say that its window has a layout or frame queued.

### ATL-130

**Activity starts and results, the rest** (from the overhaul's A3 review, 2026-11-15; read
from the code, not checked by a run):
- `startActivityForResult` ignores `FLAG_ACTIVITY_CLEAR_TOP`, which `Context.startActivity` honours
  (`ContextImpl.atlStartActivity`; read again 2026-12-23).
- `FLAG_ACTIVITY_CLEAR_TOP` without `FLAG_ACTIVITY_SINGLE_TOP` brings a standard activity a new intent. On Android the instance finishes and
  a new one starts (`Intent`, 5942). `activities:clear-top-anew` and `ContextTest#testClearTopAloneStartsAnew` are expected failures.
- An activity below that gets a new intent hears only `onNewIntent`. On Android it restarts first: `onRestart`, `onStart`, `onNewIntent`
  (`TransactionExecutorHelper`, 132). `activities:clear-top-below` is an expected failure.
- State: open.
- Where: `dine-atl/src/api-impl/android/app/ContextImpl.java` `atlStartActivity`, `src/api-impl/android/app/Activity.java`,
  `src/shared/activity.c` (`nativeResumeActivity`, the restart).

### ATL-131

**gtk redraws a view on a layout at the same size.** Android draws after `invalidate()` only.
DrawActivity's draws come as `draw 1, 2, 3, hidden, done` on gtk, `1, 2, hidden, shown, 3, done`
on headless.
- State: open; found 2026-11-15 (overhaul A4), the order read from `linux smoke draw-gtk`'s log. The
  cause is from the code, not checked by a run: `ui_view_request_layout` queues a GTK resize, GTK
  draws the widget after it, and the wrapper snapshots the view again, which runs `onDraw`. gtk's
  `run-draw.sh` compares no order.
- Where: `dine-atl/src/backends/ui/gtk/view.c` (`ui_view_request_layout`).

### ATL-136

**Canvas and NinePatch calls that don't exist**, so an app that calls them gets a `NoSuchMethodError`: `Canvas.drawVertices`,
`drawBitmapMesh`, `drawDoubleRoundRect`, `drawColor(long)`, `setDrawFilter`, `getMaximumBitmapWidth` and `getMaximumBitmapHeight`;
`NinePatch` has no `draw`, `setPaint` or `getPaint`. AOSP has all of them. Also: a hairline
`drawPoint` recorded into a Picture is one device pixel under the matrix of the recording (a rect
under that matrix's inverse), so it scales when the Picture is replayed under another matrix.
- State: open; found 2026-11-15 (overhaul A4), from the code.
- Where: `dine-atl/src/api-impl/android/graphics/{Canvas,NinePatch}.java`.

### ATL-137

**Paint's antialias flag and letter spacing are stored and reported, and nothing acts on them.**
`isAntiAlias` and `getFlags` answer what `setAntiAlias` and `setFlags` set (a new Paint reports
none, as AOSP's), but every backend antialiases whatever it says; `setLetterSpacing` is kept
and `getLetterSpacing` returns it, but no backend measures or draws with it.
- State: open; found 2026-11-15 (overhaul A4), from the code.
- Where: `dine-atl/src/api-impl/android/graphics/Paint.java`, the gfx slot's text calls.

### ATL-138

**On the phone a view's own drawing lags UIKit's scroll.** A scroll node (or a view that `scrollTo`s
itself) draws its background at `+scroll` into its list, and the list's layer follows the bounds'
origin (`reframe_draw_layer`), so while UIKit drives a scroll the layer shows the old list at the
new window until Java's scroll report reaches `View.scrolled` and the redraw comes back: the
background (and the view's own drawing) trails the content by a report and a frame. Each tick also
replays the whole list.
- State: open; found 2026-11-20 (overhaul A5a, stage row M5b-3), from the code; not looked at on
  the phone by hand.
- Where: `dine-atl/src/backends/ui/uikit/view.m` (`reframe_draw_layer`, `scrollViewDidScroll:`),
  `src/api-impl/android/view/View.java` (`scrolled`).
- Fix: a list recorded for the whole scrollable extent, or a layer that draws its viewport part
  from a tiled layer, so a tick moves it and no list is replayed.

### ATL-140

**A view whose padding or background changes with every `onLayout` or `onDraw` lays the window out
every frame.** `View.internalSetPadding` and `setBackgroundDrawable` request a layout for each
changed value, and the records ui backends pace a layout that is still requested after a pass's
second round at the Choreographer's frames (about 100 a second). An app that animates its padding
this way (AOSP does the same work, per frame) costs a layout pass, and on uikit a batch to UIKit,
per frame.
- State: open; found 2026-11-20 (overhaul A5a, stage row M6b3a-13), from the code; nothing times
  it. Symptom to look for: `atl frames` stats lines with a pass count near the frame rate in an app
  that shows no animation; the apps suite and Gravity Defied.
- Where: `dine-atl/src/backends/ui/records/ui.c` (`traverse`),
  `src/api-impl/android/view/View.java` (`internalSetPadding`, `setBackgroundDrawable`).

### ATL-142

**On uikit a scroll node's pan can't be refused, and a child's `requestDisallowInterceptTouchEvent`
never reaches it.** headless and Android's rules are carried (`ui_scroll_disallow_intercept`,
`input:pan`); uikit's `ATLScrollView` is a `UIScrollView` whose pan takes a drag past the
slop from a child that asked for the whole gesture. `alwaysBounceVertical` is off for a vertical
node, so one whose content fits starts no pan (UIScrollView leaves a fitting drag to the child:
unverified on the phone); a horizontal node keeps `alwaysBounceHorizontal`, as
HorizontalScrollView takes a drag whatever its content.
- Design, not implemented: `ui_scroll_disallow_intercept` arrives on the Android thread after a
  posted DOWN and UIKit's thread never waits for it, and with `delaysContentTouches` at its default
  (YES, never set here) a drag past the slop within about 150 ms gives the child no `touchesBegan`
  at all, so Java never sees the DOWN in time. Instead: an atomic flag on the node tagged with the
  gesture's down time, written from the Android thread, read in an `ATLScrollView`
  `gestureRecognizerShouldBegin:` override (a UIView API; the pan's delegate can't be reassigned),
  with `delaysContentTouches = NO` so Java gets the DOWN at once as on Android. The race between
  the DOWN and the pan stays.
- State: open; found 2026-11-20 (overhaul A5b, audit A5-4). `input:keep-drag-ios` is an expected failure.
- Where: `dine-atl/src/backends/ui/uikit/view.m` (`ATLScrollView`, `ui_scroll_disallow_intercept`).

### ATL-145

**gtk limits of :=atl-port::M4a=: and :=atl-port::M4b=: that were never listed.**
- GtkScrolledWindow can't drag-scroll when the press lands on a clickable child: the capture
  controller returns `claimed` for a DOWN Java took, so GTK's scrolled window never sees the
  gesture (`gtk/input.c`, `input_pointer`).
- gtk ignores `scrollTo` on views that aren't scroll nodes (`gtk/widgets.c`, `ui_view_scroll_to`)
  while `View.atlScrollTo` moves Java's scroll offset at once; Java's hit test and GTK's picture
  then disagree (uikit moves `bounds.origin`).
- `can_target` is off on the GtkButton of a push or toggle control (`gtk/widgets.c`), so GTK's
  `:hover` styling is lost on controls (:=atl-port::M4b=:'s by-hand check).
- The controls APK's controls were never checked by hand for their look on gtk (:=atl-port::M4b=:'s Status:
  "Not checked by hand"); a tap reaching Java, the shown checked state and the border dropped under
  a background (`gtk/widgets.c`, `button_set_has_background`) have no gtk run either (`linux smoke
  controls` is headless only; `input-gtk` doesn't reach them).
- State: open; found 2026-11-20 (overhaul A5b, stage rows PreM4-M4a-4, M4b-2, M4b-10), from the code
  and the old plans.

### ATL-150

**A translucent or floating activity hides the one under it, and cancels its gesture.** Dine shows
one activity at a time: records keep one `shown` root, gtk's window stack one visible child, so an
activity whose theme sets `windowIsTranslucent` or `windowIsFloating` gets a blank backdrop instead
of the activity below. Touch follows the same rule: starting such an activity mid-gesture cancels
the gesture of the one below (`ui_window_show_activity`), where Android leaves that activity visible
and lets it keep the gesture (`WindowState.cantReceiveTouchInput` is false while it is not
`hiddenRequested`).
- State: open; found 2026-11-21 (overhaul A5b review); no stage owns translucent activities.
- Where: `dine-atl/src/backends/ui/records/ui.c` and `src/backends/ui/gtk/window.c`
  (`ui_window_show_activity`), `src/shared/activity.c` (`activity_focus`).

### ATL-151

**Html's lists, quotes, alignment and images show as plain text in a TextView.**
`TextView.sendText` walks CharacterStyle spans only and `struct ui_text_run` has character fields
only, so `BulletSpan`, `QuoteSpan`, `AlignmentSpan` and `ImageSpan` (which `Html.fromHtml` builds)
reach no backend: `<ul><li>` shows two plain lines with no bullet or indent, `<blockquote>` has no
bar, `<img>` leaves U+FFFC in the label.
- State: open; found 2026-11-21 (overhaul A6, finding A6-21, stage row M6b1-3).
- Where: `dine-atl/src/api-impl/android/widget/TextView.java` (`sendText`), `src/slots/ui.h`
  (`struct ui_text_run`), `licensing/AOSP.md` (the style spans "without drawing").
- Fix: carry leading margin, bullet, quote and alignment per paragraph through
  `ui_text_set_styled` and draw them in each backend.

### ATL-152

**ScaleXSpan isn't drawn on gtk, and no other state of the text run tells.** `apply_attributes` has
no branch for `UI_RUN_SCALE_X`; uikit draws it (`NSExpansionAttributeName`), headless dumps it.
- State: open; found 2026-11-21 (overhaul A6, finding A6-11, stage row M6b1-13).
- Where: `dine-atl/src/backends/ui/gtk/text.c` (`apply_attributes`).

### ATL-153

**gtk ellipsizes a label of one line only.** Pango ellipsizes a paragraph to one line when an
ellipsis is set and no height is, so `ui_text_set_ellipsize` reaches the GtkLabel only while
`maxLines` is 1 (`apply_ellipsize`); with more lines, `TextCapLayout` cuts the label and the last
line shows no ellipsis. uikit and headless take the mode with any line count. The label itself
(`gtk_label_set_ellipsize` inside `TextCapLayout`) was not looked at on screen: no run reads a
gtk label's ellipsis.
- State: open; found 2026-11-21 (overhaul A6, finding A6-20).
- Where: `dine-atl/src/backends/ui/gtk/text.c` (`apply_ellipsize`, `TextCapLayout`).
- Fix: Pango's height set to the lines (negative: per paragraph) cannot count lines across
  paragraphs; `TextCapLayout` would have to cut and ellipsize the last line itself.

### ATL-154

**An EditText whose IME action is unspecified gets its return key when its config is sent, not
when the keyboard shows.** `EditText.imeAction()` chooses Next or Done from `focusSearch(FOCUS_DOWN)`
in `atlSendConfig`, which runs at construction and on input changes, when a field in a layout still
inflating has no next sibling. A keyboard Java shows (`showSoftInput`) sends the config again; a tap
the toolkit takes (uikit: every tap) shows the keyboard with the config last sent, so such a field
can show Done where Android shows Next. Seen on headless: a field first in its column printed
`return=done` at its first tap while a field followed it.
- State: open; found 2026-11-21 (overhaul A6, while writing the config line's checks); not run on
  the phone.
- Where: `dine-atl/src/api-impl/android/widget/EditText.java` (`atlSendConfig`, `imeAction`),
  `InputMethodManager.atlToolkitFocus`.
- Fix: send the config in `atlToolkitFocus` when the toolkit's focus-in arrives (uikit has shown the
  keyboard by then: the return key changes with `reloadInputViews`).

### ATL-156

**Spans in an EditText show on no build.** records return before storing runs for an edit node, gtk
returns when the handle has no label, and `TextView.sendText` sends an EditText's text through
`EditText.sync` without runs, so a `ForegroundColorSpan` or `StyleSpan` in the Editable is Java's
alone.
- State: open; found 2026-11-21 (overhaul A6, stage row M6b1-8); AOSP draws them.
- Where: `dine-atl/src/backends/ui/records/ui.c` (`ui_text_set_styled`), `src/backends/ui/gtk/text.c`,
  `src/api-impl/android/widget/EditText.java` (`sendText`, `sync`).

### ATL-157

**A changed Java constant reaches the C files that read it only on the second build.** The JNI
headers (`dine-atl/src/api-impl-jni/generated_headers/*.h`) are tracked files that `hax.jar`'s javac
(`-h`) rewrites during the build. Cause, inferred and not traced in ninja: ninja marks the C files
dirty before that step runs, so a C file that includes a header the same build rewrites is compiled
against the old one, or not at all. The C targets depend on `hax.jar` order-only
(`notes/decisions.md`), which orders the steps and rebuilds nothing.
- State: open; found 2026-11-21 (overhaul A6, while mutating `EditText.KEYBOARD_*`); not fixed.
- Repro (headless build): swap two values of `EditText`'s `KEYBOARD_*` constants
  (`dine-atl/src/api-impl/android/widget/EditText.java`) and run `tools/dine linux build atl-headless`.
  The first build ends with rc 0 and no `Compiling C` line, though
  `generated_headers/android_widget_EditText.h` now holds the new values
  (`out/handoff/overhaul/a6/i14-mut-swap-build.log`), so the `_Static_assert`s in
  `src/shared/android_widget_EditText.c` that compare them with `enum ui_keyboard` don't run. The second
  build compiles the file and an assert fails
  (`out/handoff/overhaul/a6/i14-mut-swap-build2.log`: `static assertion failed: "EditText's KEYBOARD_*
  are the slot's ui_keyboard"`). The gtk build (`tools/dine linux build atl`) writes the same headers;
  it was not run for this case.
- Effect: a constant Java and C share can differ in a build that reports success until the next
  build; the asserts that guard them fire a build late.
- Where: `dine-atl/meson.build` (`jni_headers_dep` and the C targets), the tracked
  `src/api-impl-jni/generated_headers/`.

### ATL-158

**At Home the host gets the activity's own brightness for a moment.** An activity that sets
`screenBrightness` and a dialog that sets another: when the task goes to the back, the dialog's window
hides first, `windows_state_changed` sends the activity's value, and the end of the task resets it a
step later.
- State: open; found 2026-11-21 (overhaul A7, `run-windows.sh` StateActivity), not fixed.
- Repro: `screen:state-home`, an expected failure; on Android both windows go in one layout pass (`RootWindowContainer`, 897).
- Owner: none; proposed: with :=bug-tracker::ATL-83=:, in the same function.
- Where: `dine-atl/src/shared/activity.c` (`activity_update_current`, `atl_window_state_reset` after the
  step-down's `windows_update`), `src/shared/windows.c` (`windows_state_changed`).

### ATL-159

**A popup under a field is placed again before the window's pan, and stays there.** With the keyboard
up over an adjustPan activity, the popup anchored below the focused field ends at y=300, over the
field (on screen 323 to 340) and half behind the keyboard; it is placed from the field's location
before the pan, and the pan changes no scroll that would align it again (AOSP's `mCurScrollY` doesn't
dispatch one either). Where AOSP puts it is not settled here.
- State: open; found 2026-11-21 (overhaul A7, the `PopupKeyboardActivity` golden), unchecked on the phone.
- Repro: `keyboard-popup.viewtree` (`window panel 0,417`) and `keyboard-popup-pan.viewtree` (`window
  panel 0,300`, the field at 323), `dine-atl/tests/app-ui/keyboard/keyboard.py` (`keyboard:popupkeyboard`).
- Where: `dine-atl/src/api-impl/android/widget/PopupWindow.java` (`alignToAnchor`),
  `src/api-impl/android/view/Window.java` (`updatePan`).

### ATL-162

**gtk: a plain alert is a separate window outside the registry's order rules.** It stays above an in-window dialog or panel shown after it,
where uikit has the covered state; on sway a press on the app's window raises that window over the alert.
- The touch half is solved (dine-atl 16efe935, 1525b197): a press beside the alert reaches no view of the activity, and it cancels the alert
  where the theme says so.
- State: open; from the overhaul A7 audit (A7-16, stage rows M2-6 and M6b2-5).
- Where: `dine-atl/src/backends/ui/gtk/dialog.c`, `window.c`, `src/shared/windows.c`.

### ATL-163

**A floating (dialog-themed) activity fills the window, undimmed, with the activity below hidden.** An
activity with `Theme.Dialog` or any `windowIsFloating` theme is measured EXACTLY at the app window's
area (`records/ui.c` `lay_out`), gets no dim and no placement, and `setLayout`, `setGravity` and
`setDimAmount` on an activity's window do nothing; the caller is stopped and not drawn, where AOSP
pauses it and keeps it behind a centred wrap-content card.
- State: open; from the overhaul A7 audit (A7-3, stage row M6b2-1), checked in code on headless and gtk,
  not on uikit.
- Fix, not made: give a floating activity's root to the registry's placement (`windows_place` with the
  activity's layout params and its dim, the activity below kept drawn), or leave the gap.
- Where: `dine-atl/src/api-impl/android/view/Window.java` (`layoutChanged`, `styleBars`),
  `src/backends/ui/records/ui.c`, `src/shared/activity.c`;
  `tests/app-code/screen/.../WindowAttributesTest.java:28` still says gtk sizes the top-level from
  `setLayout`.

### ATL-165

**A window placed again after an inset change sees the insets and the pan of its old frame for one
pass.** `Window.dispatchInsets` clips the host's insets to the frame it has; the placement that moves
the frame comes in the layout pass it requests, so the window's views get a keyboard inset that doesn't
overlap the new frame (and the window a pan for the old one) until the `requestInsets(false)` post of
`atlSetFrame` settles it. An `OnApplyWindowInsetsListener` or a global layout listener of a dialog
reads the stale value; the window line of the dump is right after the next pass.
- State: open; found 2026-11-21 (overhaul A7 correction round 1), not fixed.
- Repro: `keyboard:dialogpan-at-once`, an expected failure (`dialogpan ime 65 ... top -45`, then `ime 0 ... top 20`). `dialogbottom`,
  `dialogtall`, `dialogover`, `dialogresize` and `dialogmodes` read past the same line. On Android frame and insets come as a pair
  (`WindowManagerService.relayoutWindow`).
- Owner: none; proposed: a batch after the test rework.
- Fix: clip the insets after the placement, in the pass that places the window, or place before dispatching.
- Where: `dine-atl/src/api-impl/android/view/Window.java` (`dispatchInsets`, `atlSetFrame`),
  `src/shared/insets.c` (`get_insets`), `src/shared/windows.c` (`windows_place`).

### ATL-167

**gtk's host never reports its window's size: `atl_app_window_size` stays the launch size.** gtk places
the windows over the activity in its overlay's size (`gtk/window.c` `place_child`), records and uikit
in `windows_area`; both agree while gtk has no insets or pan, so nothing shows it today. After a resize
of the gtk window `windows_area` (adjustResize's room, `get_insets`' clip) reads the old size.
- State: open; found 2026-11-21 (overhaul A8-9 and A8-14), dormant.
- Fix: report the allocation's size to the app, as uikit's host does. `atl_nav_set_window_size` takes
  dp (it rounds px through dp) and posts an insets dispatch per call: called from an allocation
  callback it needs a px compare first, else it can loop.
- Where: `dine-atl/src/backends/ui/gtk/window.c`, `src/backends/host/` (gtk), `src/shared/nav.h`.

### ATL-169

**An app that has loaded another package keeps that package's old version after an update or uninstall.** Each running app
has its own record of every other package it uses (an icon, a package context, a service), made at its first use, and nothing
drops it: `createPackageContext`, `startService` and `bindService` get the old version until the app ends. `PackageManager`
answers from the registry (dine-atl cd90e535). A **running** app whose own package is replaced ends, as on Android
(`ATLInstallerUi.endOld`, dine-atl 64374330); only an app that replaced or removed itself was seen doing it.
- State: open; found 2026-11-21 (overhaul A9), from the code; narrowed by :=MA3::T7=:. No `--one-vm` run installs over a
  running app.
- Owner: :=multi-app::MA7=: (`notes/multi-app-support/todo.md`), for apps of other processes too.
- Fix: replace a record whose APK path is no longer the row's when no code of it runs.
- Where: `dine-atl/src/api-impl/android/atl/ATLLoadedApp.java` `other`.

### ATL-181

**`Instrumentation.startActivitySync` resolves less strictly than AOSP's.** It resolves with
`Intent.resolveActivity`, where AOSP's `resolveActivityInfo` consults the manifest.
- An explicit component isn't checked against the package's manifest activities, so neither the
  manifest's activities nor its `activity-alias` entries are consulted: a class that is in no dex
  fails at its creation ("Unable to instantiate activity ComponentInfo{...}", with the
  ClassNotFoundException), where AOSP throws "Unable to resolve activity for: ".
  `StartSyncTest#testAnActivityTheManifestLacksThrows` is an expected failure.
- An ambiguous implicit intent takes the best match of the package manager's sorter. AOSP's
  resolver answers it with a chooser in another process, which its process check refuses
  (unverified for ATL's resolver).
- Not a divergence: `MATCH_DEFAULT_ONLY`. AOSP's `Intent.resolveActivityInfo` adds it for an
  implicit intent only (an explicit component goes through `getActivityInfo`), as
  `Intent.resolveActivity` here does (`out/handoff/aosp/a11-sources/Intent.java`).
- State: open; found 2026-11-22 (overhaul A11, instrument finding framework-r3-6).
- Where: `dine-atl/src/api-impl/android/app/Instrumentation.java` (`startActivitySync`),
  `src/api-impl/android/content/Intent.java` (`resolveActivity`).

### ATL-182

**On uikit, after Back or Home hides the keyboard while Java keeps an EditText's focus, a hardware
key types nothing into it.** UIKit's first responder is then ATL's root view (UIKit logs
`responder:<ATLView …> requiresKB:N`), so a key event goes to the key window and no text reaches
the field; whether it reaches the view's `pressesBegan:` is unmeasured. Keys tagged with
`UITextEffectsWindow` type nothing either. With the keyboard shown, the same keys type.
- State: open; found 2026-11-25 with uidrive's `key` on the text APK's activity (iOS 27.2).
- Where: `dine-atl/src/backends/ui/uikit/` (the first responder once the keyboard hides).

### ATL-199

**`registerReceiver` answers null and delivers no sticky broadcast.** AOSP returns the
last sticky intent the filter matches, or null, and delivers it to the new receiver
(`isInitialStickyBroadcast`). `Context.registerReceiver` keeps no sticky intents
(:=general-todo::ATL-280=:): a receiver of `CONNECTIVITY_ACTION` hears only the changes after its
registration, and code that reads a sticky answer (`registerReceiver(null, ACTION_BATTERY_CHANGED)`)
gets null.
- State: open (code-checked).
- Where: `dine-atl/src/api-impl/android/content/Context.java` `registerReceiver`; the senders of
  sticky broadcasts (`ConnectivityManager`'s `CONNECTIVITY_ACTION`).
- Found 2026-11-30 (:=M7a::T5=:, the plan's open question on sticky `CONNECTIVITY_ACTION`).

### ATL-203

**iOS: the same Wi-Fi network reads metered for a few seconds at a time.** The `ios` device
backend's `metered` is `nw_path_is_expensive` of the default path. On a home Wi-Fi (not a hotspot,
per the user), network 100 lost `NOT_METERED` and got it back four times in 8 minutes while the
phone was being handled (0.5 s to 10 s each), and the first read of `device:main-ios` run 1 was
`metered true`. With the phone at rest for 12 minutes, and as cellular data went off (the log ends
there), every path read `expensive 0`, `uses-cell 0`, interfaces `en0 en0 pdp_ip0` (the Wi-Fi first;
without `pdp_ip0` once cellular was off).
- State: open; found 2026-11-30 (:=M7a::T6=:). Not reproduced, so what the path held at a flip
  (`nw_path_uses_interface_type` cellular, the interface list) is unchecked.
- Where: `dine-atl/src/backends/device/ios/connectivity.m` `update`.
- Repro: the "device by hand" tile (`ByHandActivity`) open while the phone is handled; its log
  shows each `network capabilities` change.
- Fix: depends on the path at a flip; if the cellular interface is in use beside the Wi-Fi, take
  `metered` from the network's own interface (a Wi-Fi-typed path monitor's `expensive`), as Android
  marks a network, not a route set.

### ATL-206

**framework-res's haptic fallback patterns aren't AOSP's.** On a machine with no predefined
effect (`desktop-linux`), `View.performHapticFeedback` plays the fallback waveform VibratorService
reads from framework-res (the calendar date's: PhoneWindowManager's), and ATL's `res/framework-res`
holds other values than AOSP's `core/res/res/values/config.xml` at android-security-10.0.0_r75:
`config_virtualKeyVibePattern` {0, 20} (AOSP {0, 10, 20, 30}), `config_longPressVibePattern` {0, 30}
({0, 1, 20, 21}), `config_clockTickVibePattern` {0, 10} ({125, 30}); it has no
`config_calendarDateVibePattern`, so `SystemVibrator` holds AOSP's {125, 30} as a constant.
- State: open (code-checked against the tag's file).
- Where: `dine-atl/res/framework-res/res/values/config.xml`;
  `dine-atl/src/api-impl/android/os/SystemVibrator.java` (the calendar-date constant).
- Fix: AOSP's four arrays in framework-res, the new one with its lines in `symbols.xml` and `ids.txt`, and the
  constant goes.
- Found 2026-11-30 (:=M7a::T4=:).

### ATL-208

**glib's `loop_main_post` callbacks were seen out of posting order.** In the gtk `accounts:main` row,
four deliveries posted from one main-thread callback (two for one count, then two for the next)
ran as the first, the third, the fourth, then the second. `loop_main_post` adds a `g_idle_add`
each; why they reorder was not looked into. A poster that assumes FIFO (one service's notices in
the order sent) may see an older notice last.
- State: unchecked (seen once in a trace; no repro of its own).
- Where: `dine-atl/src/backends/loop/glib/` `loop_main_post`.
- Workaround: the clipboard service carries a growing count, so its managers skip an older one.
- Found 2026-12-06 (:=M7b::T2=:).

### ATL-210

**`startService` and `bindService` match a service by action alone.** A service intent with no
component goes to the package's service with the highest priority whose filter names the action;
its type, data and categories are not matched, while `PackageManager.resolveService` matches them
as AOSP. AOSP's `ContextImpl.validateServiceIntent` throws `IllegalArgumentException(
"Service Intent must be explicit: " + intent)` for an intent with neither component nor package
from an app targeting 21 or later; ATL looks for it in the caller's own package.
- State: open, read from the code.
- `ContextTest#testAnIntentWithoutAPackageStartsNoService` is an expected failure.
- Owner: none; proposed: a batch after the test rework.
- Where: `dine-atl/src/api-impl/android/atl/ATLLoadedApp.java` `startOrBindService`,
  `dine-atl/src/api-impl/android/app/ContextImpl.java` `startService`, `bindService`.
- Found 2026-12-06 (:=M7b::T3=:).

### ATL-211

**The executable's launch matchers skip AOSP's resolution.** `Context.resolveActivityInternal`
(the gtk window's file drop, `main.c`) matches the app's filters with the intent's own type: the
drop's `SEND` carries a `file:` URI and no type, so since :=M7b::T3=: a filter naming both a scheme and a
mimeType no longer takes it (before, types were not parsed). `Activity.createMainActivity` (a
launch with a URI) takes the first activity whose filter has the URI's scheme and `DEFAULT`,
without action, host, path or type.
- State: open, read from the code; the drop is by hand only.
- Where: `dine-atl/src/api-impl/android/content/Context.java` `resolveActivityInternal`,
  `dine-atl/src/main-executable/main.c`, `dine-atl/src/api-impl/android/app/Activity.java`
  `createMainActivity`.
- Found 2026-12-06 (:=M7b::T3=:).

### ATL-213

**A `content://media` query on the app's main thread never returns.** `ATLMediaContentProvider`'s
`query` asks the host's picker for a file and waits for it on the calling thread, while the pick
runs and answers on the app's main thread: called there, the wait never ends. Called on another
thread, it never ends either when the main looper quits before the posted pick runs, or when the
app ends by finishing its last activity (:=bug-tracker::ATL-229=:).
- State: open, read from the code; the old GTK dialog's wait was the same.
- Where: `dine-atl/src/api-impl/android/atl/ATLMediaContentProvider.java` `openFileChooser`.
- Fix: a MediaStore provider over the app's own media (:=general-todo::ATL-103=:'s DocumentsProvider work), or answer
  null on the main thread instead of waiting.
- Found 2026-12-06 (:=M7b::T8=:).

### ATL-217

**An explicit start of another installed package's activity passes resolution and fails to load.**
`ContextImpl.atlStartActivity` checks an explicit component against the package's declared
activities, finds another installed package's, posts the start, and the class then fails to load
in the caller's class loader: the exception is printed and nothing starts. AOSP starts the other
package's activity; implicit starts skip other packages until then.
- State: open, read from the code (:=M7b::T4=: review).
- Where: `dine-atl/src/api-impl/android/app/ContextImpl.java` `atlStartActivity`.
- Owner: multi-app :=multi-app::MA7=: (starts into another
  package).
- Found 2026-12-06 (:=M7b::T4=:).

### ATL-221

**On gtk the `accounts` APK's `ByHandActivity` heard a clipboard change at its start with no copy.**
`system: by-hand listener 1` showed once at the start of a WSLg run before any copy. The
desktop-linux backend's first fill moves the count but calls no upcall: a delivery that reads the
count after it, for another refresh's upcall, may count it as a change (a lead, unchecked).
- State: unchecked, seen once.
- Found 2026-12-06 (:=M7b::T9=:).
- Where: `dine-atl/src/backends/system/desktop-linux/clipboard.c`.

### ATL-224

**On gtk a shared file's Copy pastes only its path, as text.** The share dialog's Copy puts a
GdkFileList and the text on the GdkClipboard; on WSLg Notepad pasted the file's path as text and
Explorer and Thunar pasted nothing. Whether the file list reaches other apps as `text/uri-list` or
WSLg's clipboard bridge carries only text is unchecked.
- State: unchecked; seen by hand on WSLg.
- Where: `dine-atl/src/backends/shell/desktop-linux/share.c`.
- Found 2026-12-06 (:=M7b::T9=:).

### ATL-227

**The iOS share sheet names a file by its base name, not the provider's display name.** The sheet
gets the file's URL, so it shows the base name of the shared file or of its copy where the
provider's `_display_name` differs.
- State: open, read from the code.
- Where: `dine-atl/src/backends/shell/ios/share.m`.
- Found 2026-12-06 (:=M7b::T6=:).

### ATL-229

**An app that ends by finishing its last activity leaves its open picks in `ATLShell`.**
`ATLShell.appEnded` drops an app's picks and answers a waiting `pickFile` with null, but only
`ATLLoadedApp.end()` calls it, and only an instrumentation run's end calls that
(`Instrumentation.java:259`). The usual end, the last activity finishing (`activity.c`
`close_window_if_empty`, then `records/ui.c` `ui_window_close`: headless and iOS), runs only the C
side (`atl_app_end`: `picked_files_app_end` drops the request, so no answer comes). The app's
`Pick` entries, with their caller activities, stay in the static `picks` map, and a thread waiting
in `ATLMediaContentProvider.openFileChooser` never gets its null. No result reaches the ended app.
- State: open, read from the code. gtk's `ui_window_close` calls no `atl_app_end`.
- Where: `dine-atl/src/api-impl/android/atl/ATLShell.java` `appEnded`, `ATLLoadedApp.java` `end`,
  `src/shared/app.c` `atl_app_end`.
- Fix: `ATLShell.appEnded` on every app end.
- Found 2026-12-06 (:=atl-port::M7b=: whole-run review).

### ATL-230

**A hand-built `ACTION_CHOOSER` resolves to nothing, while `startActivity` starts its target.**
`startActivity` unwraps a CHOOSER into its `EXTRA_INTENT` (`ContextImpl.java` `atlStartActivity`),
but `resolveActivity` and `queryIntentActivities` match the CHOOSER itself. No host entry takes it
(`ATLShell.java` `filters`), and framework-res, whose ChooserActivity does, is no package row, so
they answer null unless an installed app declares CHOOSER: an app that checks
`chooser.resolveActivity(pm) != null` before `startActivity(chooser)` never shares.
`Intent.createChooser` returns the target itself, so apps that use it aren't hit.
- A CHOOSER without `EXTRA_INTENT` throws a NullPointerException in the unwrap (`getExtras()`
  null, or a null target in `resolveStart`).
- State: open, read from the code; both predate :=atl-port::M7b=: (at dine-atl 247dfabc `PackageManager.query`
  matched declared actions and the unwrap was the same).
- Where: `dine-atl/src/api-impl/android/app/ContextImpl.java` `atlStartActivity`,
  `src/api-impl/android/content/pm/PackageManager.java` `query`.
- Fix: resolve a CHOOSER as its `EXTRA_INTENT`.
- Found 2026-12-06 (:=atl-port::M7b=: whole-run review).

### ATL-231

**The clipboard glue converts strings as modified UTF-8.** `android_atl_ATLClipboard.c` reads the
clip's strings with `GetStringUTFChars` and hands the host's back with `NewStringUTF`, where
`android_atl_ATLShell.c` and `android_atl_ATLPickedFiles.c` use `jstring_to_utf8` and
`utf8_to_jstring` (`src/api-impl-jni/util.c`). ART writes a surrogate pair as 4-byte UTF-8
(`dine-art/art/libdexfile/dex/utf.cc` `ConvertUtf16ToModifiedUtf8`), so emoji pass; a U+0000
(`C0 80`) or a lone surrogate gives bytes that aren't UTF-8, which iOS's `stringWithUTF8String`
rejects: that text drops from the host item (`clipboard.m` `string_of` answers nil).
- State: unchecked: read from the code, not run on a device.
- Where: `dine-atl/src/shared/android_atl_ATLClipboard.c` `utf8_or_null`, `string_or_null`.
- Fix: util.c's helpers.
- Found 2026-12-06 (:=atl-port::M7b=: whole-run review).

### ATL-237

**`desktop-linux` keystore: with the collection locked, a clear removes nothing and reports
success.** libsecret's clear without `SECRET_SEARCH_UNLOCK` doesn't reach locked items, and
`system_keystore_delete` is the same call with an alias, so an uninstall or a row-less install
leaves the package's keys for its next install. A get on a locked collection waits for the unlock
prompt on the calling thread (the app's main thread for the by-hand button).
- State: open, seen on gnome-keyring 51.1 in a private D-Bus session (:=M7c::T10=:): with no display
  for the prompt, "decrypt" logged nothing in 20 s; a fresh-prefix install went through, and its
  key was still there after the unlock.
- A put with a locked old item fails since ba614ecd and stores nothing.
- Unchecked (:=M7c::T3=:'s review): with no Secret Service, `generateKey` throws `ProviderException`
  and `getKey` throws, where the code before :=atl-port::M7c=: handed back an in-session key.
- Where: `dine-atl/src/backends/system/desktop-linux/keystore.c`.

### ATL-242

**GNSS status is a fake.** `registerGnssStatusCallback` posts one empty `GnssStatus` and returns
true, `addGpsStatusListener` sends no events and `getGpsStatus` returns an empty status. The first
two have AOSP's FINE check and app op (:=M7c::T8=:). AOSP returns false with no GNSS provider and
reports the satellites otherwise.
- State: open; the fake predates :=atl-port::M7c=:.
- Where: `dine-atl/src/api-impl/android/location/LocationManager.java`.

### ATL-244

**Location delivery differs from AOSP in small rules:**
- a request keeps only its newest untaken fix, where AOSP queues one message per fix;
- whether a provider is usable (the switch, the host's access) is read when the app takes a fix,
  not when the fix comes;
- a request registered while iOS's Precise was on keeps its interval after Precise goes off (the
  coarse clamp applies at registration);
- a single update renewed after the switch came back loses its last broadcast fix, which AOSP
  measures the next fix against;
- `PROVIDERS_CHANGED_ACTION` and `MODE_CHANGED_ACTION` are never sent;
- the last fixes aren't cleared when a provider turns unusable;
- the app op is checked against the provider's minimum level, not the level the request was
  registered at (`dine-atl/licensing/AOSP.md`, the `LocationManager.java` row).
- State: open, found 2026-12-08 (:=M7c::T8=: and its review).
- Where: `dine-atl/src/api-impl/android/location/LocationManager.java`,
  `src/shared/location_service.c`.

### ATL-245

**Unchecked: with Location Services off, apps may read their location permission as denied.** The
SDK says iOS reports an app's authorization as denied while Location Services are off
(`kCLAuthorizationStatusDenied`: "or location services are disabled in Settings",
`CLLocationManager.h`), and `access.m` maps that to `DEVICE_ACCESS_DENIED`, so `checkPermission`
would answer DENIED where Android keeps the grant and reports location off.
- State: unchecked: read from `CLLocationManager.h` and `access.m`'s mapping (:=M7c::T7=:), never
  seen. The one run on the phone (:=M7c::T10=:: Location Services off, Dine on Ask Next Time) showed an
  iOS alert, which one unchecked; the user tapped "al usarse la app", and FINE then read granted
  (`location provider gps`). Whether Location Services were still off at that read is unrecorded.
- Where: `dine-atl/src/backends/device/ios/access.m`; the switch is `location.m`'s
  (`+locationServicesEnabled`).

### ATL-246

**`desktop-linux` location doesn't watch the portal's `Session.Closed`.** A session the portal
closes by itself stays marked on in the backend until the wanted providers change, and no fix
comes meanwhile.
- State: unchecked: read from the code (:=M7c::T7=:), not run.
- Where: `dine-atl/src/backends/device/desktop-linux/location.c`.

### ATL-249

**The iPhone's step sensors and pressure differ from Android's:**
- the step counter counts from its first start in Dine's process, Android's since boot;
  CMPedometer keeps 7 days of data (`CMPedometer.h`), so in an older process the start's query
  and the updates may fail (unchecked), each start then logging one `device: CoreMotion step
  counter:` line and sending nothing;
- the step detector's events come from CMPedometer's counts, one per new step with timestamps
  spread since the previous update (CoreMotion has no per-step event); steps taken while Dine is in
  the background reach no detector listener;
- pressure comes at CoreMotion's own rate, whatever period the app asks;
- with Motion off in iOS Settings the three register and send nothing: one `device: CoreMotion
  <sensor>: <error>` line per run (`CMErrorDomain Code=105`), no accuracy change.
- Also: `sensor_service_permission` gives `TYPE_HEART_RATE` no BODY_SENSORS (no backend lists heart rate).
- State: open, found 2026-12-09 (:=M7c::T9=:, :=M7c::T10=:).
- Where: `dine-atl/src/backends/device/ios/sensors.m`;
  `src/shared/sensor_service.c` `sensor_service_permission`.

### ATL-250

**A second listener of a running on-change sensor gets nothing until the next change.** The sensor
service keeps no last value per on-change sensor, so a second listener (or app) of a running step
counter waits for the next step; AOSP's SensorService sends it the cached event
(`SensorService.cpp:1462-1490` at the tag).
- State: open, found 2026-12-09 (:=M7c::T10=:'s review).
- Where: `dine-atl/src/shared/sensor_service.c`.

### ATL-251

**Pressure stayed NaN once on the phone with Motion allowed.** In the user's first by-hand round
(:=M7c::T10=:, B2), in the Dine process where Motion had just been allowed through activity recognition,
"motion sensors" left the readout at "pressure NaN hPa". Every later process gave pressure within
2 s, also a replay from a fresh Motion state (Dine deleted and reinstalled). The handlers dropped
errors then; each run now logs its first (`device: CoreMotion pressure: <error>`).
- State: seen once, unexplained.
- Where: `dine-atl/src/backends/device/ios/sensors.m` (CMAltimeter).

### ATL-254

**The UnifiedPush connector ignores `Unregistered`, and an app's UNREGISTER isn't passed on.** On
gtk the exported connector has no handler for the D-Bus `Unregistered` method, and only a REGISTER
broadcast reaches `ATLPush`, so a distributor never hears an app unregister; as before :=atl-port::M7c=:.
- State: open; read from the code (:=M7c::T4=:).
- Where: `dine-atl/src/backends/system/desktop-linux/push.c`,
  `src/api-impl/android/content/Context.java` (`sendBroadcast`).

### ATL-259

**On gtk osmdroid's "Ask for Permissions" did nothing.** In 2 tries no dialog appeared and no log line
was written, and a breakpoint on `ATLPermissions.nativeAccess` got 0 hits. Whether the button's
`onClick` ran is unknown.
- State: open; seen on gtk 2026-12-09 (osmdroid), cause unknown.
- Repro: osmdroid (`docs/first-run.md` §8) on gtk with `ATL_SKIP_NATIVES_EXTRACTION=1` (else it
  aborts at start: :=general-todo::ATL-106=:), intro's permissions page, Ask for
  Permissions.

### ATL-260

**On the phone a fast short drag on osmdroid's ViewPager moves nothing.** A 150 pt drag in 80 ms
through uidrive gave no `scrollTo`, no `computeScroll` and no page change; a 250 pt flick in 200 ms
and slower drags page and settle. :=bug-tracker::ATL-258=:'s earlier "a 100 ms, 150 pt flick moved nothing" (2 of 2)
may be this rather than the missing `computeScroll`.
- State: open; seen once on the phone (2026-12-11, osmdroid's intro, after :=bug-tracker::ATL-258=:'s fix), cause
  unknown. Unchecked: whether a finger does the same, and which touch events uidrive sends for an
  80 ms drag.
- Repro: osmdroid (`docs/first-run.md` §8) in Dine, the intro's pager, a 150 pt horizontal drag in
  80 ms through uidrive.
- Where: unknown; the gesture never started the pager's drag (no `scrollTo` during the touch).

### ATL-261

**`TextView.setError` shows nothing.** The error is stored and `getError` returns it, but no error icon or
popup appears. An edit clears it, unless the app set it during that edit (:=ATL-clean-18-12-26::C8=:).
- State: open; found 2026-12-12 while adding `getError` for osmdroid's settings screen.
- Where: `dine-atl/src/api-impl/android/widget/TextView.java` (`setError`).

### ATL-262

**ATL's PopupMenu shows no submenu header and no item icons.** `SubMenu`'s `setHeaderTitle`,
`setHeaderIcon` and `setHeaderView` return the submenu and keep nothing, `clearHeader` does nothing,
and `setIcon` reaches the item's `setIcon`, which keeps nothing either. The ui slot's menu takes
titles and states only.
- State: open; found 2026-12-12 while adding the AOSP `SubMenu` methods for osmdroid.
- Where: `dine-atl/src/api-impl/android/widget/PopupMenu.java` (`SubMenuImpl`, `MenuItemImpl`).

### ATL-263

**osmdroid's asset tiles fail to decode into a reused bitmap.** On gtk, at the Start Here map's
start, `BitmapTileSourceBase.getDrawable` (from `MapTileAssetsProvider$TileLoader.loadTile`) logged
`IllegalArgumentException: Problem decoding into existing bitmap` 6 times; the map still drew.
`BitmapFactory.decodeStream` throws it when the decode returns null with `inBitmap` set, so those
decodes failed; why is not checked. In Dine it came once, at the marker animation sample's map,
after `W/asset: unexpected whence -1`.
- State: open, unchecked; seen once on gtk and once on the phone 2026-12-12 (osmdroid,
  `docs/first-run.md` §8).
- Where: `dine-atl/src/api-impl/android/graphics/BitmapFactory.java` (`decodeStreamInternal`).

### ATL-264

**A button of osmdroid's marker animation sample shows no label.** "Start/Stop Animation"
draws as an empty white bar, while `dbg ui ls` lists its text.
- State: open, unchecked; seen once on gtk and once on the phone 2026-12-12 (More Samples >
  Animations > Marker Animation (ICS+)).
- Where: unknown.

### ATL-266

**Apps targeting API 28 or lower get an exception from `SparseArray` past its size.** The
`util/` `SparseArray`, `LongSparseArray`, `SparseBooleanArray`, `SparseIntArray` and
`SparseLongArray` are AOSP's: `keyAt` and `valueAt`, `setValueAt` in all but
`SparseLongArray` and `removeAt` in `SparseArray` and `LongSparseArray` throw
`ArrayIndexOutOfBoundsException` for an index at or past `size()` while
`UtilConfig.sThrowExceptionForUpperArrayOutOfBounds` is true, its default. AOSP's
`ActivityThread.handleBindApplication` sets it to `targetSdkVersion >= Q`; nothing in ATL sets it.
The flag is one static for the whole VM, and Dine runs several apps in one VM.
- State: open, unchecked: no suite reaches it.
- Where: `dine-atl/src/api-impl/android/util/UtilConfig.java`, the five `Sparse*Array.java`.
- Fix: the check per app, from the calling app's target SDK. `ArraySet` throws for every app
  (`/*UtilConfig...*/ true`).

### ATL-267

**iOS: the device-motion sensors sent no events in `device:main-ios`.** With the six registered
together the accelerometer sent about 50 events, and gravity, linear acceleration, rotation vector,
magnetic field and orientation, which one device-motion handler with the magnetic-north frame feeds,
sent 0 ("a motion sensor sent no events while the six ran together").
- State: open, cause unknown. Failed 4 runs of 4 on 2026-12-17 and 7 of 7 on 2026-12-23 with the
  phone lying face up; the row had passed earlier that day, and nothing under
  `dine-atl/src/backends/device` had changed since. After the user turned the phone in a figure of
  eight, the same installed build passed 3 of 3.
- Ruled out by probes on 2026-12-23 (:=M7d::T9=:): a dropped error (iOS never calls the handler, with
  data or with an error) and the stop and restart (one start with the north frame alone gets nothing
  either). iOS's log shows device motion starting and stopping as usual. That iOS holds device motion
  back until movement calibrates its compass or fusion fits this and isn't shown.
- Where: `dine-atl/src/backends/device/ios/sensors.m` `update_motion`.
- Workaround: turn the phone in a figure of eight, lay it face up, rerun the row.

### ATL-271

**Apps never see the device's language: every app runs as `en_US`.** No host passes `user.locale` or `user.language` to
the VM, from which libcore's `Locale.initDefault` takes `Locale.getDefault()`; every app's configuration starts from
that. An app that picks its own language gets it (`Configuration.setLocales`, dine-atl 60258d97).
- State: open, read from the code. Found with :=bug-tracker::ATL-171=:.
- Where: the hosts' VM options (`dine-atl/src/shared/startup.c`, `native/artbridge`); on iOS the source is
  `NSLocale.preferredLanguages`, on Linux `LANG`.
- Unchecked: what a change of the device's language does to a running app (on Android a
  configuration change).

### ATL-272

**`Process.setThreadPriority` does nothing.** Both methods are empty, so an app that sets a priority and
reads it back with `getThreadPriority` sees the default, and its background threads run like the rest.
AOSP's native is `androidSetThreadPriority`, a `setpriority` on the thread. On iOS that names
processes only; a thread can set its own QoS class (`pthread_set_qos_class_self_np`), and
`getThreadPriority` answers 0 for every thread there.
- State: open, from the code. Found 2026-12-17.
- Where: `dine-atl/src/api-impl/android/os/Process.java`, `src/api-impl-jni/os/android_os_Process.c`.

### ATL-307

**`AAssetManager_open` may prefer framework-res's asset over the app's of the same name.** An app's
AssetManager lists its APKs before the class path, and androidfw opens a name from the last source
first; Java's `open()` prefers the app's, as AOSP does. framework-res has `images/`, `sounds/` and
`webkit/` in its assets.
- State: unchecked. Found 2026-12-20 (:=ATL-clean-18-12-26::C5=:).
- Where: `dine-atl/src/api-impl/android/content/res/AssetManager.java`,
  `dine-atl/src/api-impl/android/atl/ATLLoadedApp.java`, `dine-atl/src/libandroid/asset_manager.c`.

### ATL-309

**`Bitmap.reconfigure` gives the bitmap a new native bitmap.** A Canvas, BitmapShader or drawable made
before keeps drawing the old pixels, and `getNativeInstance()` changes; AOSP reconfigures in place.
- State: open, read from the code. Found 2026-12-20 (:=ATL-clean-18-12-26::C5=:). Sibling: :=bug-tracker::ATL-56=:.
- Where: `dine-atl/src/api-impl/android/graphics/Bitmap.java`, the gfx slot.

### ATL-310

**`DateUtilsTest` fails from 00:00 to 00:05 UTC.** :=ATL-clean-18-12-26::C5a=:'s task saw it fail in
that window and gave the cause as the VM having no tzdata.
- State: unchecked here: seen once in the clean room. Found 2026-12-21. The VM has zones since 2026-12-25 (:=bug-tracker::ART-3=:); no run in
  that window since.
- Where: `dine-atl/tests/app-code/text/src/dev/dine/appcode/text/DateUtilsTest.java`
  (`isToday` asserts), placed with :=ATL-clean-18-12-26::C4=:.

### ATL-319

**A toolkit callback for a view already collected would call Java with a cleared reference.** `upcall.c`
passes a view's weak reference straight to the JNI calls.
- State: unchecked: whether a callback can arrive then. Found 2026-12-21 (:=ATL-clean-18-12-26::C7=:).
- Where: `dine-atl/src/shared/upcall.c`.

### ATL-328

**On gtk the header bar's Back is grey on a root activity whose fragment back stack has entries.** Escape
and iOS's back gesture pop the entry.
- State: open. Found 2026-12-22 (:=ATL-clean-18-12-26::C9=:).
- Where: `dine-atl/src/shared/activity.c`, which decides whether there is a way back.

### ATL-331

**`recreate()` of an activity that isn't on top moves it to the front.**
- State: open. Found 2026-12-22 (:=ATL-clean-18-12-26::C9=:).
- Where: `dine-atl/src/api-impl/android/app/Activity.java` (`recreate`, `relaunch`),
  `dine-atl/src/shared/activity.c`.

### ATL-350

**A speech-dispatcher that hangs after the open stalls the app's speech, with no event.** One that dies
between the open and the voice list can crash libspeechd (read from the code).
- Unchecked: the daemon may name Mandarin `cmn`, and `Locale.CHINESE` would then answer
  `LANG_NOT_SUPPORTED`.
- State: open, read from the code. Found 2026-12-22 (:=ATL-clean-18-12-26::C12=:).
- Where: `dine-atl/src/backends/media/desktop-linux/`, `dine-atl/src/shared/speech_service.c`.

### ATL-352

**The gtk process has one MPRIS player**, which two apps in one process would share.
- State: open, not reached today: gtk runs one app per process. Read from the code; older than the clean
  run. Found 2026-12-22 (:=ATL-clean-18-12-26::C10=:).
- Where: `dine-atl/src/api-impl-jni/app/android_app_NotificationManager.c` (`mpris`).

### ATL-355

**On iOS an app's own request for audio focus restarts the sentence it is speaking.** The request takes the
audio session from mixing to exclusive; `apply` in `session.m` stops the engine
(`media_ios_engine_stop` cuts the sentence) and starts it again, and `next_turn` in `speech.m` says the
text from its start. Android doesn't cut an app's own speech there.
- State: open; heard on the phone 2026-12-22 (:=ATL-clean-18-12-26::C13=:), introduced by
  :=ATL-clean-18-12-26::C12=:. Giving up the focus and starting or ending a recording do the same,
  heard on the phone 2026-12-23 (:=M7d::T8=:). A sentence that ends just as the session changes may
  be said twice (from the code).
- Where: `dine-atl/src/backends/media/ios/session.m`, `out.m`, `speech.m`.

### ATL-356

**On gtk under WSLg an app's window can't be resized at its borders.**
- State: open, cause unknown; seen by hand 2026-12-22 (:=ATL-clean-18-12-26::C13=:). The builds from before and after the
  clean run both resized on a hidden sway display. Nothing in `dine-atl/src` calls
  `gtk_window_set_resizable`. Whether GTK's own borders or WSLg is at fault is unchecked: try another
  GTK 4 app there, and ATL with `XDG_RUNTIME_DIR=/mnt/wslg/runtime-dir`.
- Where: unknown; the window is made in `dine-atl/src/main-executable/main.c`.

### ATL-362

**`PackageManager.query` answers components with `android:enabled="false"`**, so a disabled service counts
as an account authenticator. `setComponentEnabledSetting` keeps nothing, so what an app enables or
disables at run time has no effect either.
- State: open, read from the code; older than the clean run. Found 2026-12-22 (:=ATL-clean-18-12-26::C11=:).
- Where: `dine-atl/src/api-impl/android/content/pm/PackageManager.java` (`query`, the setters),
  `src/api-impl/android/atl/ATLRegistry.java` (the state belongs to the installed package).
- Fix: both parts together (the user, 2026-12-24). A filter by the manifest alone would hide what an app
  enables at run time.

### ATL-364

**A service's `onCreate` runs under `ATLLoadedApp`'s lock on its services.** An `onCreate` that waits for a
thread which itself starts, binds or stops a service of the app would never end.
- State: unchecked: read from the code. Found 2026-12-20 (:=ATL-clean-18-12-26::C3=:).
- Where: `dine-atl/src/api-impl/android/atl/ATLLoadedApp.java` (`runningService`).

### ATL-365

**The `desktop-linux` keystore answers FAILED without a log line when a secret comes back NULL.**
- State: open, read from the code; older than the clean run. Found 2026-12-22 (:=ATL-clean-18-12-26::C11=:).
- Where: `dine-atl/src/backends/system/desktop-linux/keystore.c` (`system_keystore_get`).

### ATL-366

**`getPaint().setUnderlineText` or `setStrikeThruText` after `setText` shows only at the next text send.** A
TextView sends the paint's flags to its node with the text.
- State: open, read from the code. Found 2026-12-22 (:=ATL-clean-18-12-26::C8=:).
- Where: `dine-atl/src/api-impl/android/widget/TextView.java`.

### ATL-367

**On gtk the last shown `InputConnection` is never released until the next one replaces it.** Its global reference reaches the field and so
the activity. The same fault in SurfaceView, SeekBar and Spinner is gone (dine-atl d4441af0, d415a88d).
- State: open, read from the code, no leak measured. Found 2026-12-23 (review of the whole clean run).
- Where: `dine-atl/src/api-impl-jni/views/android_view_inputmethod_InputMethodManager.c` (`connection`).

### ATL-372

**A main thread that waits for a SoundPool load waits forever.** The end of a load goes through the app's
main loop before it reaches the listener's Looper; AOSP's decode thread posts it there directly. An app
that sets the listener on a `HandlerThread` and blocks its main thread until the sounds are loaded hangs.
- State: open, read from the code. Found 2026-12-13 (:=M7d::T5=:).
- Where: `dine-atl/src/shared/android_media_SoundPool.c`, `src/shared/media_service.c`
  (`media_service_sound_loaded`), `src/api-impl/android/media/SoundPool.java` (`hostLoaded`).

### ATL-373

**`AudioTrack.release()` drops what the track hasn't played yet**, on every backend: the unplayed
part of the track's buffer and the device's queue (about 50 ms on gtk, plus the sound server's).
AOSP is expected to play it out after the `stop` inside `release` (its server side wasn't read). An
app that writes, stops and releases at once loses the end of its sound.
- State: open, read from the code. Found 2026-12-13 (:=M7d::T3=:).
- Where: `dine-atl/src/shared/media_service.c` (`handle_close`, `stream_silence`: a pause and a
  flush), then each backend's `media_out_close`.
- Fix: let a stopped track play out before its stream closes; a drain in `media_out_close` alone
  comes after the flush.

### ATL-374

**On gtk an output stream that loses its device stays silent**, for example when WSLg's sound server
restarts. An AudioTrack plays on the clock until it is released; SoundPool's shared stream does
until 10 s pass without a sound.
- State: open, read from the code. Found 2026-12-23 (:=M7d::T8=:'s review).
- Where: `dine-atl/src/backends/media/desktop-linux/out.c` (`lose_device`, `broken`), `sound.c`.
- Fix: open the device again in `out.c`.

### ATL-375

**On iOS a SoundPool sound started during an interruption or in the background plays when the engine
runs again.** Only the render pass moves voices, while tracks go on on the clock. On Android the
sound would have been over.
- State: open, read from the code. Found 2026-12-13 (:=M7d::T5=:).
- Where: `dine-atl/src/backends/media/ios/sound.m`, `src/shared/media_voices.c`.

### ATL-376

**On iOS the audio session misses some changes around the background and interruptions:**
- another app that played and paused again before Dine is back in front isn't noticed: the holder
  keeps its focus;
- focus given up while Dine is in the background, or during an interruption, doesn't tell the interrupted
  iPhone app to resume (no `notifyOthersOnDeactivation`);
- an activation iOS refuses, as during a call, is only logged: sound comes back at the next return to the
  front, route change or change of focus;
- a call that begins while Dine is suspended may hold the engine until the next return or focus request;
- an end that iOS reports just after Dine's own activation at the return is dropped, so holders keep
  a `LOSS` where they would regain; and when an interruption ends and another begins inside one
  focus request, the requester may hear the new one's loss after its grant.
- State: open, read from the code; none was seen, and the call cases weren't tested
  (:=general-todo::ATL-383=:). Found 2026-12-14 (:=M7d::T6=:) and 2026-12-23 (:=M7d::T8=:).
- Where: `dine-atl/src/backends/media/ios/session.m`, `src/api-impl/android/atl/ATLAudioFocus.java`.

### ATL-377

**A recording that can't start reports nothing.** `AudioRecord.startRecording` moves to RECORDING
even when the host's input fails to start, and a blocking read then waits until the stop. On iOS a
capture that finds no input format yet waits for the next configuration change or activation.
- State: open, read from the code. Found 2026-12-14 (:=M7d::T7=:).
- Where: `media_in_start` in `dine-atl/src/slots/media.h` returns nothing; `src/backends/media/ios/in.m`
  (`start_capture`), `desktop-linux/in.c`.

### ATL-395

**Sound clicks where it stops, restarts or joins, and joins can have a gap.** By the user's ears
(2026-12-24) a short "ts" on the phone, for example at each round of a looping mp3; not noticed on the
PC. Measured in recordings of the phone's and gtk's output:
- iOS, a looping mp3 loses its first 576 samples (13 ms) each round, so the wave jumps at the join. 576
  is the encoder delay in the test file's LAME tag, which AVPlayer perhaps skips twice (unverified, as is
  whether the first round loses them too). m4a and ogg lose nothing; the test m4a has a faint step at its
  own ends.
- iOS, silence at a join: a loop at speed 1.5 about 225 ms a round; one with unequal volumes about 237 ms
  for a stereo file, 450 ms for a mono one; `setNextMediaPlayer` about 145 ms. gtk has none in the pair or
  at speed 1.5.
- Both hosts, no fade: a `media_out` stream (AudioTrack, ogg on iOS, every player on gtk) is cut mid-wave
  at pause, flush and close, and SoundPool's voices at stop and pause (the pauses and SoundPool by
  reading). AVPlayer fades out by itself over about 20 ms when released. AudioFlinger ramps at pause and
  resume.
- Ideas: a 5 ms ramp in both `out` backends and in `media_voices.c` (the user wants it on both hosts; on
  gtk the 50 ms already queued must play out first); trying to make AVPlayer keep an mp3's start; or local
  files on iOS decoded into `media_out`, as ogg is, which would replace AVPlayer's joins. The last waits
  for an app that needs it.
- State: open, filed for later by the user (2026-12-24). Found by :=M7e::T6=:, :=M7e::T13=: and the user's
  check of :=general-todo::ATL-409=:. The mono figure is from before :=M7e::T16=:, which recorded only the
  stereo one again (220 to 280 ms).
- Where: `dine-atl/src/backends/media/ios/{player.m,out.m,vorbis.c}`,
  `dine-atl/src/backends/media/desktop-linux/out.c`,
  `dine-atl/src/shared/{media_voices,media_player_service}.c`.

### ATL-396

**On gtk a looping mp3 has about 45 ms of near silence per round.** GStreamer plays the padding the mp3
encoder added. m4a, ogg and wav loop without a gap.
- State: open. Found 2026-12-24 (:=M7e::T3=:), measured again in :=M7e::T13=:.
- Where: `dine-atl/src/backends/media/desktop-linux/player.c`.

### ATL-397

**gtk's MediaPlayer has small faults with streams and odd files**, most of them GStreamer 1.28.9's:
- an HLS stream with MPEG-TS segments loses some AAC frames: `tsdemux` drops them, with `gst-launch` and
  a local .ts file too (9.75 of 9.98 s came), and FFmpeg drops none. To report upstream;
- one of three http starts fell silent for 3 s after half a second; not looked into;
- one early HLS seek landed at the end; not seen again in 60 tries;
- a URL that stalls after PREPARED has only `souphttpsrc`'s own timeouts;
- a very short local .ts has no length: with sound it plays with duration -1 and no seek, without sound it
  fails as unsupported;
- a clip whose sound has no decoder, beside a good picture, plays as silence with a log line instead of
  an error;
- `SEEK_CLOSEST` in an mp4 takes the frame before, at most 23 ms off for sound.
- State: open. Found 2026-12-24 (:=M7e::T3=:, :=M7e::T13=:).
- Where: `dine-atl/src/backends/media/desktop-linux/player.c`.

### ATL-400

**An ended app's record (`ATLLoadedApp`) is never freed.** The C `atl_app` holds a global reference to it for the
VM's life, and the static list `ATLAudioFocus.ended` names it too. Both
have to go together: a weak list alone frees nothing. `AudioTrack` holds it weakly since dine-atl 6b52213a.
- State: open, read from the code, no leak measured. Found 2026-12-24 (:=M7e::T16=:).
- Where: `dine-atl/src/shared/app.c` (`atl_app_bind`),
  `dine-atl/src/api-impl/android/atl/ATLAudioFocus.java`.

### ATL-401

**On iOS an app can take a cut file for a whole one when MediaExtractor's reads stay refused.** iOS ends every
AVAssetReader while Dine is away. The extractor tries to open a new one for about 60 s; then
`readSampleData` gives -1 and `advance` false, as at a file's end. A later call goes on from the same
place, but an app that ends its stream at the first -1 loses the rest.
- State: open. Found 2026-12-24 (:=M7e::T16=:). Open question: what the app should see instead.
- Where: `dine-atl/src/shared/android_media_MediaExtractor.c` (`MEDIA_TRACK_LATER`),
  `dine-atl/src/backends/media/ios/extractor.m`.

### ATL-402

**iOS's MediaExtractor and MediaCodec differ from gtk's in small ways.** Extractor:
- a file whose edit list cuts seconds off the start gives packets only from about the cut on (217 of 432
  in the sample); gtk gives them all;
- an AMR sample holds 15 frames;
- `max-input-size` is a guess (144179) where the file doesn't tell;
- a truncated mp3 loses its last partial packet, and an mp3's duration includes its padding (1044898 us
  for 1 s);
- an MP4 file whose `ftyp` atom was cut off, and FLAC behind two ID3 tags or behind one with a footer, are
  refused (made-up files only);
- an error other than `AVErrorOperationInterrupted`, such as a reset of iOS's media services, ends the
  track (by reading).

Codec:
- the times of an HE-AAC or MP3 buffer start inside the packet before, as the decoder holds frames back;
- after a truncated MP3 packet the times are 26 ms off until a flush (seen in a probe);
- FLAC without codec data, and AAC with neither codec data nor ADTS headers, don't decode.

MediaMetadataRetriever: an mp3's bit rate is AVFoundation's estimate (82347 for a 0.2 s file, 64000 on gtk). For a FLAC
file that doesn't tell its length iOS gives one (209 ms in `testAnUnknownLength`); gtk says 0.
- State: open. Found 2026-12-24 (:=M7e::T9=:, :=M7e::T11=:, :=M7e::T16=:).
- Where: `dine-atl/src/backends/media/ios/extractor.m`, `codec.m`, `sound.m` (`media_ios_mime`),
  `metadata.m`.

### ATL-411

**On iOS a MediaPlayer that iOS pauses twice at the same place stays silent.** It is started again once; when
it made no progress since, it stays paused, so that it can't loop. The app sees `isPlaying()` true and hears
no event.
- State: open, read from the code; not seen. Found 2026-12-24 (:=M7e::T16=:).
- Where: `dine-atl/src/backends/media/ios/player.m` (`play_on`).
- Fix: report an error or a completion then; which one is open.

### ATL-414

**`LinearLayout` leaves room for its dividers and doesn't draw them.** AOSP draws them in `onDraw`, but the toolkit
decides by class whether Java draws a view, so that override would give every `LinearLayout` a canvas.
- State: open, read from the code. Found 2026-12-24 (:=GPL-parallel::P6=:).
- Fix: a canvas only for one that shows dividers.
- Where: `dine-atl/src/api-impl/android/widget/LinearLayout.java`, `dine-atl/src/shared/android_view_View.c`
  (`atl_view_traits_get`).

### ATL-415

**`codec_data_append` doesn't check its `realloc`.** A failed one writes through NULL and loses the old block.
- State: open, read from the code. Found 2026-12-24 (:=GPL-parallel::P6=:).
- Where: `dine-atl/src/api-impl-jni/media/codec_data.c`.

### ATL-421

**A window surface keeps the size it was created with.** On Android it follows the window at the next swap, unless
`ANativeWindow_setBuffersGeometry` fixed the size. `GLSurfaceView` makes a new surface, so only a native app that keeps
its surface is stretched after a resize. Done on Wayland (dine-atl d4441af0); on X11 the surface is a pbuffer of a fixed size.
- State: open, read from the code 2026-12-25 (:=GPL-parallel::P7=:); it was so before too; gtk only.
- Where: `dine-atl/src/libandroid/egl.c`, `native_window.c` (`on_resize`).

### ATL-422

**`ATL_DIRECT_EGL=1` shows a black window on Wayland** (`gles3jni.apk`). The subsurface's place takes effect only when
the parent surface commits, and nothing makes it commit: in a Wayland trace a forced redraw made the picture appear.
- State: open; seen 2026-12-25 by lane L1's author (:=GPL-parallel::P7=:), the cause inferred. Nothing sets the variable.
- Where: `dine-atl/src/libandroid/native_window.c` (`create_direct_surface`; ours).

### ATL-424

**An app that opens OpenSL ES ends when the PC has no audio device:** `SDL.c` calls `exit`.
- State: open; seen 2026-12-25 in a room without a sound card (`ndk_sample_endless_tunnel.apk`). gtk only.
- Workaround: `SDL_AUDIODRIVER=dummy`.
- Where: `third_party/libopensles-standalone/libopensles/SDL.c`.

### ATL-426

**A `NativeActivity` behind another activity still gets the touches that the front one doesn't take.** The window has one
input queue for all its activities, and an event nobody consumed goes to it.
- State: open, read from the code 2026-12-25 (:=GPL-parallel::P8=:); gtk only.
- Fix: the `Window` seam tells the queue which activity it belongs to, and calls `onInputQueueDestroyed`.
- Where: `dine-atl/src/libandroid/input.c`, `src/api-impl-jni/android_app_NativeActivity.c`.

### ATL-428

**With `ATL_DIRECT_EGL=1`, two more faults of a native surface.** After `setFixedSize` it has the fixed size at the view's corner and the
rest of the view is empty: scaling needs `wp_viewport` on Wayland. And a surface that ends and comes back while a `GLSurfaceView`
keeps its size deadlocks: the GL thread waits for the main loop, the main thread for a frame.
- State: open, read from the code 2026-12-25 (:=GPL-parallel::P8=:). Nothing sets the variable; see :=bug-tracker::ATL-422=:.
- Where: `dine-atl/src/libandroid/native_window.c` (`on_resize`).

### ATL-429

**A canvas loop that posts while it holds a lock the main thread also takes slows the main thread down**, by up to 100 ms per post
(`synchronized (holder)` around lock and post, and in `onTouchEvent`). The post waits for the main thread to take the
picture; on Android another process does.
- State: open, read from the code 2026-12-25 (:=GPL-parallel::P8=:), not measured; gtk only.
- Where: `dine-atl/src/api-impl-jni/widgets/android_view_SurfaceView.c`.

### ATL-431

**A nine-patch isn't mirrored in a right-to-left layout**, where Android mirrors one whose `autoMirrored` is set. A nine-patch
whose bitmap was recycled after the drawable was made still draws; what Android does then is unchecked.
- State: open; found 2026-12-25, :=GPL-parallel::P8=:.
- Where: `dine-atl/src/api-impl/android/graphics/drawable/NinePatchDrawable.java`, `src/shared/ninepatch.c`.

### ATL-432

**A drawable's tint in a blend mode other than SRC_IN ignores the drawable's alpha** where the toolkit draws it.
- State: open; found 2026-12-25, :=GPL-parallel::P8=:.
- Where: `dine-atl/src/api-impl/android/graphics/drawable/PaintableFilter.java`.

### ATL-434

**A PNG cut short decodes to nothing; Android gives a bitmap with the rows that were there.** A cut JPEG gives a bitmap in both.
- State: open; found 2026-12-25, :=GPL-parallel::P8=:. gtk's loader refuses it (tried), libpng's simplified API on headless too (read).
- Where: `gfx_image_decode` in `dine-atl/src/backends/gfx/gsk/bitmap.c` and `record/bitmap.c`.

### ATL-435

**gtk: an MP4 with raw PCM over http can't seek**, even when the server announces ranges: GStreamer's `qtdemux` can't in push mode.
- State: open; found 2026-12-25, :=GPL-parallel::P8=:.
- Where: `dine-atl/src/backends/media/desktop-linux/player.c`.

### ATL-436

**gtk: a `startService` over D-Bus that names a service class the app doesn't have ends the app.** `ATLLoadedApp.startOrBind` doesn't
look in the manifest, and the exception comes in its posted message, where nobody catches it. On Android `startService` answers null.
Seen by hand.
- State: open; found 2026-12-25, :=GPL-parallel::P8=:.
- Where: `dine-atl/src/api-impl/android/atl/ATLLoadedApp.java` (`startOrBind`).

### ATL-437

**gtk: a text taller than its lines starts at the top**, so list rows of 48 dp and Buttons aren't centred
(`gtk_label_set_yalign(0)`). Seen on the test APKs' lists, controls and a Spinner's list.
- State: open; found 2026-12-25, :=GPL-parallel::P8=:.
- Where: `dine-atl/src/backends/ui/gtk/text.c`.

### ATL-440

**View overlays keep their drawables and draw nothing.** `View.getOverlay()` and `ViewGroup.getOverlay()` take drawables and views, which no build
draws. Read from the code.
- State: open; found 2026-12-25, :=GPL-parallel::P8=:.
- Where: `dine-atl/src/api-impl/android/view/ViewOverlay.java`, `ViewGroupOverlay.java`, `View.java`.

### ATL-442

**`Activity.addContentView` on a window with content asks for no insets**, so the added view gets none until they change. AOSP's
`PhoneWindow.addContentView` requests them. Read from the code.
- State: open; found 2026-12-25, :=GPL-parallel::P8=:.
- Where: `dine-atl/src/api-impl/android/app/Activity.java`.

### ATL-443

**`BroadcastReceiver.peekService` answers null for a service that is bound.** Read from the code.
- State: open; found 2026-12-25, :=GPL-parallel::P8=:.
- Fix: `ATLLoadedApp.RunningService` has the binder.
- Where: `dine-atl/src/api-impl/android/content/BroadcastReceiver.java`, `android/atl/ATLLoadedApp.java`.

### ATL-444

**`ActivityThread.currentApplication()` called from an Application's constructor recurses** until the stack ends: `ATLLoadedApp.getApplication()` guards
its attach, not the constructor. Read from the code; it was so before.
- State: open; found 2026-12-25, :=GPL-parallel::P8=:.
- Fix: an accessor for the Application made so far, or null.
- Where: `dine-atl/src/api-impl/android/app/ActivityThread.java`, `android/atl/ATLLoadedApp.java`.

### ATL-446

**gtk: `Gdk-WARNING gdk_frame_timings… GDK_FRAME_PREPARING` once when the keyboard dialog appears.** Seen by hand, not looked into.
- State: open; found 2026-12-25, :=GPL-parallel::P8=:.
- Where: `dine-atl/src/backends/ui/gtk/window.c`.

### ATL-447

**`PendingIntent.send` with a fill-in Intent applies only its action, data, type and extras.** Categories, package, ClipData, flags, identifier
and source bounds are dropped. Read from the code.
- State: open; found 2026-12-25, :=GPL-parallel::P8=:.
- Fix: `Intent.fillIn(intent, 0)`, which `Intent` has since dine-atl cd90e535.
- Where: `dine-atl/src/api-impl/android/app/PendingIntent.java`.

### ATL-449

**`MediaSessionManager.RemoteUserInfo` is missing, so an app with a `MediaBrowserServiceCompat` ends when that service starts.**
NewPipe 0.29.3 dies on it at its main screen and on playing a video: `NoClassDefFoundError:
android.media.session.MediaSessionManager$RemoteUserInfo`, from androidx's `MediaBrowserServiceCompat`. The class is of API 28.
- State: open, seen on gtk 2026-12-25.
- Where: `dine-atl/src/api-impl/android/media/session/MediaSessionManager.java`; `isTrustedForMediaControl` and
  `MediaSession.getCurrentControllerInfo` go with it.

### ATL-450

**NewPipe ends with status 0 and no exception when its link chooser closes on "Show info", "Popup player" or "Background player".**
`RouterActivity` is the only activity then and goes on in a service or in a new activity. Perhaps the app's end on its last
finished activity comes before that start; not checked. Android keeps the process while a service runs or a start is pending.
- State: open, seen on gtk 2026-12-25.
- Repeat: `third_party/apks/org.schabi.newpipe_1017.apk`, a VIEW intent with a youtube.com watch URL for
  `org/schabi/newpipe/RouterActivity`.

### ATL-451

**Fields that Android's package manager fills after parsing stay unset:** `InstrumentationInfo.sourceDir`, `publicSourceDir`,
`dataDir` and `nativeLibraryDir` (the application's), `ApplicationInfo.sharedLibraryFiles`, `secondaryCpuAbi`. `FLAG_PERSISTENT`
isn't cleared for an app that isn't the system's.
Beside them, `Application.getProcessName()` returns the package name also for an `<application android:process>`, where
`ActivityThread.currentProcessName()` returns the declared name. A `:` in that name keeps every provider of the app from being
created at the start (`ContentProvider.createContentProviders`, whose `process == null` test is dead now).
- State: open, read from the code 2026-12-25; no app is known to need one.
- Where: `dine-atl/src/api-impl/android/atl/ATLInstaller.java` `parse`, `ATLRegistry.java`.

### ATL-453

**An app whose sound isn't at 44.1 kHz gets no OpenSL ES player on gtk, and Endless Tunnel dies of it when a game starts.** The SDL
backend has no rate converter, so `CreateAudioPlayer` answers `CONTENT_UNSUPPORTED` (the game plays at 8 kHz; Android converts).
The game logs `DISABLING SOUND!` and crashes in `SfxMan::PlayTone` on the player it didn't get.
- State: open; seen by the user 2026-12-25 (`ndk_sample_endless_tunnel.apk`, SIGSEGV 3 to 4 seconds after Play).
- Workaround, not tried: `SLES_SDL_FREQ=8`.
- Where: `third_party/libopensles-standalone/libopensles/IOutputMixExt.c` (`IOutputMixExt_checkAudioPlayerSourceSink`), `SDL.c`.
- Fix: a converter in the mixer, or SDL's.

### ATL-455

**On WSLg a Spinner's list opens behind the window or at the wrong place, and hardly takes clicks.** WSLg's defect, not ours: a plain GTK 4
program with a `GtkDropDown` does the same (seen by the user 2026-12-25; microsoft/wslg issue 1299). Other desktops (sway) are fine.
- State: open upstream. A new `wl_surface` for each opening was tried on 2026-12-25 and is no cure. What is left on our side is a list drawn
  inside the window, which isn't planned.
- Not bugs, though both looked so by hand in `controls.apk`'s `PickersActivity`: the test switches off "Venus" (no hover, no pick), and the slider
  once it is past 8.

### ATL-456

**The desktop accelerometer may point the wrong way: the backend negates every axis.** Android's still device reads +9.81 on the axis that points
up. The kernel's `Documentation/devicetree/bindings/iio/mount-matrix.txt` describes the same sign for an accelerometer, which would make the
negation wrong; drivers may differ.
- State: open, read from the code 2026-12-25; no device with an IIO accelerometer was tried.
- Where: `dine-atl/src/backends/device/desktop-linux/sensors.c` `tick`; the native test `device-iio` expects the negated values.

### ATL-457

**A font's `leading` is 0 in the gsk and record backends, and Core Text's in coregraphics,** so `TextView.getLineHeight` can differ between
Linux and the phone.
- State: open, read from the code 2026-12-25; the value on the phone isn't checked.
- Where: `gfx_text_font_metrics` in `dine-atl/src/backends/gfx/{gsk,record,coregraphics}/`.

### ATL-458

**Intents over D-Bus ignore `android:exported`:** any program of the user's session starts any activity or service of a running app.
- State: open, seen on gtk 2026-12-25 (an activity with `exported="false"` started). `dine-atl/doc/DBusIntentApi.md` says so.
- Where: `dine-atl/src/main-executable/actions.c`.

### ATL-461

**CoreGraphics: the edge pixels of a bitmap at a fractional position are too thin.** An ALPHA_8 bitmap of 80 pixels drawn at 30.5 covers half of a
pixel at each end. Offscreen both ends get a quarter (`CanvasTest#testDrawBitmapBetweenPixels`); in a view one end gets half and the other nothing. `draw_op` clips to the
target and then draws the image, and both have an edge of their own.
- State: open, measured on the phone 2026-12-25 with a paint that has `FILTER_BITMAP_FLAG`. Hardly visible. The order was the same before
  dine-atl ba614ecd. An ARGB_8888 bitmap does the same. Not checked: what Android gives.
- Where: `dine-atl/src/backends/gfx/coregraphics/draw.c` `draw_op`, `OP_BITMAP`.

### ATL-462

**iOS: UIKit's own controls follow the phone's dark mode, not the app's theme,** so on a dark phone a light app gets a nearly white
`ProgressBar` spinner on white. Alerts already follow the theme (`panel.m`).
- State: open, seen on the phone 2026-12-25 (:=GPL-parallel::P11=:'s probe app). The gtk twin is :=bug-tracker::ATL-214=:, done, where the user chose
  "system look, matching system theme variant for app's palette (dark or light)", with the iPhone's look unchanged.
- Fix: `overrideUserInterfaceStyle` of the app's content view by `struct ui_frame`'s `text`, as gtk's `display_follow_text` does.
- Where: `dine-atl/src/backends/ui/uikit/`.

### ATL-463

**glTron ends on gtk with `IllegalArgumentException: params: remaining() < needed`** from `GLImpl.glLightfv(int, int, FloatBuffer)`, called
by `GLTronGame.RenderGame` (`GLTronGame.java:527`) in its first frame.
- State: open, seen 2026-12-25 in every run but one, whose run ended on the row's marker, `- onResume - yay!`, before the exception was
  logged. The expectation still names an older cause (`getInternalFormat`). Not checked: how large the app's buffer is and whether Android refuses it too.
- Where: `dine-atl/src/api-impl-jni/gl_data.c` `gl_check_buffer`; `tests/android-compat/apps/` (a later marker, the expectation's reason).

### ATL-464

**Four calls in an activity's life are missing.** AOSP has each of them.
- Window focus reaches the activity only: `Activity.atlWindowFocusChanged` calls `onWindowFocusChanged`, but
  nothing calls `View.dispatchWindowFocusChanged` on the window's views or
  `ViewTreeObserver.dispatchOnWindowFocusChange`. A view's `onWindowFocusChanged` and an
  `OnWindowFocusChangeListener` hear nothing, and an attached view's `hasWindowFocus` stays true.
- `Activity.onAttachedToWindow` and `onDetachedFromWindow` are never called. In AOSP the decor view passes
  them on; here only `Dialog` calls its own.
- An activity's end doesn't tell its `Window`. AOSP calls `Window.destroy`, after which the decor view no
  longer calls the window's callback; our `Window` has no such state.
- A destroyed activity can get a result: `ContextImpl.atlStartActivity` posts `RESULT_CANCELED` for a link, a
  file or a share opened with `startActivityForResult` and doesn't ask `isDestroyed`, as `ATLShell` and
  `ATLInstallerUi` do.
- State: open, read from the code 2026-12-25 (:=GPL-parallel::P12=:); told by the authors of lanes L9 and L12.
- Where: `dine-atl/src/api-impl/android/app/Activity.java`, `ContextImpl.java`, `android/view/Window.java`,
  `View.java`, `src/shared/activity.c`.

### ATL-465

**A `Picture` that recorded an immutable bitmap throws at its replay when the app has recycled the bitmap.**
The recording keeps the app's own `Bitmap`, and `Canvas.throwIfCannotDraw` refuses it (`Canvas: trying to use
a recycled bitmap`). In AOSP a recycle drops only the bitmap's own reference to its pixels, so the picture
still draws. A mutable bitmap is copied and isn't affected.
- State: open, read from the code 2026-12-25 (:=GPL-parallel::P12=:); told by the author of lane L6.
- Fix: a second `Bitmap` over the same pixels with a reference of its own.
- Where: `dine-atl/src/api-impl/android/graphics/Picture.java` (`Recorder.drawBitmap`), `Bitmap.java`.

### ATL-466

**gtk: DatePicker, Spinner and SeekBar leave out parts of their API.**
- `DatePicker.setMinDate` and `setMaxDate` move a date outside the new range and don't report it. AOSP's
  calendar picker calls `onDateChanged`.
- An app's `OnTouchListener` isn't called on a view whose widget takes its own presses: Spinner, SeekBar,
  DatePicker, TimePicker, EditText and WebView. GTK alone handles such a gesture (`input_take_native`).
- `Spinner` keeps `dropDownWidth` and the two drop-down offsets for their getters only, and ignores the dialog
  mode.
- State: open, read from the code 2026-12-25 (:=GPL-parallel::P12=:), not run; told by the author of lane L8.
- Where: `dine-atl/src/api-impl/android/widget/DatePicker.java`, `Spinner.java`, `src/backends/ui/gtk/input.c`
  (`first_down`).

### ATL-467

**gtk: `WebView` leaves out two callbacks of its client** (with `ATL_UGLY_ENABLE_WEBVIEW` set).
- A script that navigates the page without a user's action doesn't ask `shouldOverrideUrlLoading`. WebKit
  doesn't tell that navigation from a frame's first load, so `asks_app` asks about neither.
  State: open, read from the code 2026-12-25 (:=GPL-parallel::P12=:).
- `loadUrl` and `stopLoading` in one turn of the main loop give neither `onPageStarted` nor `onPageFinished`,
  because WebKit reports nothing.
  State: open, told by the author of lane L9, not run again; what Android does then is unchecked.
- Where: `dine-atl/src/api-impl-jni/widgets/android_webkit_WebView.c` (`asks_app`, `on_load_changed`).

### ATL-468

**gtk: the wheel scrolls a native scroll node under a modal dialog.** `on_pointer_event` holds back presses only,
and the dialog's dim lets events through (`gtk_widget_set_can_target`).
- State: open, read from the code 2026-12-25 (:=GPL-parallel::P12=:); told by the author of lane L9.
- Where: `dine-atl/src/backends/ui/gtk/input.c`, `window.c`.

### ATL-469

**gtk: an app's own pbuffer may crash Mesa's software driver when its context was made without a config**
(`EGL_NO_CONFIG_KHR`), at the first flush. An app's window did: it was a pbuffer then, and on Wayland it is a
window surface now. On X11 it still is a pbuffer.
- State: unchecked for an app's own pbuffer and for X11; the author of lane L1 saw the crash with a window
  (`sample_unity_app.apk`, 2026-12-25) and inferred the rest. Real GPU drivers weren't tried.
- Where: `dine-atl/src/libandroid/egl.c` (`create_offscreen`, `bionic_eglCreatePbufferSurface`).

### ATL-475

**gtk: a wheel event has the position of the last pointer motion over its view,** so it is stale when the view moved
under a still pointer. `gdk_surface_get_device_position`, the call for the real one, crashed in the scroll handler.
- State: open; the author of lane L9 saw the crash (SIGSEGV, 2026-12-25), its cause not found (:=GPL-parallel::P12=:).
- Where: `dine-atl/src/api-impl-jni/views/android_view_View.c` (`on_scroll`).

### ATL-476

**An app's keyboard that ATL shows on the desktop: `InputConnection.setSelection` right after an Enter key moves the
cursor one place wrong.** The text it counts in lacks the new line, which GTK reports with its next commit only.
- State: open, told by the author of lane L2, not run again. Found 2026-12-25 (:=GPL-parallel::P12=:).
- Where: `dine-atl/src/api-impl/android/inputmethodservice/DesktopInputConnection.java`.

### ATL-477

**gtk: the desktop's media controls show no title for an app that sets only its metadata.** `MediaSession.setMetadata`
does nothing, so MPRIS gets `mpris:trackid` alone. An app that also sets a queue has its title shown, from the active
queue item.
- State: open, seen in a run 2026-12-25 (:=GPL-parallel::P12=:): `setMetadata`, `setPlaybackState` and a MediaStyle
  notification, then `Metadata` of `org.mpris.MediaPlayer2.Player` read over D-Bus.
- Fix: title, artist, album, art and length of the metadata to the native beside the state's.
- Where: `dine-atl/src/api-impl/android/media/session/MediaSession.java`,
  `src/api-impl-jni/media/android_media_session_MediaSession.c`.

### ATL-478

**all: `Resources.getValue` never fills `TypedValue.changingConfigurations`.** It keeps the constructor's -1, and
`ResourcesImpl` hands it on to drawables and complex colors, so their `getChangingConfigurations` answers with every bit.
- State: open, seen 2026-12-25 in an app-code run (`getValue` of an `mcc`-qualified string).
- Fix: the native writes the value's configuration bits, and `getResourceValue` converts them with
  `ActivityInfo.activityInfoConfigNativeToJava`, as AOSP's does; `TypedArray` does this already.
- The same lookup lacks `density`: :=bug-tracker::ATL-24=:.
- Where: `dine-atl/src/api-impl/android/content/res/AssetManager.java` `getResourceValue` and its native.

### ATL-480

**all: `ApplicationErrorReport.CrashInfo(Throwable)` never returns for an exception whose causes go in a circle.** It follows
`getCause` until null, and an app's own exceptions can point at each other.
- State: open, read in the code 2026-12-26 (:=MA3::T10=:), not run. Nothing in ATL makes a `CrashInfo` from a `Throwable`; an app can.
- Fix: end the walk at a cause already seen, or after a fixed number.
- Where: `dine-atl/src/api-impl/android/app/ApplicationErrorReport.java`.

### ATL-481

**Natives that only ui=gtk builds have no guards for a stopping thread.** `android_os_MemoryFile.c` reads a descriptor with
`FileDescriptor.getInt$`, which gives 0 there: `native_close` would close descriptor 0, `mmap` and `get_size` would use it, and
`native_open` leaks its descriptor when `setInt$` isn't entered. `gl_open_buffer` in `gl_data.c` returns true with a NULL address.
- State: open, read in the code 2026-12-26 (:=MA3::T11=:); not reached today: gtk has no one-process mode (:=general-todo::ATL-479=:).
- Fix, needed when one of them is built for a host with several apps in one process: the `descriptor` field, and -1 for NULL as
  AOSP's JNIHelp; a check of the address.
- Where: `dine-atl/src/api-impl-jni/android_os_MemoryFile.c`, `gl_data.c` beside it.

### ATL-485

**The context class loader of an app's main thread is the system's.** Android sets the app's. `ServiceLoader.load(X.class)` and
`Thread.getContextClassLoader()` in an app don't find the app's classes, in both process modes. libcore's own lookups (JDBC drivers,
the preferences factory, the log manager) take the app's loader from `CleanupDomain.classLoader` with `-Xone-process`.
- State: open, a present limit (:=MA3::T15=:).
- Owner: none.
- Where: `dine-atl/src/api-impl/android/atl/ATLLoadedApp.java` `classLoader`.

### ATL-487

**An app ends when its last activity finishes.** ATL ends the run then, with its threads and services. On Android the process goes on: a
started service, a thread or a receiver works until the system needs the memory. A player that keeps playing after Back stops here.
- State: open, a present limit.
- Fix: a run without activities goes on, and is a candidate for closing when another app needs the room; one with a started service goes last.
- `activities:goes-on` is an expected failure.
- Owner: :=multi-app::MA8=:.
- Where: `dine-atl/src/shared/activity.c` `end_if_empty`, `ATLLoadedApp.running_services`.

### ATL-488

**The app-ui row `text:main` fails under heavy load: "keyboard: on" comes a second time after Back**, where the row waits for
"text capped". 4 of 18 runs before :=MA3::T9=: and 3 of 18 after it, with a load average near 80; alone it passes.
- State: open; nobody has looked whether ATL shows the keyboard twice or the row's step comes too early.
- Repro: `tools/dine test app-ui -f text:main`, several at once beside a full suite.

### ATL-489

**The native test `media-desktop-player` fails at times under load** ("the place while it seeks"): `seeks()` starts the player, seeks to
200 and expects the position 200 at once. By reading: when the seek ends before the look, the player plays on and the place has moved.
- State: open; 2 of 7 runs beside a build, 2026-12-27.
- Where: `dine-atl/tests/media/desktop_player_test.c`; `tools/dine test native --gtk -f media-desktop-player`.

### ATL-490

**The manifest's `usesCleartextTraffic` and `networkSecurityConfig` have no effect.** There is no `android.security.NetworkSecurityPolicy`:
every app may use cleartext and trusts what the system trusts.
- State: open (:=MA3::T16=:, 2026-12-27).
- Fix: libcore's `NetworkSecurityPolicy` is per app since :=MA3::T16=:, so ATL only has to set it.

### ATL-491

**Another app that reads a clip gets no extras of its Intent when one of them can't be read there**: a binder, a file, or a class the
reader lacks. Android 10 also reads all extras at once, but tells the app: the first read of any throws `BadParcelableException`
(`BaseBundle.initializeFromParcelLocked`, 299). From 13 on only the read of that extra fails. `exits:clip-extras`, an expected failure, takes either.
- An app's `Parcelable` whose `writeToParcel` throws gives the clip no Intent for other apps, and one whose `CREATOR` throws gives the
  reader null (`ATLClipboard.parcelled` and `intent` catch every `RuntimeException`); on Android the first exception goes to the caller of
  `setPrimaryClip`, the second to the code that reads the extra.
- State: open, a present limit, in the one-process mode (:=MA3::T12=:, 2026-12-27).
- Owner: none.
- Where: `dine-atl/src/api-impl/android/os/Bundle.java`, `android/atl/ATLClipboard.java`.

### ATL-492

**Two failures of ART end the process without a report file (D02):** a JNI call on a thread that isn't attached (CheckJNI only) and a
thread that would keep a JNI monitor for good, both on a thread of no app. The process ends right after ART's failure hook, before the
thread "atl-ends" has written the report; the text is on stderr only.
- State: open, by reading (:=MA3::T12=:, 2026-12-27).
- Fix: `Runtime::Abort` calls ART's "abort" option on the failing thread in an ordinary context; it can write what `recorded` in
  `app_end.c` still holds, with a timed lock on `queue_lock`.
- Owner: :=multi-app::B1=:.
- Where: `dine-atl/src/shared/app_end.c`.

### ATL-494

**Another thread's line can be glued to a line of a stack trace on stderr.** `printStackTrace` on `System.err` writes a line and its
newline apart, so a failed start (`start_failed`'s `ExceptionDescribe`) and an app's own `printStackTrace` can give
`\tat a.b(C.java:1)atl: app 5 ended: ...`. `AppEnd.print` writes its text at once and isn't affected.
- State: open. Seen by hand with eight starts of a broken APK at once on headless-one, 3 to 5 of 9 end lines per run (:=MA3::T13=:,
  2026-12-27). A row that reads the end of one app while another's start fails can miss the line.
- Where: `dine-atl/src/shared/startup.c`.

### ATL-495

**An APK's signers don't vouch for its code when it is installed.** By reading (:=MA3::T16=:, 2026-12-27), nothing tried; older than that task.
- `PackageParser` reads the signers from `AndroidManifest.xml` alone unless `ATL_VALIDATE_CERTS` is set. The digests of `classes.dex`
  and of every other file are never compared, so an APK with an app's manifest and signature and other code passes as its update.
- `ATLInstaller.stageDir` parses the base APK alone: nobody looks at the signers of the splits.
- An app that installs through a session can change the file after the check, by a descriptor duplicated before it closed the stream
  or by the file's path (:=general-todo::ATL-32=:).
- Only the v1 scheme is known: nothing in `dine-atl/src` reads the APK Signing Block, so an APK signed with v2 or v3 alone (usual from
  minSdk 24 on; `third_party/apks/AdaptiveIconDemo.apk`) counts as unsigned.
- `installer:forged-*-refused` are expected failures: Android answers `STATUS_FAILURE_INVALID`.
- State: open.
- Owner: :=atl-port::M8a1=:, before APKs from outside can be imported.
- Fix: as Android does, v3, then v2, then v1 with every entry, for every APK of an install; best in C over BoringSSL, where no Java of an
  app reaches in. `notes/apk-check.md` lists what the present Java check touches and how an app could reach it. The check reads a file that
  no descriptor of the app writes to, for one a copy made at the commit. The cost has to be measured: `dine-atl/doc/Envs.md` names the present way as a setting for speed.
- Where: `dine-atl/src/api-impl/android/content/pm/PackageParser.java`, `android/atl/ATLInstaller.java`.

### ATL-496

**An exception in a lifecycle callback is reported without Android's words.** ATL's report and crash window say
"java.lang.IllegalStateException: ..." where Android says "java.lang.RuntimeException: Unable to resume activity {...}:
java.lang.IllegalStateException: ...". The app ends either way. Only the creation of a component has the words (:=MA3::T14=:).
- AOSP wraps an `Exception` of the callbacks below, not `SuperNotCalledException`; an `Error` goes out as it is. `onStart`, `onRestart`,
  `onPostCreate`, `onRestoreInstanceState` and an `onNewIntent` without a resume have no words there either (`handleStartActivity`, `performRestartActivity`, `handleNewIntent`). Texts, read at
  `android-security-10.0.0_r75` in `ActivityThread.java` (C: `ComponentInfo{package/class}`, S: `{package/class}`), each followed by `: ` and the exception:
  - `Activity.onCreate`: "Unable to start activity C" (3269)
  - `onResume`, and `onNewIntent` of an intent that waited for the resume: "Unable to resume activity S" (4204)
  - `onPause`: "Unable to pause activity S" (4502, 4879)
  - `onCreateDescription`: "Unable to save state of activity S" (4586)
  - `onStop`: "Unable to stop activity S" (4622)
  - `onRetainNonConfigurationInstance`: "Unable to retain activity S" (4918)
  - `onDestroy`: "Unable to destroy activity S" (4940)
  - `Application.onCreate`: "Unable to create application <class>" (6464)
  - `Service.onUnbind`: "Unable to unbind to service <service> with <intent>" (4022); `onDestroy`: "Unable to stop service <service>" (4135)
  - a manifest receiver's `onReceive`: "Unable to start receiver C" (3796); a registered one's: "Error receiving broadcast <intent> in <receiver>"
    without the exception's text (`LoadedApk.java` 1561)
  - `ContentProvider.onCreate`: "Unable to get provider <class>" (6987), :=bug-tracker::ATL-498=:
  - `JobServiceEngine`'s `onStartJob` and `onStopJob`: a `RuntimeException` made of the exception alone (`JobServiceEngine.java` 112)
- Expected failures: `crashes:words-create`, `words-resume`, `words-pause`, `words-destroy`, `exits:crash-words-application`. The other rows of
  these callbacks take the text with or without the words.
- Owner: none; proposed: a batch after the test rework.
- Where: `dine-atl/src/api-impl/android/app/Activity.java`, `dine-atl/src/shared/activity.c`, `dine-atl/src/shared/startup.c`,
  `dine-atl/src/api-impl/android/atl/ATLLoadedApp.java` (`unable` makes the words).
- State: open (:=MA3::T14=:, 2026-12-27).

### ATL-497

**Some exceptions end the app where Android gives them to a caller, or the other way round.** Present limits.
- gtk: GTK can call the app back while a Java native runs, and its own frames lie between, so the exception can't go to the Java caller.
  The app ends where Android lets the caller catch: a view's `onMeasure` under `View.measure` of a view that GTK measures
  (`View.native_measure`), a text field's focus and text callbacks under `native_setFocused`, `onScrollChanged` under `scrollTo` with a
  position that GTK corrects (`native_scrollTo`).
- All builds: a `dismiss()` made while the dismissed window itself is laid out or drawn, and every `WindowManager.removeView` (ATL's calls
  `removeViewImmediate`, `WindowManagerImpl.java`). Android posts the removal then (`ViewRootImpl.die`, `MSG_DIE`), so an
  exception from `onWindowVisibilityChanged` leaves the main loop and ends the app; ATL removes the window at once and gives it to the caller. The `removeView` case is older than :=multi-app::MA3=:.
- State: open, by reading the code and `ViewRootImpl.java` at `android-security-10.0.0_r75` (:=MA3::T14=:, 2026-12-27).
- Where: `dine-atl/src/api-impl-jni/views/AndroidLayout.c`, `dine-atl/src/backends/ui/gtk/`, `dine-atl/src/shared/windows.c`.
- Fix: gtk lays out only through Java, and posts what it reports under a native; a removal by `removeView` or during the window's own traversal is posted.

### ATL-498

**A provider whose `onCreate` or constructor fails is logged, and the app starts without it.** Android ends the app: "Unable to get provider
<class>: <exception>" (`ActivityThread.installProvider`). In ATL an app may start only because of this, for example when a provider needs
something ATL lacks; no such app is known: no kept log of an app has the line.
- State: open (:=MA3::T14=:, 2026-12-27; answer 9 keeps it logged). `exits:crash-provider` is an expected failure.
- Owner: none; proposed: with :=bug-tracker::ATL-496=:.
- Where: `dine-atl/src/api-impl/android/atl/ATLProvider.java`.
- Fix: `throw ATLLoadedApp.unable("get provider " + className, e)`, once the apps at hand start with it.

### ATL-499

**A receiver's exception reaches the sender of the broadcast.** `sendBroadcast` calls `onReceive` at once on the sender's thread
(:=bug-tracker::ATL-36=:, :=general-todo::ATL-278=:), so the exception comes out of `sendBroadcast`, where the sender can catch it, and the
receivers after it get nothing. On Android it leaves the main loop and ends the app, and never reaches the sender.
- Same for a manifest receiver whose class can't be made ("Unable to instantiate receiver ...").
- State: open, by reading (:=MA3::T14=:, 2026-12-27).
- Where: `dine-atl/src/api-impl/android/atl/ATLLoadedApp.java` `receiveBroadcast`.
- Fix: comes with :=bug-tracker::ATL-36=:: a broadcast posted to the receiver's thread ends the app as any message does.

### ATL-502

**An app that answers each of several waiting inputs just under the limit is never asked about.** The watch counts from the last answer
(`struct atl_watch.age_ms`), so the count starts anew at each one; Android counts from each input. With taps that take 9 s each the window
never comes.
- State: open, by reading (2026-12-28). Rare: the longest answer seen on the phone is 94 ms, and moves that wait are merged.
- Where: `dine-atl/src/shared/watchdog.c`.
- Fix: keep the time of posting per waiting input and count from the oldest.
- Owner: none.

### ATL-503

**Some statics of shared code can hold an app that has ended.** Each needs an unusual call. Found by reading all 5088 reference statics of the
boot jars; none seen in eleven real apps on the phone.
- libcore: `ZoneRulesProvider.registerProvider` is :=bug-tracker::ART-75=:; handlers and filters of the deprecated `Logger.global`;
  `ClassExt.verifyError` of a shared class whose initializer failed on an app's thread; a ThreadGroup made under the root group; an enum, an
  annotation or generic interfaces of a class whose loader the app made without a parent (`new DexClassLoader(p, o, l, null)`), asked for on a
  native thread attached without a group (`PerApp.get(Class)` finds no run).
- api-impl: commons-logging's `LogSource`; a session callback or an open menu on `createPackageContext("android", 0)`; an app's own object in
  the shared `metaData` Bundle or `ApplicationInfo`; an error kept among the registry's last 20 database operations; setters behind hidden API.
- Data only, without the app's classes: `TypefaceSpan.writeToParcel` with an app's Typeface (a table without a bound), the last four
  `gl*Pointer` buffers.
- State: open, by reading (2026-12-28). The app's classes and what they reach stay in memory until Dine quits; no other app sees them.
- Fix: `PerApp` or `@AppStatic` for each.
- Owner: :=multi-app::MA4=:.

### ATL-504

**gtk under WSLg: the old picture of a moved dialog stays on the screen.** Seen by the user in Gravity Defied's file browser: move the dialog, click
`..`, and the one before stays visible beside the new one. The Linux desktop build only.
- State: open, seen by hand (2026-12), the cause not looked for; it may be WSLg's and not ours.
- Owner: none.

### ATL-505

**`media-speech` fails now and then with "the backend's calls never overlap".** 1 of 60 runs beside another load, 1 of 120 with eight at
a time; the same with the binary from before the change that found it, so it isn't new.
- State: open; the cause is unchecked. Suspected in the test: its fake counts the calls of all apps in one counter, and each app has a worker of
  its own.
- Where: `dine-atl/tests/media/speech_test.c` `enter`, `overlaps`.
- Repro: 8 loops of the built `media_speech_test` side by side.

### ATL-506

**A popup menu shown from another thread than the app's main one can keep a freed handle.** `PopupMenu.show` stores what `nativeShow`
returns, but the main thread can have run `atlMenuResult` (the menu's answer) before that, so `handle` names a menu that is freed: the
app's next `dismiss()` closes it again, and `show()` does nothing.
- State: open, from reading; not reproduced. Android has no such order: its popup's window belongs to the thread that shows it.
- Where: `dine-atl/src/api-impl/android/widget/PopupMenu.java` `show`, `dine-atl/src/shared/android_widget_PopupMenu.c` `answer_posted`.

### ATL-507

**gtk: a visible view at alpha 0 never gets `onDraw`.** Android draws it, only transparent. An app that prepares its state in the first
`onDraw` breaks: Loop Habit Tracker 2.3.2 crashes (A01) in the reminder's time picker as it goes from hours to minutes. The minute views
wait at alpha 0, so their `getReappearAnimator()` returns null (`RadialTextView was not ready for animation.`), and `AnimatorSet.start`
throws the NullPointerException on `setAllowRunningAsynchronously`. `AnimatorSet` itself is right: AOSP's takes a null the same way.
- State: open, reproduced 2026-12-29. gtk only: the records backends' draw pass (`records/ui.c` `draw_tree`) skips by visibility, not by
  alpha, and headless passes the same step; the phone wasn't run.
- Where: `dine-atl/src/backends/ui/gtk/view.c` `ui_view_set_visibility` gives the alpha to `gtk_widget_set_opacity`; GTK 4.24.2's
  `gtk_widget_create_render_node` returns before the snapshot at opacity 0, so `wrapper_widget_snapshot` (`WrapperWidget.c`) and its
  `atlDraw` never run, for the view and all under it.
- Repro: Habits on gtk, a new habit, tap the reminder's `Off`, then pick an hour on the circle or tap the minutes `00`.
- Fix (untried): keep GTK's opacity 0 for INVISIBLE only, and apply a visible view's alpha in the wrapper's own snapshot
  (`gtk_snapshot_push_opacity`). `gtk/dump.c` reads the widget's opacity and has to follow.
- Owner: none.

### ATL-508

**A line that Java prints can be cut by a line of another app or of native code.** All apps in one process share its one output, and nothing
keeps a line whole on the way there: `println` writes the text and the line's end one after the other, and each app has a `System.out` and
`System.err` of its own, so no lock covers two of them. A person who reads the log meets it too: the error text of one app runs into another's
line. On Android each app is a process of its own.
- Seen 2026-12-28 on the phone, once in three runs of `app-ui --ios`: `crashes:twenty` (headless-one) failed on "crash in the
  handlerdrawablefreed: record". The other line there is a test hook's; the fault is in the sharing, not in the test.
- State: open. That two apps cut each other's lines is by reading.
- Where: `dine-art/libcore/ojluni/src/main/java/java/io/PrintStream.java` `write(String)`, `newLine` (each flushes);
  `java/lang/System.java` `newStandardOut`, `newStandardErr`; `native/artbridge/artbridge.cpp` `RedirectOutput`, which has one socket for all.
- Fix: the standard streams of a run hand on whole lines, each in one write.
- Owner: none.

### ATL-509

**An app's native memory can end Dine.** A big allocation in ATL's C counts against Dine's one limit from iOS, so iOS ends Dine and every
app in it. Known way: SQLite. A value or row may have 1,000,000,000 bytes, as on Android, and one far below that is enough together with
what else runs. The app gets no error first.
- Seen on the phone 2026-12-29 (kept: `out/tests/framework/runs/20261229-022520-905144`): `zeroblob(2000000000)`, which Android refuses,
  took Dine to 1.9 GiB. Apple's SQLite allows 2147483645 bytes; `nativeOpen` sets Android's limit since then, so that request is refused.
- State: open. That a value under the limit does the same is by reading; no test asks for one.
- Where: `dine-atl/src/api-impl-jni/database/android_database_SQLiteConnection.c` for the known way.
- Owner: :=multi-app::MA4=: (caps per app).

### ATL-510

**gtk: a SurfaceView's canvas loop can fall to 10 frames a second for the rest of a run.** Seen when an activity ran before it whose
`OnGlobalLayoutListener` asks for another layout in each call: `SurfaceViewTest.testCanvasPacesALoop` then got 10 fps instead of the 25 and
more it asks for.
- State: open, the cause is unknown.
- Repro (2026-12-29): `FramePassesTest.testLayoutsWithoutEndComeAtTheFrameRate` as a test of the `graphics` suite, `tools/dine test app-code
  --gtk -f '^graphics$'`. It is in `graphics/passes` now, which runs on headless and the phone.
- Where: `dine-atl/src/backends/ui/gtk/`, unverified.
- Owner: none; proposed: :=atl-port::M9=:, which has SurfaceView.

### ATL-511

**Records backends: a layout that a child asks for during its parent's layout isn't done in that pass.** AOSP's
`ViewRootImpl.requestLayoutDuringLayout` keeps such requests and `performLayout` measures and lays out once more before the global-layout
listeners and the draw. Here the pass draws the old layout, and a later pass does the request.
- State: open; found 2026-12-29 by `FramePassesTest.testALayoutAskedForInALayoutIsDoneInThePass`, an expected failure on headless and iOS.
- Where: `dine-atl/src/api-impl/android/view/View.java` (`requestLayout`), `src/backends/ui/records/ui.c` (`traverse`, `lay_out`).
- Owner: none; proposed: the step that changes `traverse` next, or a batch of its own after the test rework.

### ATL-512

**A speech listener hears an utterance's progress on the app's main thread.** AOSP's `TextToSpeech` calls the `UtteranceProgressListener`
on the engine's binder thread; only `onInit` comes on the main thread. An app whose main thread waits for `onDone` hangs here.
- State: open; found 2026-12-29 against `android-10.0.0_r41`. `TextToSpeechTest.testProgressComesOffTheMainThread` is an expected failure.
- Where: `dine-atl/src/api-impl/android/speech/tts/TextToSpeech.java` (`hostEvent`), `src/shared/speech_service.c`.
- Fix: a thread for the events, which `shutdown` ends.
- Owner: none; proposed: the next batch that touches `media`.

### ATL-513

**MediaExtractor's answers for two files differ from AOSP's.** Read in `android-10.0.0_r41`, no device asked.
- A QuickTime file without an `ftyp` atom opens; AOSP's `MPEG4Extractor` refuses it. iOS has code of its own for such files.
- A FLAC file's track is `audio/flac`; AOSP's `FLACExtractor` decodes it and lists `audio/raw`. An app that then asks for a decoder of the
  track's type gets one of FLAC here, which works, and of `audio/raw` there (:=general-todo::ATL-385=:).
- State: open; expected failures of `OddFilesTest` on gtk and iOS.
- Where: `dine-atl/src/backends/media/`.
- Owner: none; proposed: with :=general-todo::ATL-385=:.

### ATL-514

**MediaCodec goes on behind a broken packet where AOSP's decoders stop, and leaves out its time.** In `android-10.0.0_r41` the MP3, Opus and
FLAC decoders (`C2Soft*Dec`), and the AAC one for an ADTS header with a wrong length, report an error. The codec then no longer executes: a
callback gets a `CodecException`, and without one every later dequeue throws a plain `IllegalStateException` (`MediaCodec::setState`). For
broken AAC data they give a packet of silence. Here the packet is dropped, and what follows comes earlier. Vendors' decoders may differ; none
was asked.
- State: open; found 2026-12-29; expected failures of `CodecTest` (`testABroken*`, `testAnAdtsHeader*`) and
  `MediaCodecTest#testABrokenPacketReachesTheCallback`.
- Where: `dine-atl/src/backends/media/`.
- Owner: none; proposed: with :=general-todo::ATL-385=:.

### ATL-515

**MediaMetadataRetriever's answers differ from AOSP's for some files.** Read in `android-10.0.0_r41`.
- Length and bit rate: AOSP takes the longest track with its padding, and a single sound track's own bit rate, else the file's size over its
  length. For the tagged MP3 AOSP says 235 ms and 64000 bits a second; gtk says 200 ms, iOS 82347 bits a second. iOS gives AVFoundation's
  estimate for an MP4 file, cut off; for our two files that is the `esds` value, which AOSP reads.
- Year: FLAC and Ogg files with a `DATE` comment and no `YEAR` have a date and no year in AOSP. Here the date is given as the year, and
  `METADATA_KEY_DATE` as null.
- State: open; found 2026-12-29; expected failures of `MetadataTest`.
- Where: `dine-atl/src/backends/media/` (`ios/metadata.m`, `desktop-linux/extractor.c`), `src/slots/media.h` (`struct media_metadata` has no date).
- Owner: none; proposed: with :=general-todo::ATL-385=:.

### ATL-516

**An app goes on after an `IllegalArgumentException` in a view's `onDraw`.** `View.draw` catches it, logs it and goes on with the frame. On
Android nothing on the way out of the main loop catches it (`ViewRootImpl.draw`, `Choreographer` and `Looper` have only `finally`), and the
app ends. The user (2026-12-29): an app that crashes on Android crashes here too. Any other exception already ends the app (`crashes:draw`).
- State: open; `crashes:draw-argument` is an expected failure.
- Fix: the `catch` goes. Try the apps at hand first: it was added for some apps' views, and no note says which.
- Where: `dine-atl/src/api-impl/android/view/View.java` `draw`.
- Owner: :=atl-port::M8a1=: (:=M8a::T22=:).

### ATL-517

**A field's watchers don't hear a composition.** While the keyboard composes (`setComposingText`), only the toolkit's field changes; Java's
`TextWatcher`s and `getText()` get the text at the commit. On Android the composition edits the text itself (`BaseInputConnection.replaceText`,
843), so each step reaches the watchers: a search field that filters as one types stays still here with a Chinese or Japanese keyboard.
- State: open; found 2026-12-29; `text:compose` is an expected failure.
- Where: `dine-atl/src/backends/ui/` (each backend's field), `src/api-impl/android/widget/EditText.java`.
- Owner: none; proposed: with :=bug-tracker::ATL-96=:.

### ATL-518

**`onServiceConnected` runs before `bindService` returns for the Cloud Messaging bridge** (gtk). An app's own service gets it posted. Android
always posts it to the main thread (`LoadedApk.ServiceDispatcher.connected`, 1878), so an app that sets a field from `bindService`'s answer and reads
it in the callback finds it unset here.
- State: open; found 2026-12-29; `sharing:service-connects-later-gtk` is an expected failure.
- Where: `dine-atl/src/api-impl/android/app/ContextImpl.java` `bindService`.
- Owner: none; proposed: with :=general-todo::ATL-281=:.

### ATL-519

**An app's own service with Cloud Messaging's action never starts.** Every service intent with that action goes to the host, one that names the
app's own package too. Android starts the app's service and answers its `ComponentName` (`ActiveServices.startServiceLocked`, 724).
- State: open; found 2026-12-29; `ContextTest#testTheAppsOwnGcmServiceStarts` is an expected failure.
- Where: `dine-atl/src/api-impl/android/app/ContextImpl.java` `startService`, `bindService`.
- Owner: none; proposed: with :=bug-tracker::ATL-210=:.

### ATL-520

**The permission review of an app that targets less than 23 comes after its start, and a denial shows in `checkSelfPermission`.** Android 10
shows the review before any code of the app runs (`ActivityStarter`, 830), one screen with all groups on, and Cancel starts nothing. The
permissions then always read as granted; a denied one only gets an ignored app op, so its calls answer empty (`AppPermissionGroup`, 989).
Here the first activity runs with `PERMISSION_DENIED`, which such an app isn't written for, and is asked group by group after its resume.
- Decided (the user, 2027-01-01): "We just have to accept both ways universally. Doesn't matter when an app asks. [...] No reason to force asking at any point". No question is forced before the start, and a
  denial goes on reading as denied. Today's question after the first resume stays: an app that targets less than 23 can't ask by itself, so without it no such app could ever get a permission.
- State: open as a difference on purpose, no fix planned; found 2026-12-29 (:=M7c=: chose this order); `permissions:legacy-review-first` and `ReviewTest#testADeniedPermissionReadsGranted`
  are expected failures. `permissions:legacy-host-again` and `permissions:end-while-waiting` prepare their case in the app's own `onCreate`, before
  the review.
- Where: `dine-atl/src/api-impl/android/atl/ATLPermissions.java`.
- Owner: none.

### ATL-521

**A query of another app's provider that isn't exported answers as if there were none.** Lookups go to the calling app's own providers alone.
Android throws `SecurityException("Permission Denial: opening provider ...")` (`ActivityManagerService`, 6548).
- State: open; found 2026-12-29; `ProviderCallTest#testAnotherAppsProviderIsNotReachable` is an expected failure where the other app runs.
- Where: `dine-atl/src/api-impl/android/content/ContentResolver.java`.
- Owner: :=multi-app::MA7=:.

### ATL-522

**A manifest receiver hears broadcasts that name no package.** Android skips them for an app that targets 26 or later, in the front too
(`BroadcastQueue`, 1526), but for a list of system broadcasts.
- State: open; found 2026-12-29; `ResolutionTest#testABroadcastWithoutAPackageReachesNoManifestReceiver` is an expected failure.
- Where: `dine-atl/src/api-impl/android/atl/ATLLoadedApp.java` `receiveBroadcast`.
- Owner: none; proposed: with :=bug-tracker::ATL-36=:.

### ATL-523

**An activity that doesn't handle a configuration change stays as it is.** Android starts it again with the new configuration
(`ActivityRecord.shouldRelaunchLocked`, 3373), when it is visible, else once it is. Here a night change reaches the `Application` alone, and
the activity goes on with the old colors.
- State: open; `screen:night-relaunch` is an expected failure.
- Where: `dine-atl/src/api-impl/android/atl/ATLLoadedApp.java`, `src/shared/activity.c`.
- Owner: :=multi-app::MA5=:, which saves and restores the activity's state.

### ATL-524

**`recreate()` inside `onCreate` destroys the activity at once.** Android posts it (`ActivityThread.scheduleRelaunchActivity`, 5202), and the
start is one message: the first instance gets `onStart` and `onResume`, then `onPause`, `onStop` and `onDestroy`. A `finish()` inside that
`onDestroy` doesn't end the relaunch there (`handleRelaunchActivityInner`, 5255): the new instance starts, then finishes. Here none starts.
- State: open; found 2026-12-29; `activities:recreate-in-create` and `activities:finish-at-destroy` are expected failures.
- Where: `dine-atl/src/shared/activity.c`, `src/api-impl/android/app/Activity.java` `recreate`.
- Owner: none; proposed: with :=bug-tracker::ATL-83=:.

### ATL-529

**An activity's views attach before its `onStart`.** Android adds the decor after `onResume` (`ActivityThread.handleResumeActivity`, 4296) and
attaches the views in the first layout pass, so an activity that finishes in `onAttachedToWindow` had its `onStart` and `onResume`.
- State: open; found 2026-12-29; `activities:finish-at-attach` is an expected failure.
- Where: `dine-atl/src/api-impl/android/app/Activity.java`, `src/shared/activity.c`.
- Owner: none; proposed: with :=bug-tracker::ATL-83=:.

### ATL-530

**On iOS one tap in a text field can select the whole word.** On Android a tap puts the cursor under the finger
(`Editor.onTouchUpEvent`), so the next key adds to the word; here it replaces it. `UITextField` made the selection itself: of the taps on
"filled", past its end or at its start, about half gave 0,6, with the field out of focus or in it. Digits get a cursor each time.
- Cause, not confirmed: iOS selects a word that its spelling checker marks, and "filled" is none of the phone's languages.
- State: open; found 2026-12-29; `text:cursor-word-ios` is an expected failure. `text:cursor-ios` types digits and doesn't meet it.
- Where: `dine-atl/src/backends/ui/uikit/view.m` (`ATLEditField`).
- Owner: none; proposed: with :=bug-tracker::ATL-142=:, the other touch that UIKit decides itself.

### ATL-531

**On iOS a plain alert disappears while a dialog with its own view is open over it.** On Android the lower dialog's window stays shown,
dimmed by the upper one (`Dialog` hides nothing, `WindowState.isVisible` follows the activity). UIKit draws a `UIAlertController`
above every view of the app's window, so `dialog.m` takes it down (`covered`) and presents it again after.
- State: open; found 2026-12-29; `dialogs:cover-ios` is an expected failure. Two plain alerts both stay
  shown, as on Android (`dialogs:stacked-ios`).
- Where: `dine-atl/src/backends/ui/uikit/dialog.m`.
- Owner: none; proposed: with :=bug-tracker::ATL-535=:, the same code's other fault.

### ATL-532

**With adjustResize `getRootWindowInsets()` says nothing of the keyboard.** Android keeps the window's frame and cuts its content
(`DisplayPolicy.layoutWindowLw`, 2047), so the root insets have the keyboard at the bottom (`ViewRootImpl.getWindowInsets`, 1868). ATL lays
the window out above the keyboard and clips the insets there, which is unfinished, not intended: an app that moves something by the
inset itself does nothing.
- State: open, read from the code 2026-12-29. `keyboard:resize-insets` is an expected failure; the other rows with a resized window check its size only.
- Where: `dine-atl/src/shared/windows.c` (`windows_area`, `content_frame`).
- Owner: none; proposed: with :=bug-tracker::ATL-165=:, the other fault of the keyboard's insets.

### ATL-533

**Under a dialog the activity's gesture exclusion areas still count.** On Android an open dialog takes every touch of the screen
(`WindowState.getEffectiveTouchableRegion`), and the areas of the windows below it are left out
(`DisplayContent.calculateSystemGestureExclusion`). ATL adds up the areas of all visible windows, so Back from the edge does nothing where
the activity below keeps the edge, and the 200 dp limit counts areas that no longer matter.
- State: open; found 2026-12-29; `screen:edges-under-dialog` is an expected failure.
- Where: `dine-atl/src/shared/windows.c` (`windows_exclusion_rects`).
- Owner: none; proposed: :=atl-port::M8b=:.

### ATL-534

**On iOS Back with a share sheet or a picker up takes the whole app off the screen.** Android's chooser and picker are activities: Back
closes them, the caller gets a canceled result and stays (`ResolverActivity` finishes like any activity). Here Dine's Back goes to the
container under the sheet, which leaves with the sheet.
- State: open; found 2026-12-29; `sharing:sheet-back-ios` and `sharing:picker-back-ios` are expected failures.
- Where: `apps/Dine/Sources/Dine/Navigation.swift` (`perform`), `dine-atl/src/backends/shell/ios/`.
- Owner: none; proposed: :=atl-port::M8b=:.

### ATL-535

**On iOS alerts blink when one opens or changes under another.** UIKit stacks `UIAlertController`s in the order they present, so
`dialog.m` puts an alert under another by taking the upper one down and presenting it again (`uppers_of`, the lift in `present`,
`take_down`). Seen on the phone 2026-11-21 with the dialogs APK's `AlertsActivity`: after "Show second" First flashes over Second for a
moment; "Later" (First rebuilt at 1.5 s and dismissed at 6 s, under Second) blinks Second twice. The order is right each time.
- State: open. Both alerts stay shown, as on Android; hiding the lower one is no fix (:=general-todo::ATL-166=:, discarded).
- Where: `dine-atl/src/backends/ui/uikit/dialog.m`, `view.m` (`records_roots_changed`).
- Owner: none; proposed: with :=bug-tracker::ATL-531=:.

### ATL-536

**A hung app is asked about after 10 s, on Android after 5 s.** `INPUT_LIMIT_MS` is twice Android's because app code is interpreted here,
but the longest answer measured on the phone is 94 ms, so that reason doesn't hold. The user decided on 5 s on 2026-12-29, to be done later.
- State: open. The hang rows and dine-ui set limits of their own (`ATL_WATCH_LIMITS`), so they don't depend on it.
- Where: `dine-atl/src/shared/watchdog.c` (`INPUT_LIMIT_MS`, `look_at_apps`).
- Fix: 5000. The VM counts as stuck once it hasn't answered for half the limit, 2.5 s then: first measure the VM's longest pause on the
  phone, and give that its own limit if it comes near. Then what names 10 s: `notes/multi-app-support/design.md`'s table, texts and tests.
- Owner: none; proposed: :=multi-app::MA4=:.

### ATL-537

**An app's content runs under the navigation bar.** The window's decor never makes room for that bar, so an app without AppCompat, whose own
decor pads, is laid out as Android 15 does it for apps that target 35 (`notes/nav-gestures.md`, "Host to ATL"). An app that targets 29 has its content above the navigation bar on
Android 10 (`DecorView.updateColorViews`, `consumingNavBar`), unless it asks for the space below it. In Dine its lowest button lies under the
home indicator, and it gets an inset that Android had already used up.
- State: open, by reading, 2026-12-29. No row checks it: `screen:immersive-ios` and `screen:edges-ios` pass with either layout.
- Fix: the decor's margins as in `DecorView`, off for the flags that Android names there.
- Owner: none; proposed: :=atl-port::M8b=:.

### ATL-538

**When iOS's media server restarts, a playing `MediaPlayer` ends with the wrong error.** iOS's `audiomxd` died while Dine was away and was
back 3 s later. The AVPlayer behind an m4a failed with -11819 (`AVErrorMediaServicesWereReset`) and the app heard `onError(1, 1)`; Android
tells an app that its media server died with `onError(MEDIA_ERROR_SERVER_DIED = 100)`, after which it makes a new player. The Ogg file, which
our own engine plays, stopped and then played on, after two failed starts of the engine and the session.
- State: open; seen once, 2026-12-29, in a whole `test app-ui --ios`, where it failed `media:away-ios`; that row passed 5 of 5 runs right
  after. Why the daemon died isn't known: the phone's crash reports weren't read.
- Where: `dine-atl/src/backends/media/ios/player.m` (`error_of`, `fail`), `session.m`: nothing listens to
  `AVAudioSessionMediaServicesWereLostNotification` or `AVAudioSessionMediaServicesWereResetNotification`.
- Telling it from a fault of ours: the log has `Received death notification for service: audiomxd` before the row's error.
- Owner: none; proposed: :=atl-port::M8b=:.

## DINE

### DINE-1

**Dialogs and Home race: Dine dismisses the app container before Java hears Home.** An alert shown
in between presents over the launcher until Java's close reaches it, and a tap whose answer
reaches Java after Home is dropped: the alert comes back on front.
- Where: `apps/Dine/Sources/Dine/Navigation.swift` `home()`: `dismissToRoot` starts the
  container's dismissal before `atl_nav_home`. It handles one container; with several apps there is one per task
  (:=multi-app::MA6=:).
- Owner: :=atl-port::M8b=:.

### DINE-2

**A vertical scroll that starts within 20 pt of the left edge can fire Home.** The 96 pt down
commit distance and the app's exclusion rects are the only guards; a tradeoff of the default strip
width.
- Where: `apps/Dine/Sources/Dine/EdgeGesture.swift` (`stripWidth`, `commitDistance`).

### DINE-3

**Unchecked by hand: whether the edge pans win against Android-hosted `UIScrollView`s.**
- Where: `apps/Dine/Sources/Dine/EdgeGestures.swift` (`shouldBeRequiredToFailBy`).
- Fix if they lose: intercept edge touches in `UIWindow.sendEvent` before hit-testing.
- Also in: :=atl-port::M4a=: "Open:".

### DINE-19

**Dine hung once at launch, before its own code ran.** After a `tools/dine ios run`, Dine (pid
27837) waited in dyld and libSystem's init (a libxpc wait) with the home screen showing; `dbg fresh
--attach` relaunched it fine. Nothing calls M7c's `location.m` at launch.
- State: seen once (:=M7c::T7=:), cause unchecked.
- Where: Dine's process start.

### DINE-24

**Dine vanishes without a word when a shared service of the VM is lost.** ART ends the process right after the hook
(`ART_APP_SERVICE_LOST`), so the report is written but no window can show.
- State: open, a present limit (:=MA3::T18=:, 2026-12-28), by reading.
- Fix: at its next start Dine says that it quit because of an error and offers that report.
- Owner: :=atl-port::M8a1=:.

### DINE-25

**An app tapped while the VM is being made, and closed when that never ends, stays in the list as ending until Dine is relaunched.** The watch
for a stuck VM counts only from the VM being up, so nothing says that the VM hangs while it is made: the tapped app gets "isn't responding"
after its start limit, and Close takes only its window away.
- State: open, a present limit (:=MA3::T17=:, :=MA3::T20=:), never seen.
- Owner: :=multi-app::MA4=:.

### DINE-26

**The screen's size and density are those of the moment Dine opened.** They are set once, when the VM is made, for the whole process
(`Display.getSize`, `DisplayMetrics`). On an iPad turned or split afterwards an app reads the old size; on an iPhone Dine is portrait only.
The time zone: :=bug-tracker::ART-50=:. The night mode isn't among them: each app's start applies the current one, to the system's
resources too (`atl_night_apply` in `src/shared/night.c`, called by `startup.c`).
- State: open, a present limit, by reading (:=MA3::T20=:, 2026-12-28); before it they were those of the first app's start.
- Owner: none.

## TOOL

### TOOL-1

**With a warm `symbols.enable-lldb-index-cache`, attach segfaults.** The cache would save ~5 s per
attach (the symbol tables of ~1400 system dylibs), so it stays off.
- State: blocked: the upstream fix is in no Swift release yet.
- Repro: enable the cache and attach twice; the second attach crashes in
  `ConstString(char const*)` ← `Symbol::ResolveReExportedSymbol` ← `AppleObjCTrampolineHandler`
  (3/3 runs, Swift 6.4.1, lldb 21.0.0 swiftlang).
- Cause: lldb stored a re-export symbol's target name as a raw pointer into its own memory, and a
  symtab loaded from the cache carries a pointer from an old session. swiftlang PR #13223
  (`swift/release/6.4.x`) made the ObjC trampoline handler resolve `objc_msgSend` through
  re-exports, which reaches the stale pointer during attach.
- Fix upstream: LLVM `38d1460c57` (#213356: stores the name, bumps the cache format) and
  `8df22c7dc7` (#228266: also saves the target binary). swiftlang cherry-picked both into
  `stable/23.x` (PRs #13944, #14589) and `next`; no 6.4 branch has them. Swift freezes one LLVM
  branch per release line (6.4 is on LLVM 21), so they arrive with the first
  Swift release built on `stable/23.x`, and its matching Xcode (`docs/first-run.md`, Swift and
  Xcode coupling).
- Then: enable the cache in `ios.lldb_memory_cmds()` (`tools/py/dine/ios.py`, path under `out/`),
  attach twice (fill, then use it) and check that the second attach doesn't crash.
- Also in: `notes/dev-reference.md` (the "don't enable" rule).

### TOOL-2

**`tools/dine ios lldb-offline`: lldb's per-module fallback `SwiftASTContext` ignores
`target.sdk-path` and ends in a fatal state.**
- State: open, seen only offline: a core has no reflection metadata, so lldb falls back when it
  sizes a type. On the device `p` and `v` go through reflection.

### TOOL-3

**accord stores an imageset's template intent only on its raster renditions, not on the vector
one.**
- State: open; not rechecked against the current accord.
- Workaround: Dine tints in code, `.renderingMode(.template)` with `.foregroundStyle(...)`
  (`notes/icons.md` Rendering).

### TOOL-10

**`tools/dine test apps` passes an app that hangs or draws nothing after its marker.** A pass is
every marker in the log plus a live pid for 3 s; the common marker is logged at the start of
`Activity.onResume`. Only gd on headless also waits for a frame (`atl frame`), and the gtk build has
no frame hook.
- State: open; found 2026-11-14 (instruments audit).
- Where: `tests/harness/apps.py` `verdict`, `tests/android-compat/apps/apps.toml`.
- Fix: a frame line from both builds after resume, required for every app, and a sign of a running
  main loop during the settle time.

### TOOL-11

**Small open defects of the test harness.**
- State: open; found 2026-11-14 (instruments audit).
- `test apps --by-package`: one failed install ends the run with a traceback and nothing is graded
  (`tests/harness/apps.py` `install`).
- `test package`: a harness error in a scenario or in the JUnit phase ends the run with a
  traceback, while a `cli:` check grades the same error as a failed row; eight assertions
  of the `cli:` checks carry no message, so their failure prints no problem line (`tests/harness/package.py`).
- `test runtime`: a `check` script runs with symlinks into the build dir, and the check of a failed
  build runs inside it (`tests/harness/run.py` `_workdir`, `_build_fail`); the summary and
  `results.json` name neither the `dalvikvm` that ran nor its source revision.

### TOOL-12

**Small open defects of `tools/dine test dine-ui`.**
- `ios launch`, and so `ios run`, takes any attached debug server for the iOS one: a gtk session
  attached to ATL blocks the phone's launch (`tools/py/dine/cli.py` `_launch`; A10-16).
- State: open; found 2026-11-14 (instruments audit).
- An app that died is reported as a log timeout, after the step's whole timeout.
- Waits read the server's one mark, which another client's action moves; a step with no action
  sets a new mark, so the line it waits for can land before it.
- `launcher: Cancel` failed 1 of 3 runs at :=ATL-clean-18-12-26::C1=: (2026-12-19, "'Cancel' is still on screen"), cause
  unknown. Again 2026-12-24 (:=M7e::T1=:); the rerun passed.
- gtk target: `log --text` cuts the first field off ATL's own lines
  (`tools/py/dine/dbg/logstore.py` `bare`).

### TOOL-13

**A request to the UI agent fails now and then with `no usbmux connection to the app within 10s`.** `art: run
hello: FAILED` with it (`dbg smoke art --network`, run alone), and the server showed no process
afterwards.
- State: unchecked; seen in 1 of 5 runs on 2026-11-14, right after a full dine-ui run. The syslog of
  that launch ends with `art probe ... done` and holds no crash, abort or signal line; crash reports
  on the phone were not read. Seen again on 2026-11-25 in a full `dbg smoke`: `atl-installer: atl:
  FAILED` with the same message, on the first request after a relaunch whose own `ls` wait had
  reached the agent; not in the 8 `atl-installer` runs after it. Seen on 2026-11-29 in `tools/dine
  test app-ui --ios` (TS3): `controls:main-ios: uidrive `settle`: no usbmux connection to the
  app within 8s`, and twice more in the 10 min after it (`controls:main-ios`, `dialogs:alerts-ios`);
  none in the about 390 ios rows before. Each time the capture got no syslog line from any process
  for 10-12 s around the failed connect (the debug server's events.jsonl): a device-link stall,
  unconfirmed.
- A request that usbmux didn't deliver, to the UI agent (`IosSession._agent`) or to Dine's control (`iosdrive.send`:
  app-ui, apps, runtime, toolchain), goes out once more and is noted in the row's log; twice undelivered stops the
  run ungraded, but a start launches Dine once more first. A dine-ui scenario's control step repeats it too (seen there on 2026-12-26).
- A request that was sent and got no reply fails the row, a start and a suite's first request too, and leaves every thread's stack
  in `stacks-<pid>` beside the log: another launch would hide a Dine that hangs. So a link stall behind a delivered request fails a row:
  its log ends with `# ... didn't answer` and the capture has no syslog line of any process around it. Rerun the row alone before it
  counts. Only a refused launch, or a link that gives no connection while Dine lives, launches Dine once more: `Dine is launched once
  more: <why>` in the suite's output and `# ...; launched once more` in the row's log.
- dine-ui's UI steps (`tap`, `activate`, `drag`, `back`) don't repeat an undelivered request, so a stall ends the whole dine-ui run: 2026-12-29,
  `crash: Close: FAILED`, `no usbmux connection to the app within 8s`, with no syslog line of any process in those 8.0 s; the rest passed
  when run again. Fix: the debug server's UI commands (`tools/py/dine/dbg/`) send a request once more after `AgentUnreachable`, as
  `IosSession._agent` does; the command as a whole can't be repeated, its touch may have gone out.
- Seen on Dine's control too (2026-12-26, `app-ui --ios`, `keyboard:resize-ios`): `minimize` got no answer in 10 s,
  while Dine's UI thread worked on and never ran the request. The harness then gave an unopened connection and a missing
  reply the same text, so that case isn't proven to be the link; the next one tells them apart by the note or the stacks.
- Where: the saved lines are in `out/handoff/overhaul/a0/phone/art-fail-syslog.txt` (gitignored).

### TOOL-20

**`test dine-ui` fails a step on every reply that starts with the server's stale-code warning.**
`logged` takes a fail pattern as found when the log query's reply doesn't start with `0 matches`;
after an edit under `tools/py/dine` or uidrive's Python files every reply starts with `warning: the
server runs older dbg code`, so the first fail pattern counts as found (`atl-controls: run controls:
FAILED ('atl is still starting': 0 matches)`).
- State: open; found 2026-11-25 (a file rewritten during a dine-ui run); `test dine-ui` refuses a server
  that is stale when it starts, not one that goes stale during the run.
- Where: `tools/py/dine/dineui.py` (`logged`).
- Workaround: `tools/dine dbg stop-server; tools/dine dbg start-server` after such an edit.

### TOOL-21

**`build-ios-deps.sh` configures into an existing build dir without checking its cache.** Its
`cmake_dep` passes the toolchain and source dir to a `out/ios/build/<name>` dir that may hold
another toolchain's or source dir's cache (CMake refuses another source dir there); `ios_cmake`
(`tools/libexec/ios-cmake.sh`) wipes such a dir first.
- State: unchecked: never seen fail; it configures only when the library isn't installed.
- Where: `tools/libexec/build-ios-deps.sh` (`cmake_dep`).
- Fix: configure through `ios_cmake`.

### TOOL-23

**`test dine-ui lldb`'s `back` right after `detach` can leave HelloView on screen.** `lldb: back:
FAILED waiting for 'Add App' on screen` / `timeout after 60s waiting for --ui 'Add App'`: the
`ui back` reply came 0.55-0.65 s after `detach` with `went back (escape handled by
SwiftUI.UIKitNavigationBar)` but still listed HelloView, and the launcher never showed. A `dbg ui
back` afterwards went to the launcher.
- State: open, cause unknown; seen in 2 of 14 runs of the `lldb` scenario with the UI agent
  injected (2026-11-25), both on a fresh server whose first `expression` took 2.66 s and 2.8 s
  (three fresh-server runs that passed: 1.8-1.9 s). A run without the UI agent injected gave the
  same early reply once, and its navigation finished. 2026-11-30 (:=M7a::T6=:): 2 of 4 `test dine-ui` runs,
  `expression` 2.2-2.3 s. 2026-12-08 and 09 (:=M7c::T3=:, :=M7c::T6=:, :=M7c::T10=:): once each in a full `test dine-ui`;
  `test dine-ui lldb` passed on the rerun. 2026-12-13 (:=M7d::T1=:): the same, `expression` 2.9 s.
- Where: `tools/py/dine/dineui.py` (the `lldb` scenario), Dine's navigation after a detach.
- Workaround: rerun.

### TOOL-24

**A relaunch can get a prewarmed Dine process that has no UI agent.** Once, `dbg smoke`'s
relaunch waited 30 s for the agent in vain: the process's environment held `ActivePrewarm=1` and
neither `UIDRIVE_PORT` nor `DYLD_INSERT_LIBRARIES`, `libuidrive.dylib` wasn't loaded, and it ran at
Dine's launcher. The DVT launch seemingly got a process iOS had prewarmed (mechanism unverified).
- State: unchecked; seen once on 2026-11-25, not in the next 6 relaunches.
- Where: `tools/py/dine/cli.py` (the relaunch polls `ui_ls` for 30 s and doesn't relaunch),
  uidrive's `ios.launch`.

### TOOL-26

**`dbg ui tap` and `drag` check points against a screen size read once per server session.**
`IosTarget._screen_size` keeps the largest window's size from its first read, so after a rotation
`_point` would refuse an on-screen element (`'X' has no on-screen frame`) or pass an off-screen
point on to the agent.
- State: unchecked; landscape never ran, and uidrive's touch points in landscape are unmeasured.
- Where: `tools/py/dine/dbg/targets/ios.py` (`_screen_size`, `_point`).
- Fix: read the size for each `_point`, once landscape is measured.

### TOOL-27

**`dbg ui press` sends `key down` and `key up` as two requests, so a stall between them holds the
key.** A usbmux connect that times out (:=bug-tracker::TOOL-13=:), or an lldb stop that makes the server refuse the
`up`, leaves the key down until the next `key up` of that usage.
- State: unchecked, never seen; whether UIKit repeats a synthesized held key is unmeasured.
- Where: `tools/py/dine/dbg/targets/ios.py` (`do_ui_press`), uidrive's `key` verb.
- Fix: one request per press (a `key` line that carries both events, or the agent queues the up).

### TOOL-29

**`tools/dine test <suite> --help` prints tools/dine's own usage, never the suite runner's flags.**
`tools/dine test app-ui -- --help` fails with `unrecognized arguments: -- --help`.
- State: open; found 2026-11-28 (:=new-test-suite::TS1=: review).
- Repro: `tools/dine test package --help`, `tools/dine test app-ui --help`.
- Where: `tools/py/dine/cli.py`: the subparsers' own `-h` answers first, so `_test_harness`'s
  `-h`/`--help` branch is never reached; only `test runtime` is in `PASSTHROUGH`.
- Workaround: `python tests/harness/<runner>.py --help` (after `source env.sh`).

### TOOL-32

**`dbg ui back` with the apps list's sheet up escapes on the screen under it.** The atl screen under
the sheet popped (`went back (escape handled by SwiftUI.UIKitNavigationBar)`), and the list stayed
up (2026-11-29, :=new-test-suite::TS4=:'s probe).
- State: unchecked whether real VoiceOver does the same or only the agent's escape does: the
  agent's walk lists the launcher's elements under the sheet. The list's view has no
  `accessibilityPerformEscape` (`AppsListController`, unlike the container's `EscapeView`); if
  VoiceOver's escape also lands under the sheet, it is a Dine defect and moves to a DINE code.
- Where: `apps/Dine/Sources/Dine/Navigation.swift` (`AppsListController`); uidrive's `back`.

### TOOL-34

**`test_run_row_fails_when_atl_ends_itself` fails under load.** It failed in `tools/dine test
unit` while other suites ran beside it (2026-11-30, :=M7a::T2=:'s baseline): the problem read `ATL exited
before "dump"`, not `ATL ended by itself, exit status 0`. It passed on a rerun alone. Its shell must be gone before
a child answers 0.3 s later; on a busy machine it isn't.
- Again on 2026-12-25 in two clean rooms (:=GPL-parallel::P7=:), once in 3 runs alone.
- State: open; seen again 2026-12-23 (:=M7d::T9=:), beside other suites: once in the whole run and
  in 2 of 5 reruns of the test alone. The whole suite passed on its rerun. Again 2026-12-24
  (:=M7e::T1=:), beside other suites; the rerun passed. The same day
  `test_run_row_fails_on_a_fault_after_the_last_step` failed once beside other suites (:=M7e::T7=:) and
  passed twice alone. That one again 2026-12-26 (:=MA3::T2=:), beside other suites; 8 of 8 passed alone.
- Where: `tests/harness/test_appui.py` (`RunnerTest`): its shell exits at once and its child
  prints the barrier line 0.3 s later. Cause unverified: a timing race in `run_row` is suspected.

### TOOL-35

**The debug server's phone syslog capture can stop silently.** In session
`/tmp/dine-dbg/sessions/20261130-202939` (ios), `syslog.log` stopped at 20:51:57 and at 21:43:33
while Dine kept running and a person went on toggling Wi-Fi and cellular data: the callbacks they
read on screen never reached the log, and nothing said the stream ended. It came back only when a
suite restarted the capture. Both stops came right after the phone's cellular data went off (the
app's `lost 103`; the path losing `pdp_ip0`).
- State: open; seen twice (2026-11-30, :=M7a::T6=:'s by-hand rounds). The cause is unchecked.
- Where: `tools/py/dine/dbg/targets/ios.py` (the syslog stream).

### TOOL-37

**`test dine-ui` can fail at its lldb attach.** `lldb: attach: FAILED server closed the connection
without answering`, after every touch, launcher and gestures step passed; each rerun passed.
- State: unchecked, seen three times: :=M7b::T9=:, while `test runtime` ran on Linux; :=M7c::T4=:, right
  after a `test apps --ios` run, the server logging `attaching to pid 26330` and nothing after;
  :=M7c::T6=:, after dine-ui started a stopped debug server.
- Where: `tools/py/dine/dineui.py` (the `lldb` steps), `tools/dine dbg`.

### TOOL-38

**`tools/dine dbg` traps on iOS 27.2.1**, seen while `out/ios-symbols/` lacked its system symbols
(24B156):
- at the server's `minimal` module load level no `kSec*` or `SecItem*` name resolves, and `dbg
  exec` refuses the main thread ("waits in the kernel (None)"), by an agent's reading because lldb
  doesn't see the `com.apple.main-thread` queue name its check reads
  (`tools/py/dine/dbg/targets/ios.py`). `dbg cmd settings set target.memory-module-load-level
  complete` before attaching made the `SecItem*` calls work (:=M7c::T1=:, :=M7c::T5=:);
- `dbg exec --lang c` with a function cast as an argument fails `IRForTarget: Couldn't rewrite one
  of the arguments` (a load address works); an ObjC expression such as `[CMPedometer
  authorizationStatus]` fails `IRForTarget: Couldn't change a static reference to an Objective-C
  selector`, and Swift can't find `_OBJC_CLASS_$_CMPedometer` (:=M7c::T5=:, :=M7c::T10=:);
- `dbg exec` refuses a thread waiting in the kernel (`mach_msg2_trap`); with `--force` C calls into
  Dine's own code run there (:=M7c::T5=:, :=M7c::T10=:);
- a breakpoint command's (`-C`) output isn't in the dbg log (:=M7c::T5=:).
- State: open; `out/ios-symbols/` holds 24B156's symbols since :=atl-port::M7d=:; whether they fix
  the first two is unchecked.
- Where: `tools/py/dine/dbg/`.

### TOOL-39

**`tools/dine ios run` fails at times at xtool's provisioning:** HTTP 409 `ENTITY_ERROR` "There are no
current IOS devices on this team matching the provided device IDs." (exit 1); the rerun right after
installed.
- State: seen three times (2026-12-07, :=M7c::T1=:; 2026-12-17; 2026-12-24, :=M7e::T1=:), cause
  unchecked; each rerun got past provisioning.
  On 2026-12-23 another failure of `ios run`, `HTTPClientError.deadlineExceeded` from Apple's API;
  its rerun installed too.
- Workaround: rerun once.
- Where: xtool's provisioning, from `tools/py/dine/ios.py` `cmd_install`.

### TOOL-42

**`tools/dine test unit` fails now and then in `test_display.py`.** `assertGone` reads
`/proc/<pid>/stat` after `os.kill(pid, 0)` succeeded; when the process ends in between, the read raises
`FileNotFoundError`.
- State: open; seen once in the clean run (2026-12-22), the rerun passed.
- Where: `tools/py/dine/test_display.py` (`assertGone`).
- Fix: treat the missing file as gone.

### TOOL-43

**`media:speech` can fail while other suites run beside it.** The headless row read `stopped cut
true` where it wants `done cut`: the stop came before the end of the utterance it follows.
- State: open; seen once (2026-12-23, :=M7d::T8=:); alone the row passed 6 of 6. The row is `VoicesTest` of app-code since 2026-12-29. The native test
  `media-speech` failed beside other suites too, once each in :=M7e::T3=:, :=M7e::T10=: and :=M7e::T12=:
  (2026-12-24), and passed alone.
- Where: `dine-atl/tests/native/`, `media-speech`.
- Workaround: run the row alone before calling it a regression.

### TOOL-44

**`tools/dine ios build-atl` and `ios run` don't notice ART libraries older than dine-art's
sources.** On 2026-12-23 the libraries in `out/ios/lib` predated a fix in dine-art, and Dine died at
every app start with no hint of the cause.
- State: open; seen once (:=M7d::T8=:).
- Workaround: run `tools/dine ios build-art` after every dine-art change.
- Where: `tools/py/dine/ios.py`.

### TOOL-45

**The native test `media-service` can fail under load:** `a release returns a blocked writer with its
count`. It failed once on headless while other suites ran beside it (2026-12-24, :=M7e::T1=:'s baseline).
- State: open; it passed on gtk in the same run, on the suite's rerun, in 10 runs alone and in 48 runs at
  once. On gtk its app-end half ("the app's end returns a blocked writer with its count") failed once beside
  other suites (2026-12-24, :=M7e::T2=:) and passed alone. Suspected: the test gives the writer thread 30 ms to fill the track before it releases it, and a
  late writer has written nothing yet.
- Where: `dine-atl/tests/media/service_test.c` (`release_and_end_race_a_writer`).

### TOOL-47

**A phone suite can lose a stretch of the app's log and fail a step on it.** `media:codec-ios` failed on
`flac-file: no "seeks off 0" line` (2026-12-24, :=GPL-parallel::P5=:): three lines in a row were missing, and the ones
before and after equalled a good run's, so the app had not skipped them.
- State: open; once in 4 runs, while the PC was busy with `inventory.py`; 3 reruns passed. Again on 2026-12-25 in
  `media:extractor-interrupted-ios`, while Linux suites ran on the PC (:=GPL-parallel::P7=:). On 2026-12-26 `media:codec-ios`
  failed twice in a row with no suite running on the PC, both times without the same lines (`m4a seeks off` to `mp3-file tracks`), while
  CoreMedia logged hundreds of lines. Suspected: the phone or the stream drops lines under that volume; a slow reader on the PC
  doesn't explain the same place twice. Again that evening in
  `media:extractor-interrupted-ios` (:=MA3::T24=:), no suite running on the PC: six lines at four places; a rerun alone passed.
  On 2026-12-28 the same row (:=MA3::T18=:), the PC idle: once in a whole run and in 2 of 10 runs alone, at other lines each time.
  That evening three rows of one whole run lost one line each (:=MA3::T20=:, other suites on the PC): `media:codec-ios`,
  `media:extractor-interrupted-ios`, `media:player-ios`; alone 9 of 9. The app wrote them: the lines of the same method before and
  after are there, and in the player's case the statement after the line took effect.
- Where: `tools/py/dine` (the ios target's log reader).

### TOOL-51

**`env.sh` doesn't add the Linux prefix's `share` to `XDG_DATA_DIRS`, so bionic_translation never reads its table of library names** and an
app's `libc.so` and `libstdc++.so` are looked up among the host's libraries.
- State: open, seen 2026-12-25 with `LD_DEBUG=files` and an app with native code; the app started both ways.
- Workaround: `XDG_DATA_DIRS="$DINE_LINUX_PREFIX/share:/usr/local/share:/usr/share"` for the run.
- Where: `env.sh`; the reader is `third_party/bionic_translation/linker/dlfcn.c`. With the fix, change "An app's native libraries" in
  `dine-atl/doc/Architecture.md`.

### TOOL-52

**`DrawableStateTest#testSelectorLoadsSelectApart` fails now and then:** once on gtk (lane L6) and once on headless
(lane L9), with the blue that `testSelectorChildrenAreOwn` sets. It passed in the other runs.
- State: open. Suspected, not proven: the two tests share a child's state through the drawable cache until the
  garbage collector drops it. Found 2026-12-25 (:=GPL-parallel::P12=:).
- Where: `dine-atl/tests/app-code/graphics/`.

### TOOL-53

**app-ui `dialogs:choice` fails now and then on gtk.** It failed once each for the authors of the rooms P11 and Z and
passed on the rerun. In room P11 the log had `choice single 2` and no `choice single shown 0`.
- State: open, the cause not looked for. Found 2026-12-25 (:=GPL-parallel::P12=:). Again 2026-12-26 (:=MA3::T3=:), once in the
  whole `--gtk` run, then 6 of 6 runs of `-f '^dialogs:'` passed; that log ends with `no scripted answer for "Pick one"` after
  `choice single 2`. The same in both points on 2026-12-28 (:=MA3::T20=:), then 6 of 6 of the row alone.
- Where: `dine-atl/tests/app-ui/dialogs/dialogs.py`.

### TOOL-54

**gtk's view-tree dump leaves out a panel alert's title, message and buttons.** `ui_window_dump` prints the overlay
children marked `atl-subwindow`, and `window.c` marks the dialog's decor and not the panel.
- State: open, read from the code 2026-12-25 (:=GPL-parallel::P12=:). Other gaps of that dump: :=general-todo::ATL-149=:.
- Where: `dine-atl/src/backends/ui/gtk/dump.c`.

### TOOL-55

**The native test `libandroid-sensor` times out on a busy machine.** Its feeder hands 50,000 events one by one to a reader, and both
threads spin with `sched_yield`; beside 60 busy processes on 16 cores that takes over the 30 s, alone 1 s.
- State: open, reproduced 2026-12-25 (:=GPL-parallel::P12=:).
- Fix: fewer events, or a time limit in place of the count.
- Where: `dine-atl/tests/libandroid/sensor_test.c` `feed`, `test_feeder`.

### TOOL-56

**`tools/dine ios build-art` installs the boot jars of the last Linux build of dine-art and doesn't notice when a Java source is newer.**
The phone then gets a new libart with old jars.
- State: open, happened 2026-12-26 (:=MA3::T5=:).
- Workaround: build dine-art for Linux after a Java change, then `tools/dine ios build-art`.
- Fix: build the jars, or stop with a message, as `ios run` does for dine-atl (`tools/py/dine/linux.py`).
- Where: `tools/libexec/build-ios-art.sh`.

### TOOL-58

**The app-code test `ProcessTest#testANewThreadsPriority` fails when the suite runs under `nice`.** It expects priority 0 of a new thread, which
takes over the process's nice value.
- State: open, reproduced 2026-12-29: 35 of 36 of `-f threads` under `nice -n 10`, 36 of 36 without.
- Workaround: run `test app-code` without `nice`, and in zsh not as a background job: `&` gives those nice 5.
- Where: `dine-atl/tests/app-code/threads/src/dev/dine/appcode/threads/ProcessTest.java`.
