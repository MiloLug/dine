<!-- SPDX-License-Identifier: MIT -->
# Android framework natives in C: spec

What the author of these files writes, and all they are given besides the toolchain's, JNI's and SQLite's public documentation.

Port the named AOSP C++ files (tag `android-security-10.0.0_r75`, in `aosp/`) to C, function by function, for a runtime where the natives are found by their exported names. Where this text and AOSP's file differ, this text wins.

| File to write | AOSP source, under `aosp/` |
|---|---|
| `src/api-impl-jni/android_util_Log.c` | `base/core/jni/android_util_Log.cpp` |
| `src/api-impl-jni/android_os_SystemClock.c` | `base/core/jni/android_os_SystemClock.cpp`, `core/libutils/SystemClock.cpp` |
| `src/api-impl-jni/os/android_os_Process.c` | `base/core/jni/android_util_Process.cpp` |
| `src/api-impl-jni/database/android_database_SQLiteGlobal.c` | `base/core/jni/android_database_SQLiteGlobal.cpp` |
| `src/api-impl-jni/database/android_database_SQLiteCommon.c` and `.h` | `base/core/jni/android_database_SQLiteCommon.cpp` and `.h` |
| `src/api-impl-jni/content/android_content_res_XmlBlock.c` | `base/core/jni/android_util_XmlBlock.cpp` |
| `src/api-impl-jni/content/android_content_res_StringBlock.c` | `base/core/jni/android_util_StringBlock.cpp` |

## All files

- Each file opens with its AOSP source's copyright and licence header, plus a line that names the source file and the tag and says "ported to C for dine-atl".
- Plain C (GNU C17) for gcc and clang, Linux x86-64 and iOS arm64. No glib, no C++, no `register_*` function and no `JNINativeMethod` table. Everything that isn't an export named here is `static`.
- The natives are the `Java_...` functions whose prototypes stand in `src/api-impl-jni/generated_headers/`. Write every one of the XmlBlock, StringBlock, SQLiteGlobal, SystemClock and Log headers; of the Process header only the two named below.
- Includes, spelled from the root folder: `"src/api-impl-jni/generated_headers/<name>.h"`, `"src/api-impl-jni/util.h"`, `"src/shared/input.h"`, `"src/shared/upcall.h"`, `"jni_calls.h"`, `<androidfw/androidfw_c_api.h>`, `<jni.h>`, `<sqlite3.h>`. Never `android/log.h`: `util.h` has what is needed of it. `util.h`, `input.h` and `upcall.h` here are cut down to what this text needs; the functions they declare without a file here exist elsewhere, so a test brings its own.
- Java classes are reached only through `jni_calls.h`, generated from `src/jni_calls/jni_calls.list`: `jc_class(env, JC_CLASS_IllegalArgumentException)` for a class, `jc_SQLiteException_new(env, message)` for an object. Never `FindClass` or `Get...ID`. The list holds every class needed.
- An exception without a message has a null message, as AOSP's. No exception is pending when a native is called.
- A Java `long` holds a pointer: convert through `intptr_t`.
- Any thread may call any of these; a parser or a tree is used by one thread at a time.

## Log

`println_native(bufID, priority, tag, msg)` and `native_is_loggable(priority, tag)`, AOSP's `println_native` and `isLoggable` (here with the arguments the other way round). Nothing else.

## SystemClock

| Function | Linux | Darwin |
|---|---|---|
| `uptimeMillis`; `int64_t atl_uptime_ms(void)` | `CLOCK_MONOTONIC` | `CLOCK_UPTIME_RAW` |
| `elapsedRealtime`, `elapsedRealtimeNanos`; `int64_t atl_elapsed_ns(void)` | `CLOCK_BOOTTIME` | `CLOCK_MONOTONIC` |
| `currentThreadTimeMillis`, `currentThreadTimeMicro`, `currentTimeMicro` | as AOSP | as AOSP |

The two `atl_` functions are exported; C code calls them, and also calls `Java_android_os_SystemClock_elapsedRealtime` with a null class. `setCurrentTimeMillis` answers false: no app may set the clock.

## Process

- `getElapsedCpuTime`: as AOSP.
- `getThreadPriority`: as AOSP on Linux, with its exceptions and messages. On Darwin it answers 0: `getpriority` there can't name a thread of the process.

## SQLiteGlobal

