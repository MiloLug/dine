<!-- SPDX-License-Identifier: MIT -->
# Lane Z: small parts

Three parts that share nothing: the time zones of `java.util` in dine-art, one C header in dine-art, and two D-Bus
interface files in dine-atl. For the time zones no old file is taken out of the room: `TimeZone.java` and its
neighbours are AOSP's and OpenJDK's, and you edit them in place. The header and the two XML files are missing and are
written new.

## Part 1: time zones

### Today

`java.util.TimeZone` asks AOSP's `libcore.util.ZoneInfoDB`, which reads a `tzdata` file. No such file ships with our
libcore, on Linux or iOS, so every id but `GMT`, `UTC` and the custom `GMT+hh:mm` ids gives GMT, the default zone
included. ICU4J (`android.icu`) has its own zone data in `core-libart-hostdex.jar`, version 2026f, and `java.time`
takes its rules from there (`java/time/zone/IcuZoneRulesProvider.java`). Both work.

### Wanted

ICU4J's data is the one source of zones for `java.util`, `java.time` and `android.icu`. No `tzdata` file is added.

- **`getTimeZone(String)`** as `java.util.TimeZone` documents it for Android:
  - an id that ICU4J has gives that zone, with the id it was asked by, aliases included: `Europe/Kiev` stays
    `Europe/Kiev`;
  - a custom id (`GMT+5`, `GMT+0530`, `GMT-8:00`) gives a zone with the normalized id (`GMT+05:00`, `GMT+05:30`,
    `GMT-08:00`); hours over 23 or minutes over 59 make it an unknown id;
  - the first of these two that fits wins: `GMT+0` and `GMT-0` are ids of ICU's data and stay as they are. ICU also
    takes custom ids that Android doesn't, such as `gmt+5` and `GMT+05:30:15`: unknown here;
  - an unknown id gives GMT, with the id `GMT`. ICU's own placeholder `Etc/Unknown` counts as unknown, and so does a
    name that ICU would accept after changing it: ids are case sensitive;
  - null throws `NullPointerException`.
- **`toZoneId()`** throws for no id that `getAvailableIDs()` lists, and its rules agree with the zone from 1900 on,
  except for `EST`, `MST` and `HST`: `ZoneId.SHORT_IDS` makes them fixed offsets, while ICU's data links them to
  Panama, Phoenix and Honolulu. That stays, as on Android. Compare these three with `java.time` through
  `ZoneId.of(id)`, not through `toZoneId()`.
- **`getAvailableIDs()`**: every zone of ICU4J's data except `Etc/Unknown`, in the order of `String.compareTo`
  (`libcore.icu.TimeZoneNames.getDisplayName` searches them binary), none twice, a new array at each call. Each id
  resolves to a zone of that id. `getAvailableIDs(int)`: those whose raw offset is the given one.
- **Offsets.** `getOffset(long)`, `getOffset(int, ...)`, `getRawOffset`, `getDSTSavings`, `useDaylightTime`,
  `observesDaylightTime` and `inDaylightTime` agree with `android.icu.util.TimeZone` for the same id, and
  `getOffset(long)` with `java.time`'s rules, for any instant from 1900 to 2100. Rules that go on for good (New York)
  hold after 2037 too. In `GregorianCalendar` and `SimpleDateFormat`, `ZONE_OFFSET` is the raw offset in force at that
  instant and `DST_OFFSET` the daylight saving then: not 0 exactly when `inDaylightTime` is true. Both ways, time to
  fields and fields to time.
- **Mutable objects.** `setID` and `setRawOffset` change only the object they are called on: never one that a later
  `getTimeZone` or `getDefault` hands out. After `setRawOffset` the zone has the new raw offset.
