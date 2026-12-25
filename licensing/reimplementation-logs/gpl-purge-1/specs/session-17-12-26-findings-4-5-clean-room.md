<!-- SPDX-License-Identifier: MIT -->
# Clean-room targets 4 and 5: small natives and NDK stubs

Findings of 2026-12-17 for two groups of upstream ATL (GPL-3.0) files small enough to rewrite
file by file: item 4, the natives every build compiles (262 lines not found in AOSP), and item 5,
the NDK stubs of the desktop build (180 lines). Together 442 lines, 1.9% of the 23,537 upstream
lines not found in AOSP that remain in dine-atl's code and build files (`dine-atl-files.tsv` minus
the files swapped in `e0cad0ab`; docs, tests and resources left out). The clean-room rules are in
`README.md`, "Clean room".

Read at: dine `515014d`, dine-atl `49d7f741`, AOSP `android-security-10.0.0_r75` unless another
tag is named. No code was written and no test was run for this file.

## Result

All nine files are replaced (2026-12-17, dine-atl c0805798): the authors' specs are `natives-spec.md` and
`ndk-stubs-spec.md`, the record is in `README.md`, "Clean room". The "Today" parts below describe the old
files. Choices the findings left open: `XmlBlock` took option 2, with AOSP's `StringBlock`; SQLite's
message is read as UTF-8; SQLite gets no process-wide settings; `setCurrentTimeMillis` always answers
false; `getThreadPriority` answers 0 on iOS and the priority setters stay empty
(:=bug-tracker::ATL-272=:); CPU time stays the process's.

## Who may use this file

- The session that wrote it has read ATL's C: `XmlBlock.c`, `SystemClock.c`, `Process.c`, `Log.c`
  and `trace.c` whole, `configuration.c` in part, and it ran a comparison over the two SQLite files.
  It counts as having read all nine files: it can write specs and writes none of the replacements.
- This file is for whoever writes the specs and hands them out. It names ATL files, their sizes
  and what their binaries export or call. It doesn't describe how ATL's code does its work.
- An implementer gets a brief cut from one target's "Interface", "Spec source", "What Dine needs"
  and "Tests" parts, AOSP's files, and a tree without `dine-atl/src/api-impl-jni`,
  `dine-atl/src/libandroid` and git history. They don't get the "Today" parts.
- Facts below that come from ATL's side are interfaces: Java `native` declarations, exported
  symbol names (`nm`) and the external functions an object file calls.

## Order

| Target | Lines | Can start | Waits for |
|---|---|---|---|
| `android_util_Log.c` | 37 | now | |
| `android_os_SystemClock.c` | 17 | now | |
| `os/android_os_Process.c` | 16 | now | |
| `database/android_database_SQLiteGlobal.c` | 6 | now | |
| `content/android_content_res_XmlBlock.c` | 99 | now | choice between two interfaces, below |
| `database/android_database_SQLiteCommon.c` | 87 | now | |
| `libandroid/trace.c` | 3 | now (the gtk build stays) | |
| `libandroid/configuration.c` | 107 | now (the gtk build stays) | a getter in dine-art's libandroidfw |
| `libandroid/sensor.c` | 70 | now (the gtk build stays) | the `ALooper` functions it needs stay as they are |

"Lines" is the inventory's count of upstream code lines not found in AOSP. Paths of item 4 are
under `dine-atl/src/api-impl-jni/`, of item 5 under `dine-atl/src/`.

Every file of item 4 is in `atl_shared` (`dine-atl/meson.build`), so it compiles for gtk, headless
and iOS and may use JNI, ART/libcore headers, libandroidfw's C API, sqlite, graphene and libc, and
no glib. Natives are found by their exported `Java_...` names; AOSP's `register_*` functions and
`JNINativeMethod` tables have no place here.

## A route that needs no clean room

Each target of item 4 has an Apache-licensed AOSP counterpart in C++. An implementer who ports that
file line by line to C under AOSP's header and lists it in `dine-atl/doc/AOSP.md` writes a port of
AOSP, the way `SQLiteConnection.c`'s header describes itself. The separation of roles still holds:
the porter must not have read ATL's version. Where the Java side differs from AOSP's, the brief
says so.