`nativeReleaseMemory` as AOSP. AOSP's configuration of the SQLite library is left out: the process shares the library with code that runs before any of this.

## SQLiteCommon

The header keeps AOSP's three tag macros and declares AOSP's overloads under names C can have, with AOSP's comments:

```c
void throw_sqlite3_exception_handle(JNIEnv *env, sqlite3 *handle);
void throw_sqlite3_exception_message(JNIEnv *env, const char *message);
void throw_sqlite3_exception_handle_message(JNIEnv *env, sqlite3 *handle, const char *message);
void throw_sqlite3_exception_errcode(JNIEnv *env, int errcode, const char *message);
void throw_sqlite3_exception_errcode_message(JNIEnv *env, int errcode, const char *sqlite3_message, const char *message);
```

- Class by result code, code names and message text as AOSP's. The table of names keeps plain numbers: the installed `sqlite3.h` may be older than a name.
- A message has any length, and holds what an app put into a table's name: it becomes a Java string through `utf8_to_jstring`, which takes standard UTF-8, and the exception is made with its class's `new(String)`, then thrown. `ThrowNew` would read the text as Modified UTF-8.
- Memory: nothing is left allocated, also when making the string or the object fails; the failure's exception then stays.
- When an exception is already pending, the functions do nothing.

## XmlBlock and StringBlock

AOSP's natives over the C interface of libandroidfw, `include/androidfw/androidfw_c_api.h`. `aosp/base/core/java/android/content/res/{XmlBlock,StringBlock}.java` are their only callers.

- The handles are `struct ResXMLTree *`, `struct ResXMLParser *` (other C code takes the parser from Java, so nothing may wrap it) and `struct ResStringPool *`.
- Null handles, unknown indexes, event numbers and exceptions are AOSP's, each native as its own function there.
- Where AOSP's `nativeCreate` of a bad document leaves the tree allocated, free it.
- The checks on `off` and `len` must hold for every pair of ints.
- StringBlock's `nativeGetString` takes the UTF-16 text (`ResStringPool_stringAt`) for both kinds of pool and makes the string with its length (`NewString`): pool text can hold NUL and characters beyond the BMP, which `NewStringUTF` gets wrong.
- `nativeGetStyle`: the spans end at `RES_STRING_POOL_SPAN_END`; the array's layout is AOSP's, three ints a span.
- `ResXMLParser_getAttributeValue` gives no status. An index that `indexOfStyle` answered is valid.

## Building and testing here

```sh
python3 build-aux/jni_calls.py --list src/jni_calls/jni_calls.list --header build/jni_calls.h --source build/jni_calls.c lib/java/exceptions.jar lib/java/core-all_classes.jar
cc -Wall -O2 -D_LARGEFILE64_SOURCE -I. -Ibuild -Isrc/jni_calls -Iinclude -fPIC -shared ... build/jni_calls.c src/jni_calls/jni_calls_rt.c -Llib/art -landroidfw -llog -lsqlite3 -Wl,-rpath,$PWD/lib/art
```

- No warning from gcc or clang with `-Wall`, with the `jni.h` in `include/` and with the JDK's (`/usr/lib/jvm/java-8-openjdk/include` and `.../include/linux` before `include/`).
- iOS, syntax only: `clang -target arm64-apple-ios17.4 -isysroot /home/liava/.swiftpm/swift-sdks/darwin.artifactbundle/Developer/Platforms/iPhoneOS.platform/Developer/SDKs/iPhoneOS.sdk -fsyntax-only` with the same include folders.
- Tests run in the JDK 8 virtual machine under `-Xcheck:jni`: small Java classes of the natives' names that declare them, the built library through `System.load`, `lib/java/exceptions.jar` on the class path. SQLiteCommon needs a test native of your own that calls its functions. `aapt2` is installed: `aapt2 compile`, then `aapt2 link` without `-I`, gives an APK whose `res/xml` files have UTF-8 pools and whose manifest has a UTF-16 one.
- Put tests and their runner, `tests/run.sh`, in `tests/`. They cover: each exception with its class and message; each null handle; truncated and random bytes as a document; a text with an emoji, a NUL or a lone surrogate from a pool; an id, class and style attribute present and absent, the style as a reference and as text; a null namespace; a parser that reads past the end; each SQLite class, a code outside the table, a message over 1000 bytes; the clocks against each other.