- **`equals` and `hashCode`** go by id and rules. Two calls for one id give equal zones; a zone equals its clone and
  its deserialized copy; New York and Madrid differ; an alias and its target differ, since the id does; after `setID`
  on one of two equal zones they differ. Equal zones have equal hash codes. `hasSameRules` ignores the id: an alias
  and its target have the same rules. `GMT` and `UTC` stay `SimpleTimeZone`s, as on Android, so `hasSameRules` between
  them and their aliases (`Etc/GMT`, `Etc/UTC`, `Greenwich`, `Zulu`) may be false. `Calendar.equals` and
  `DateFormat.equals` compare zones, so a calendar and a date format must equal their clones.
- **Serialization.** A zone, a `Calendar` and a `SimpleDateFormat` written with `ObjectOutputStream` read back equal,
  with working offsets. Streams that a real Android device wrote (class `libcore.util.ZoneInfo`) need not be readable:
  say in the result file whether they are.
- **`setDefault`** keeps a copy; null drops it, and the next `getDefault` finds the host's zone anew.
  `android.icu.util.TimeZone` and `ZoneId.systemDefault()` follow it for a zone whose id they know; for another id,
  Android's behaviour stays.
- **`toString`** shows at least the id.
- **Names.** `getDisplayName` and `DateFormatSymbols.getZoneStrings()` work for the ids of ICU's data; a zone without
  a name in a locale shows `GMT+hh:mm`. `getZoneStrings()` takes its names from ICU4C through a native. That stays; an
  id that ICU4C doesn't know shows its offset. `libcore.icu.TimeZoneNames.forLocale` answers the ids in use in the
  locale's country from ICU's data, an empty array for a locale without a country. Only libcore's `TimeZoneNamesTest`
  calls it.

### Which class

Android answers a `libcore.util.ZoneInfo`, and `GregorianCalendar` has its own path for that class in two places. The
general path takes today's `getRawOffset()` as `ZONE_OFFSET` when it computes fields, and calls the package-private
`TimeZone.getOffsets(long, int[])` when it computes the time. The default of `getOffsets` knows only today's raw
offset, and a class outside `java.util` can't override it. How you build a zone from ICU's data is yours to choose;
say in the result file why. Keep in mind:

- AOSP's own data stops at 2037, and `ZoneInfo` answers a later instant by the last change it holds.
- `android.icu.impl.OlsonTimeZone` gives transitions and final rules; `IcuZoneRulesProvider` shows how they are read,
  and which assumptions about them hold.
- `OlsonTimeZone.equals` is true as soon as the ids and the type maps match: after `setRawOffset` on one of two zones
  it still says equal. Its `hashCode` includes the id of its final zone, which `cloneAsThawed` sets on the original as
  well, so the hash of a zone can change and equal zones can differ in it.
- `OlsonTimeZone.setRawOffset`, in a zone whose final rules haven't started, moves their start to 1970, and offsets
  since 1970 then follow today's rules. AOSP's `ZoneInfo` shifts the whole history by the difference: do that.
- What nothing uses any more goes, tests and makefile lines with it (`libcore/openjdk_java_files.mk` or
  `libcore/non_openjdk_java_files.mk`, by directory; a new file needs its line there); list it in the result file.
  `java.lang.System` takes ICU's data path (`android.icu.impl.ICUBinary.dataPath`) from `TimeZoneDataFiles`: that
  property keeps its value. The line `Couldn't find any tzdata file!` must not be logged any more.
- Files of OpenJDK keep their license and headers; mark an edit there as AOSP does (`// Android-changed: ...`), with
  `Dine-changed`. A file of your own starts with the SPDX line for MIT.

### The default zone

`TimeZone.getDefault()` finds it once and keeps it until `setDefault`. The first source that is there decides:

1. `TimezoneGetter`, when one is set and answers an id (AOSP's hook; nothing sets it today).
2. The Java system property `persist.sys.timezone`, when it is there and not empty. Dine passes it on iOS as a VM
   option, with the phone's zone id; on Linux nobody sets it. The integrator writes that side. An app that changes
   `user.timezone` changes nothing, as on Android.
3. The environment variable `TZ`, as POSIX and glibc read it: an optional leading `:`, then an id, or the absolute
   path of a zone file, whose id is what follows the `zoneinfo` directory. An absolute path outside one that is a
   symbolic link is followed as in 4 (`TZ=:/etc/localtime` is common). Set and empty means UTC.
4. `/etc/localtime`, when it is a symbolic link into a `zoneinfo` directory: the id is what follows that directory. A
   link may lead to another one: stop at the first path that names a `zoneinfo` directory, since resolving further can
   turn an alias into its target. This is what systemd documents (`man 5 localtime`).
5. `/etc/timezone`: its first line, trimmed.

In 3 and 4 a leading `posix/` or `right/` of the id is dropped.

**A source whose id ICU4J doesn't know** (a newer zone, a POSIX rule such as `CET-1CEST,M3.5.0,M10.5.0`, a zone file
of the host's own), and a host where no source names an id, end in a zone of fixed offset: the offset that the C
library's `localtime_r` gives for now (after `tzset`), as a custom id (`GMT+05:45`; `GMT` when it is 0). Whole
minutes, seconds dropped; an offset beyond 18 h gives `GMT`, since `ZoneOffset` allows no more. Later sources are not
asked after one named an unknown id: they could name another zone than the one that was set. The first time this
happens for an id, one line goes to the log (`System.logW`), with the id and the zone taken. Java has no call for the
host's offset, so this needs a small native; put it where the static iOS build registers it as well
(`libcore/luni/src/main/native`, `Register.cpp`). `TimeZone.java` declares two private natives that nothing defines or
calls: they may go.

Nothing on this path throws: a file that is missing, can't be read, is empty or holds binary data counts as absent.
`ZoneId.systemDefault()` and `android.icu.util.TimeZone.getDefault()` accept every zone that comes out of it.

### Threads and cost

- `android.icu.util.TimeZone.getDefault()` takes the monitor of `java.util.TimeZone.class` first and its own second,
  to avoid a deadlock (the comment there says how). Never call into `java.util.TimeZone` while holding a lock that a
  path from `java.util.TimeZone` takes. A class initialiser counts as a lock: don't touch ICU from the static
  initialiser of `java.util.TimeZone`, and prefer to look zones up in ICU outside its monitor.
- Apps ask for zones often (`Calendar.getInstance()` asks for the default each time): the default zone and the zones
  asked for most recently must not be built again. The code runs in the interpreter, without a JIT. Bound any cache;
  ICU keeps its own zone objects in a soft one (`ZoneMeta.getSystemTimeZone`).
- A VM that never asks for a zone doesn't load ICU's zone data. Measure the first `getDefault()` and the first full
  `getAvailableIDs()`, before and after, with `-Xint`, and put the numbers in the result file.
- One process holds several apps, which share the default zone today. Making it per app is `:=multi-app::MA3=:`'s, not
  yours.

### Tests

- A new runtime test `dine-0018-timezone` in `dine-art/tests/runtime/authored/`, on the `[ios]` list of `corpus.toml`.
  It covers "Wanted" with explicit zones only, so its output doesn't depend on the host: among them America/New_York
  and Europe/Madrid (January and July, and one instant after 2037), Asia/Kolkata, Europe/Kyiv (named so only since
  2022), America/Mexico_City (no summer time since 2022), Europe/Moscow in July 2012 (+4 h, no daylight time; +3 h
  now) with its calendar fields both ways and its zone name, and a comparison of all ids with `android.icu` and
  `java.time` at sampled instants. Keep it under 20 s in the interpreter.
- A second one, `dine-0019-host-zone`, for the default zone, Linux only, with a `run` script: the property, `TZ` in
  each form, and an unknown id in each. The integrator runs the variants of the files under `/etc` himself, in a mount
  namespace: say in the result file which cases you want there.
- See each new test fail first: on the code as it is, and the equality rows with `equals` taken out.
- `dine-art/tests/runtime/README.md` lists the tests that run on the phone.
- The host here is `Europe/Madrid`. A suite that breaks since the default zone isn't GMT any more: report it with the
  test's name. Don't pin a zone without saying so.
- `dine-atl/src/api-impl/android/text/format/WallTime.java` says in its class comment that no zone data is there. Its
  behaviour stays; correct the comment.

### Open entries

- `:=bug-tracker::ART-3=:`: this part closes it. On iOS the phone run proves it, which the integrator does.
- Not wanted: following a change of the phone's zone while Dine runs. The integrator files a ticket.

## Part 2: `dine-art/bionic_translation/linker/dlfcn.h`

`art/runtime/jni/java_vm_ext.cc` and `art/runtime/ti/agent.cc` include it by this path, to load JNI libraries and
agents. No other file does.

- **Linux.** The loader for Android's libraries is `libdl_bio.so` (in the Linux prefix; ART links `-ldl_bio`). It
  exports, with C linkage, `bionic_dlopen`, `bionic_dlsym`, `bionic_dlclose` and `bionic_dlerror`. Each has the
  parameters and the result of the POSIX function without the prefix (`dlopen(3)`, `dlsym(3)`), except that
  `bionic_dlerror` returns a `const char *` (as `dine-atl/src/api-impl-jni/android_app_NativeActivity.c` declares it).
  The header declares these four.
- **Apple.** There is no such library: the four names mean the system's functions.
- Both files pass `RTLD_NOW`. Its value for the library is Android's (2 on LP64), which is glibc's and Apple's too, so
  the system's `<dlfcn.h>` may supply it.
- Both include it from C++, and both get the system's `<dlfcn.h>` through `ti/agent.h` too, one before this header,
  one after. Either order must compile without a redefinition.
- Check: ART builds for Linux and links; `dine-0007-native-libs` and `dine-0002-jni-args` pass. The integrator builds
  iOS.

## Part 3: the UnifiedPush interfaces

`dine-atl/src/backends/system/desktop-linux/org.unifiedpush.Connector1.xml` and `org.unifiedpush.Distributor1.xml`:
D-Bus introspection data (the format of the D-Bus specification, "Introspection Data Format"). `dine-atl/meson.build`
runs `gdbus-codegen` on each, with the interface prefix `org.unifiedpush`, for the gtk build. `push.c` beside them
uses the generated Connector1 skeleton. Write our own files, MIT, from the published protocol:

UnifiedPush specifications, version 1 of the D-Bus interfaces, `specifications/dbus.md` at commit
`69a69d172ecbe2c3ffb9fa9d9ea5df4430191666` of `https://github.com/UnifiedPush/specifications` (2022-06-22). Name this
source in each file. The table below has all of it that you need. Don't look for the XML files that the repository
also holds.

| Interface | Method | In | Out |
|---|---|---|---|
| `org.unifiedpush.Connector1` | `Message` | token `s`, message `ay`, message id `s` | nothing |
| | `NewEndpoint` | token `s`, endpoint `s` | nothing |
| | `Unregistered` | token `s` | nothing |
| `org.unifiedpush.Distributor1` | `Register` | service name `s`, token `s`, description `s` | result `s`, reason `s` |
| | `Unregister` | token `s` | nothing |

- The caller of a Connector1 method must not wait for an answer; a method without a result can say so with the D-Bus
  annotation `org.freedesktop.DBus.Method.NoReply`.
- The message is the raw bytes that were posted: any byte can occur, zero included. The id, the description and the
  reason may be empty. The token in `Unregistered` is empty when the call confirms an unregistration.
- The result of `Register` is `REGISTRATION_SUCCEEDED` or `REGISTRATION_FAILED`.
- `push.c` is not yours. It reads the message's bytes from the call's parameters itself, and its handler for `Message`
  takes the generated type of `ay` without an annotation. Check: `tools/dine linux build atl` without a new warning.
- The current version of the protocol has other interfaces (Connector2, Distributor2). Not wanted here.