Compiling AOSP's `.cpp` files unchanged was not tried. dine-atl's meson project is C only, and the
files need `core_jni_helpers.h`, JNIHelp and libandroidfw's C++ headers.

# Item 4: natives of every build

## XmlBlock

Compiled XML (layouts, menus, the manifest) read for `android.content.res.XmlBlock`.

### Interface

`src/api-impl/android/content/res/XmlBlock.java` declares 22 static natives, 17 of them defined:
`nativeGetText`, `nativeGetNamespace`, `nativeGetAttributeNamespace`, `nativeGetIdAttribute` and
`nativeGetStringBlock` throw `UnsatisfiedLinkError`. 16 match AOSP's signature; the rest differ because ATL's Java has no `StringBlock`:

| Native | Declared here | AOSP 10 |
|---|---|---|
| `nativeGetName(long)` | `String` | `int`, a string pool index |
| `nativeGetAttributeStringValue(long, int)` | `String` | `int`, a string pool index |
| `nativeGetClassAttribute(long)` | `String` | `int`, a string pool index |
| `nativeGetPooledString(long, int)` | `String` | absent; AOSP reads the index through `StringBlock` |
| `nativeGetStringBlock(long)` | `int` | `long`, the tree's `ResStringPool*` |
| `nativeCreateParseState` | `(long)` | `(long, int resId)`, the resource the XML came from |
| `nativeGetSourceResId(long)` | absent | `int` |

Same in both: `nativeCreate(byte[], int, int)`, `nativeNext`, `nativeGetNamespace`,
`nativeGetText`, `nativeGetLineNumber`, `nativeGetAttributeCount`, `nativeGetAttributeNamespace`,
`nativeGetAttributeName`, `nativeGetAttributeResource`, `nativeGetAttributeDataType`,
`nativeGetAttributeData`, `nativeGetIdAttribute`, `nativeGetStyleAttribute`,
`nativeGetAttributeIndex(long, String, String)`, `nativeDestroyParseState`, `nativeDestroy`.

**Choice for the spec writer:**
1. Keep the Java and write its 22 natives. Only the C changes.
2. Take AOSP's `XmlBlock.java` (ours holds 60 upstream lines not in AOSP) with AOSP's 22 natives, which
   also needs AOSP's `StringBlock.java` and its natives (`core/jni/android_util_StringBlock.cpp`).
   It removes the Java file's upstream lines too. Unchecked: what else in `AssetManager.java` and `Resources.java` would have to
   change.

### Fixed by other code

- The parse state (`XmlBlock.Parser.mParseState`) must be the `struct ResXMLParser *` of
  libandroidfw's C API: `Resources.java` hands it to `AssetManager.applyStyle` (line 1387) and
  `AssetManager.retrieveAttributes` (line 1638), whose natives pass it to `ApplyStyle` and
  `RetrieveAttributes`.
- A null set reaches `applyStyle` as 0; that is `AssetManager`'s case, not this file's.

### Spec source

- `core/jni/android_util_XmlBlock.cpp` (436 lines).
- `dine-art/libandroidfw/include/androidfw/androidfw_c_api.h`: `ResXMLTree_*`, `ResXMLParser_*`,
  `ResStringPool_*`, `enum event_code_t`, `struct Res_value`. It had no getter for a tree's
  error, the IDs of the text and the two namespaces or a pool string's styles, and no
  `setSourceResourceId`; dine-art's C API has them since 2026-12-17.

Behaviour AOSP's file fixes, which a port must keep:
- `nativeCreate`: null array throws `NullPointerException`; `off < 0`, `off >= length`, `len < 0`
  or `off + len > length` throws `IndexOutOfBoundsException`; the bytes are copied, so the array
  can go; a tree with an error throws `IllegalArgumentException`.
- `nativeCreateParseState` restarts the new parser before returning it.
- `nativeNext` maps START_DOCUMENT 0, END_DOCUMENT 1, START_TAG 2, END_TAG 3, TEXT 4 (the
  `XmlPullParser` constants), skips every other event, answers END_DOCUMENT for a null state, and
  throws `XmlPullParserException("Corrupt XML binary file")` on BAD_DOCUMENT.
- For a null state `nativeGetNamespace`, `nativeGetName` and `nativeGetText` answer -1 and
  `nativeGetSourceResId` 0; every other native throws `NullPointerException`.
- `nativeGetAttributeIndex`: a null name throws, a null namespace matches as no namespace; both
  strings are compared as UTF-16.
- `nativeGetStyleAttribute` answers the value of `style` only when its type is a reference or an
  attribute, else 0.
- `nativeGetIdAttribute` and `nativeGetClassAttribute` answer "none" when the attribute is absent:
  -1 in AOSP, `null` for the one declared `String` here.

### What Dine needs

- Strings: the pool may be UTF-8 or UTF-16; `ResStringPool_stringAt` answers UTF-16 with a length
  either way. A `jstring` built from it must use that length (`NewString`), since pool strings can
  hold NUL or unpaired surrogates.
- An index of -1 answers `null` (in Java); an unknown one throws `IndexOutOfBoundsException`, as
  AOSP's `StringBlock.nativeGetString` does.
- Parsers outlive their `XmlBlock`'s Java reference: the tree is freed when the last parser closes
  (`XmlBlock.java`'s open count). The natives need no count of their own.
- Any thread; a parser is used by one thread at a time.

### Today

159 lines, 2 of them ours. The generator session (:=general-todo::ATL-268=:) changes one line of
it, so check the file's state first.

### Tests

- Layout inflation runs it in every graded suite that shows a layout: the framework suite
  (`graphics/NinePatchTest`, `graphics/BackgroundPaddingTest`, `text/TextViewTest` call the
  inflater directly) and the interpreter suite's apps.
- Not covered, to write first: the exceptions of `nativeCreate` and `nativeNext`, a truncated XML,
  `getAttributeValue(namespace, name)` with a null namespace, `getIdAttribute`,
  `getClassAttribute`, `getStyleAttribute` with a literal value, line numbers, a UTF-16 pool.
- CTS of AOSP 10 has `android.util.cts.XmlTest`; its `android.content.res.cts` folder has no
  XmlBlock test (file names searched).

## SQLiteCommon

Turns an SQLite error into the Java exception Android apps catch.

### Interface

Five functions called from `SQLiteConnection.c` (that file stays until its own replacement):

```c
void throw_sqlite3_exception_handle(JNIEnv *env, sqlite3 *handle);
void throw_sqlite3_exception_message(JNIEnv *env, const char *message);
void throw_sqlite3_exception_handle_message(JNIEnv *env, sqlite3 *handle, const char *message);
void throw_sqlite3_exception_errcode(JNIEnv *env, int errcode, const char *message);
void throw_sqlite3_exception_errcode_message(JNIEnv *env, int errcode,
                                             const char *sqlite3_message, const char *message);
```

They are AOSP's overloads of `throw_sqlite3_exception` under names C can have. The header that
declares them (`android_database_SQLiteCommon.h`, 15 upstream lines not in AOSP, not in the 262)
is replaced together with the file. A rewrite of `SQLiteConnection.c` later can pick other names.

### Spec source

`core/jni/android_database_SQLiteCommon.cpp` (239 lines) and `.h`.

- Exception class by `errcode & 0xff`:

| SQLite code | Class in `android.database.sqlite` |
|---|---|
| IOERR | `SQLiteDiskIOException` |
| CORRUPT, NOTADB | `SQLiteDatabaseCorruptException` |
| CONSTRAINT | `SQLiteConstraintException` |
| ABORT | `SQLiteAbortException` |
| DONE | `SQLiteDoneException`, without SQLite's message |
| FULL | `SQLiteFullException` |
| MISUSE | `SQLiteMisuseException` |
| PERM | `SQLiteAccessPermException` |
| BUSY | `SQLiteDatabaseLockedException` |
| LOCKED | `SQLiteTableLockedException` |
| READONLY | `SQLiteReadOnlyDatabaseException` |
| CANTOPEN | `SQLiteCantOpenDatabaseException` |
| TOOBIG | `SQLiteBlobTooBigException` |
| RANGE | `SQLiteBindOrColumnIndexOutOfRangeException` |
| NOMEM | `SQLiteOutOfMemoryException` |
| MISMATCH | `SQLiteDatatypeMismatchException` |
| INTERRUPT | `android.os.OperationCanceledException` |
| any other | `SQLiteException` |

- The handle forms use `sqlite3_extended_errcode` and `sqlite3_errmsg`. A null handle is
  `SQLITE_OK` with "unknown error", which gives a plain `SQLiteException`.
- Message: `<sqlite message> (code <number> <NAME>): <message>`, the last part only with a
  message. AOSP 10 prints the code's name from a table of 31 primary and 53 extended codes, and
  the number alone for a code outside it. With no SQLite message the text is the message alone.
  `android-9.0.0_r46` prints the same form; older releases were not checked.

### What Dine needs

- The 18 exception classes above are all in `src/api-impl`.
- The message may hold bytes that aren't modified UTF-8 (a table name an app chose). `ThrowNew`
  takes modified UTF-8; AOSP passes the bytes through. Building a `jstring` from UTF-8 is safer;
  decide in the spec.
- No pending exception may be replaced: callers check before calling.
- The iOS build uses the SDK's `sqlite3.h` and system library, Linux the distribution's. Names of
  newer codes may be missing from an older header: the table uses numbers.

### Today

145 lines, none ours. Its header already carries AOSP's notice. The generator session replaces the
class lookups (its working copy changes 23 lines), so a rewrite before that lands collides with
it; afterwards the classes come from `jc_class(env, JC_CLASS_...)` (`jni-calls-spec.md`).

### Tests

- The package suite (`RegistryTest`, `PackageContextTest`) runs SQLite without errors.
- Nothing covers the error paths. To write first, as a framework-suite test on an in-memory
  database: a unique and a foreign key violation, a syntax error, a write to a read-only database,
  opening a missing path, opening a file that is no database, `simpleQueryForLong` on an empty
  result (`SQLiteDoneException`), a cancelled query, a bind index out of range. Each checks the
  class and that the message holds `code <n>`.
- CTS of AOSP 10: `cts/tests/tests/database/src/android/database/sqlite/cts/` has tests for the
  Abort, Constraint, DatabaseCorrupt, DiskIO, Done, Full and Misuse exceptions and for
  `SQLiteException`. Whether they compile here is unchecked.

## SQLiteGlobal

### Interface

`android.database.sqlite.SQLiteGlobal`: `private static native int nativeReleaseMemory()`.

### Spec source

`core/jni/android_database_SQLiteGlobal.cpp` (92 lines): `sqlite3_release_memory(8 MiB)`.

AOSP's file also configures SQLite once per process when its natives are registered:
`SQLITE_CONFIG_MULTITHREAD`, SQLite's log sent to the Android log (OK, CONSTRAINT, SCHEMA, NOTICE
and WARNING_AUTOINDEX only with verbose logging on, WARNING as a warning, the rest as errors), an
8 MiB soft heap limit, then `sqlite3_initialize`.

### What Dine needs

- Whether to add the configuration is a design choice. `sqlite3_config` answers `SQLITE_MISUSE`
  once SQLite is initialised (SQLite's documentation). On iOS one process holds every app, Dine
  itself and the system's `libsqlite3`, so another user may have initialised it, and a soft heap
  limit would bind all of them. Not checked on the phone.
- `sqlite3_release_memory` frees nothing unless SQLite was built with
  `SQLITE_ENABLE_MEMORY_MANAGEMENT` (SQLite's documentation); whether the two libraries were is
  unchecked. The return value is the bytes freed, so 0 is a correct answer.

### Today

38 lines, none ours, under AOSP's notice. The object calls `sqlite3_release_memory` and no other
SQLite function, so none of the configuration above happens.

### Tests

None calls it. `SQLiteDatabase.releaseMemory()` reaches it: one framework test that the call
returns a value of at least 0.

## Log

### Interface

`android.util.Log`:

```java
public static native int println_native(int bufID, int priority, String tag, String msg);
private static native boolean native_is_loggable(int priority, String tag);
```

AOSP 10 has `isLoggable(String, int)` itself as the native, and
`logger_entry_max_payload_native()`. AOSP's `Log.java` (9 upstream lines here) needs four classes
that are missing here, so the two natives stay.

### Spec source

`core/jni/android_util_Log.cpp` (138 lines), `liblog`'s `android/log.h`.

- `println_native`: a null message throws `NullPointerException("println needs a message")`; a
  buffer id outside `[0, LOG_ID_MAX)` throws `NullPointerException("bad bufID")`; both return -1.
  A null tag is passed on as null. The result is `__android_log_buf_write`'s.
- `isLoggable`: a null tag is false, else `__android_log_is_loggable(level, tag,
  ANDROID_LOG_INFO)`: INFO is the level when nothing is set.

### What Dine needs

- `ANDROID_LOG_TAGS` sets the level (`dine-atl/README.md`, "Tips": `ANDROID_LOG_TAGS=*:v`). The
  interpreter, apps and package suites read markers from log lines, so a changed level or line
  format breaks them all at once.
- liblog comes from dine-art on Linux and iOS. On Linux an app's own native code may log through
  bionic_translation's liblog; whether both are loaded in one process is unchecked.
- Strings: ART's `GetStringUTFChars` writes an emoji as one 4-byte sequence, so it reaches the log
  as plain UTF-8.
- Called from any thread, inside lifecycle code, with no exception pending.

### Today

77 lines, none ours, under AOSP's notice. The object calls `__android_log_buf_write`, `dlsym`,
`fwrite` and `stderr`. The `dlsym` and `fwrite` uses have no counterpart in AOSP's file: the spec
writer finds out from a run, not from the code, what stops working without them. dine-art's
liblog exports `__android_log_buf_write` and `__android_log_is_loggable` on Linux and in the iOS
archive, so a port of AOSP's file links on both.

### Tests

- Every suite that reads log markers fails when logging breaks.
- Not covered: `isLoggable` (no test calls it), a null message, a null tag, a bad buffer id,
  `Log.wtf`. CTS of AOSP 10: `cts/tests/tests/util/src/android/util/cts/LogTest.java`.

## SystemClock

### Interface

`android.os.SystemClock` declares seven natives: `setCurrentTimeMillis(long)` (boolean),
`uptimeMillis`, `elapsedRealtime`, `elapsedRealtimeNanos`, `currentThreadTimeMillis`,
`currentThreadTimeMicro`, `currentTimeMicro` (all `long`). The binaries export five:
`currentThreadTimeMicro` and `currentTimeMicro` (hidden API) throw `UnsatisfiedLinkError` today. A
rewrite fills them in.

The file also defines `int64_t atl_elapsed_ns(void)` (declared in `src/shared/upcall.h`, ours),
the clock the `device` slot's events are stamped with.

### Spec source

- `core/jni/android_os_SystemClock.cpp` (106 lines): thread time is `CLOCK_THREAD_CPUTIME_ID`, in
  ms or us; `currentTimeMicro` is `gettimeofday`.
- `system/core/libutils/SystemClock.cpp` for the uptime and realtime functions.
- In AOSP 10 `setCurrentTimeMillis` is Java over the alarm service; so it is at 5.1.1; 4.4.4
  declares it native.

### What Dine needs

These are our decisions, not upstream's (`notes/atl-port.md`, the SystemClock bullet;
`notes/decisions.md`, the `System.nanoTime` entry):

| Function | Linux | Darwin | Why |
|---|---|---|---|
| `uptimeMillis` | `CLOCK_MONOTONIC` | `CLOCK_UPTIME_RAW` | stops in sleep; the same clock as `System.nanoTime`. Choreographer schedules from one against the other |
| `elapsedRealtime`, `elapsedRealtimeNanos`, `atl_elapsed_ns` | `CLOCK_BOOTTIME` | `CLOCK_MONOTONIC` | counts sleep |

`setCurrentTimeMillis` answers false where the process may not set the clock. An iOS app never may
(unchecked by a run).

### Today

63 lines: 29 ours, 17 upstream lines not in AOSP. `git blame` separates them; ours can be carried
over by whoever does the swap, as they are MIT.

### Tests

- `uptimeMillis` is read by at least 14 test sources and by every Handler delay.
- Not covered: a check that `uptimeMillis` and `System.nanoTime() / 1000000` stay within a few ms,
  that `elapsedRealtime >= uptimeMillis`, that thread time grows under load and not in sleep, and
  that the two missing natives answer.
- CTS of AOSP 10: `cts/tests/tests/os/src/android/os/cts/SystemClockTest.java`.

## Process

### Interface

`android.os.Process` declares 24 natives in Java; the binaries export three:

```java
public static final native long getElapsedCpuTime();
public static final native int getThreadPriority(int tid);
public static final native boolean is64Bit();
```

The other 21 throw `UnsatisfiedLinkError` when called. `setThreadPriority` and `readProcFile` are
Java here.

### Spec source

`core/jni/android_util_Process.cpp`:
- `getElapsedCpuTime`: `CLOCK_PROCESS_CPUTIME_ID` in ms, 0 when the read fails.
- `getThreadPriority`: `getpriority(PRIO_PROCESS, tid)` with `errno` cleared first; `ESRCH` and
  `EINVAL` throw `IllegalArgumentException`, `EPERM` and `EACCES` `SecurityException`, the rest
  `RuntimeException` (`signalExceptionForPriorityError` in that file).
- `is64Bit` is Java in AOSP 10: `VMRuntime.getRuntime().is64Bit()`. Taking that line removes the
  native.

### What Dine needs

- On Darwin `PRIO_PROCESS` takes a process id, not a thread id, so `getThreadPriority(tid)` for
  another thread has no direct call. Both `Process.setThreadPriority` methods are empty in our
  Java, so an app that sets a priority and reads it back sees the old one on every platform.
  Decide in the spec whether the pair starts to agree.
- Several apps share the process on iOS: CPU time is the process's, so each app sees the sum.
  Decide whether that stays.
- `getUidForName` and `getGidForName` are small and in the same AOSP file (`getpwnam`,
  `getgrnam`, digits taken as the id, -1 for none). Add them only if an app needs them.

### Today

26 lines, none ours.

### Tests

No suite calls any of the three, and nothing in `src/api-impl` does. To write first, in the
framework suite: CPU time grows after a busy loop; a new thread's priority is
`THREAD_PRIORITY_DEFAULT`; an unknown thread id throws; `is64Bit` is true on both platforms. CTS of AOSP
10: `cts/tests/tests/os/src/android/os/cts/ProcessTest.java`.

# Item 5: NDK stubs of the desktop build

`libandroid.so`, the NDK library an app's own native code links. Only the desktop build makes it:
the loading of an app's `.so` files is the `native` slot (`notes/atl-port.md`), and iOS has no
backend for it. If the gtk build goes (`README.md`, "Decisions" 1), these three files go with
it and no rewrite is needed. If it stays, or the `native` slot gets an iOS backend, a rewrite
should sit where that backend can use it, with no gtk or glib.

The same library also holds files this item leaves out:

| File | Lines | Why it is out |
|---|---|---|
| `input.c` | 173 | gtk input queue, upstream behaviour that needs a spec of its own |
| `looper.c` | 45 | in the pending merge `d658957d..2db81583` |
| `egl.c`, `native_window.c`, `media.c`, `asset_manager.c` | 369, 289, 197, 70 | large, or tied to the gtk surface and media code |
| `bitmap.c` | 15 | half ours |

Spec source for all three: the public NDK headers `include/android/{configuration,sensor,trace}.h`
of `frameworks/native`, and `native/android/{configuration,sensor,trace}.cpp` and
`libandroid.map.txt` of `frameworks/base`.

**Exported symbols against AOSP 10's `libandroid.map.txt`:**

| Family | AOSP 10 exports, missing here |
|---|---|
| `AConfiguration_` | `getLayoutDirection`, `setLayoutDirection`, `getScreenWidthDp`, `setScreenWidthDp`, `getScreenHeightDp`, `setScreenHeightDp`, `getSmallestScreenWidthDp`, `setSmallestScreenWidthDp`, `isBetterThan` |
| `ASensorEventQueue_` | `requestAdditionalInfoEvents` |
| `ASensor_` | `getHandle` |
| `ASensorManager_` | `getDefaultSensorEx` |
| `ATrace_` | `beginSection`, `endSection`, `beginAsyncSection`, `endAsyncSection`, `setCounter` |

`AConfiguration_getScreenRound` and `AConfiguration_setScreenRound` are exported here and in
AOSP's `configuration.cpp`, and absent from its map file. An app library that imports a missing
symbol fails at load or at the first call, depending on how bionic_translation's linker binds it
(unchecked).

## trace.c

Today: 6 lines; exports `ATrace_isEnabled` only.

The six functions of `trace.h`. Tracing is off: `ATrace_isEnabled` answers false, the rest do
nothing. `begin` and `end` calls may be unbalanced and come from any thread. `ATrace_beginSection`
and `endSection` are API 23, the async and counter ones API 29.

Test: a native test that resolves the six names and calls them.

## configuration.c (ATL-118, done)

Today: 425 lines, 107 of them upstream lines not in AOSP. By :=bug-tracker::ATL-118=:,
`AConfiguration_new` answers NULL, `AConfiguration_fromAssetManager` does nothing and every getter
answers -1, so native code sees no configuration.

- `AConfiguration` is opaque to apps. AOSP's is libandroidfw's `ResTable_config`, which
  `androidfw_c_api.h` exposes as a plain C struct (line 297) with every field the getters need.
- Each getter and setter is a field or a masked part of one: `inputFlags` (keys hidden, nav
  hidden), `screenLayout` (size, long, layout direction), `screenLayout2` (round), `uiMode` (type,
  night). AOSP's masks and shifts are in `androidfw/ResourceTypes.h`; the public values are the
  `ACONFIGURATION_*` constants of `configuration.h`. Language and country are copied as two chars
  without a terminator.
- `AConfiguration_diff`, `match` and `isBetterThan` are `ResTable_config`'s C++ methods `diff`,
  `match` and `isBetterThan`. The C API exports none of them.
- `AConfiguration_fromAssetManager` needs the asset manager's current configuration. The C API has
  `AssetManager_setConfiguration` (line 501) and no getter.

So dine-art's C API needs four additions first: a configuration getter, `diff`, `match` and
`isBetterThan`. They are our code over AOSP's C++ and need no clean room. How an
`AAssetManager *` maps to the `struct AssetManager *` of the C API is decided by
`libandroid/asset_manager.c`; the spec states that mapping, since the implementer can't read it.

What Dine needs: the values must agree with the Java `Configuration` the same app sees, which
`AssetManager.setConfiguration` feeds (density, orientation, night mode, locale, screen sizes in
dp). A call after a rotation or a theme change must see the new values.

Tests: none today. A native test can set every field, read it back, and check `copy`, `match`
and `diff`. `fromAssetManager` needs an app process: an activity whose Java side compares its
`Configuration` with what its native side reads. The framework
suite's `graphics/BitmapNdkTest` is the pattern: it reaches `libandroid`'s bitmap functions through
our test hooks on the gtk build, with no native code in the test app.

## sensor.c (ATL-204, done)

Today: 156 lines, 70 of them upstream lines not in AOSP. By :=general-todo::ATL-204=:, the default
sensor is always NULL and the list is empty, while Java's `SensorManager` lists the machine's
sensors.

Our own code already has what the rewrite calls, and the implementer may read it:
- `src/shared/sensor_service.h`: one queue per listener, `sensor_service_queue_new`, `_enable`,
  `_disable`, `_take`, `_flush`, `_queue_free`. It names its threads and lock rules.
- `src/slots/device.h`: `device_sensors_list`, with name, vendor, type, range, resolution and
  delays.
- `src/shared/android_hardware_SystemSensorManager.c`: how the Java side uses both.

What AOSP's file and the header fix:
- An `ASensorList` is an array of `ASensor const *` owned by the manager, valid for the process.
- `ASensorManager_createEventQueue` adds the queue's file descriptor to the given `ALooper` with
  the caller's ident, callback and data, for input events. NULL looper: NULL.
- `ASensorEventQueue_hasEvents`: 1, 0 or negative, without blocking. `getEvents`: at most `count`
  events, the number read, oldest first.
- `registerSensor` is enable plus period; `setEventRate` is in microseconds; a negative period is
  `BAD_VALUE`. `enableSensor` alone uses the sensor's default period.
- NULL arguments: `BAD_VALUE` (-22), NULL, or the family's invalid constant
  (`ASENSOR_TYPE_INVALID`, `ASENSOR_DELAY_INVALID`, `ASENSOR_FIFO_COUNT_INVALID`), with an error in
  the log.
- `ASensorEvent` is 104 bytes: version, sensor handle, type, timestamp in ns on
  `elapsedRealtimeNanos`'s clock, 16 floats, flags. Values keep the order and units of the Java
  `SensorEvent`.
- `ASensorManager_getDefaultSensorEx` picks by type and wake-up flag.
- Direct channels (`createSharedMemoryDirectChannel`, `createHardwareBufferDirectChannel`,
  `configureDirectReport`): unsupported. `ASensor_isDirectChannelTypeSupported` answers false,
  `getHighestDirectReportRateLevel` `ASENSOR_DIRECT_RATE_STOP`, the create calls a negative error.

What Dine needs:
- The service signals a queue once until its events are taken, so one `eventfd` (a pipe where
  there is none) per queue is enough: written in the signal callback, drained in `getEvents`. The
  callback runs under the service's lock, so it must not call back into the service.
- `sensor_service_queue_new` takes the app, so its sensors stop when the app ends.
  `getInstanceForPackage` names one; which app a native call belongs to without a package
  needs a rule (the calling thread's app, as other natives do it).
- Sensors behind a permission follow the Java side's rule (`withheld` in the service).

Tests: none today. A native test against the headless `device` backend's test hooks
(`src/shared/device_hooks.c`) can feed events, but `libandroid` is built only for gtk, so it runs
under `test native --gtk`. CTS of AOSP 10: `cts/tests/sensor/jni/`
(`SensorTestCases.cpp`, `android_hardware_cts_SensorNativeTest.cpp`).

# Handing a target out

1. Pick the target and settle its open choices above (XmlBlock's interface, SQLiteGlobal's
   configuration, Process on Darwin).
2. Write the missing tests against today's build first; they are the oracle, and a test that
   fails on ATL's version shows a defect to leave out of the spec. Tests are our code and may be
   written by someone who has read ATL.
3. Cut the brief: interface, spec source with the tag, needs, tests. Add the build rules of
   "Order" and the "exists in every build" rule of `future-dirty-ATL-upstream-spec.md`.
4. Give a fresh session a folder outside this repo with the brief, AOSP's files and the headers
   it needs (`androidfw_c_api.h`, `jni.h`, the generated JNI header of the class, our own headers
   named above). It must not open `dine-atl`, its history or the ATL project on the web. The wrapper
   generator's author works this way.
5. Someone else puts the file in place of ATL's, adds its `doc/AOSP.md` row when it is a port, and
   runs `tools/dine linux build`, the native, framework, interpreter and package suites on both
   Linux builds, `tools/dine ios build-atl` and the phone's interpreter suite. Item 5 needs only
   the gtk runs.
6. Count again with `inventory.py` and update `README.md`.

# How the facts were collected

- Line counts: `dine-atl-files.tsv` (2026-12-14), columns `lines`, `our_lines`,
  `upstream_not_in_aosp`.
- Java declarations: `grep native` in `src/api-impl` and the tracked `generated_headers/`.
- Exports: `nm -D --defined-only` on `out/linux/build/dine-atl-headless/libtranslation_layer_main.so`
  and `out/linux/build/dine-atl/libandroid.so`; external calls: `nm -u` on the object files.
- AOSP behaviour: read in the files named above at `android-security-10.0.0_r75`. CTS file names:
  the folder listings at `android-10.0.0_r1`; no CTS test was read or run.
- Test coverage: a search of `dine-atl/tests` and `tests` for the class names.
