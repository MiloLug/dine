<!-- SPDX-License-Identifier: MIT -->
# NDK configuration, sensors and tracing in C: spec

What the author of these files writes, and all they are given besides the toolchain's and the NDK's public documentation.

Three parts of `libandroid.so`, the library an Android app's own native code links, for a Linux desktop. Port the named AOSP C++ files (tag `android-security-10.0.0_r75`, in `aosp/`) to C. Where this text and AOSP's file differ, this text wins.

| File to write | AOSP source, under `aosp/` | Test to write |
|---|---|---|
| `src/libandroid/trace.c` | `base/native/android/trace.cpp` | `tests/libandroid/trace_test.c` |
| `src/libandroid/configuration.c` | `base/native/android/configuration.cpp` | `tests/libandroid/configuration_test.c` |
| `src/libandroid/sensor.c` | `base/native/android/sensor.cpp`; behind it `native/libs/sensor/{Sensor,SensorManager,SensorEventQueue,BitTube}.cpp` | `tests/libandroid/sensor_test.c` |

## All files

- Each file of `src/` opens with its AOSP source's copyright and licence header, plus a line that names the source files and the tag and says "ported to C for dine-atl". The tests are new: `/* SPDX-License-Identifier: MIT */`.
- Plain C (GNU C17), gcc and clang, Linux. No glib, no GTK, no C++. Everything that isn't an export is `static`.
- Exports: what `aosp/base/native/android/libandroid.map.txt` lists for `AConfiguration_*`, `ASensor*_*` and `ATrace_*`, and `AConfiguration_getScreenRound` and `_setScreenRound`. Nothing else. The prototypes are those of `include/android/{configuration,sensor,trace}.h`, which are newer than the tag; functions only they know are left out.
- Includes, spelled from the root folder: `"src/shared/sensor_service.h"`, `"src/shared/device_hooks.h"`, `"src/shared/app.h"`, `"src/api-impl-jni/util.h"`, `<androidfw/androidfw_c_api.h>`, `<android/...>`. `android/looper.h` comes in through `android/sensor.h`. `util.h`, `app.h` and `upcall.h` here are cut down to what this text needs; the functions they declare, and the `ALooper_*` functions, exist elsewhere, so a test brings its own.
- Any thread may call any function. A queue or a configuration is used by one thread at a time, but a sensor's events come on another.
- AOSP's error values are negative `errno`s: `BAD_VALUE` is `-EINVAL`, `INVALID_OPERATION` `-ENOSYS`, `NO_MEMORY` `-ENOMEM`. Errors that AOSP's files log go through `android_log_printf(ANDROID_LOG_ERROR, ...)` with their `LOG_TAG`.

## trace.c

Tracing is off: `ATrace_isEnabled` answers false, the others do nothing. Calls may be unbalanced.

## configuration.c

- `struct AConfiguration` holds one `struct ResTable_config`, AOSP's `ResTable_config` in C. Its masks and shifts are in `aosp/base/libs/androidfw/include/androidfw/ResourceTypes.h`.
- An `AAssetManager *` is a `struct AssetManager *`. Read it between `AssetManager_lock` and `AssetManager_unlock`, through `AssetManager_getConfiguration`.
- `diff`, `match` and `isBetterThan` are `ResTable_config_diff`, `_match` and `_isBetterThan`.

## sensor.c

The sensors and their events come from `src/shared/sensor_service.h` (read its comments: threads, locks, lifetimes) and `atl_device_sensors_list` of `src/shared/device_hooks.h`. `sensor_service.c` is here for the test and to look things up; it isn't changed.

**The list**
- `atl_device_sensors_list` gives an array that stays at its address with its entries for the process. It may grow at its end while the program runs.
- A sensor's handle is its index in that array.
- Sensors for which `sensor_service_permission` names a permission aren't listed, by any function.
- An `ASensor` and an `ASensorList` that were handed out stay valid and unchanged for the process.
- One manager for every caller, whatever package is named.
- No sensor is a wake-up sensor; FIFO counts are 0; the string type is `SensorEvent`'s Java name of the type as AOSP's `Sensor.cpp` has it, "" for an unknown type; the reporting mode is `sensor_service_reporting_mode`'s. `getDefaultSensor` picks as AOSP's `SensorManager.cpp` does.
- Direct channels don't exist: the creating and configuring calls check their arguments as AOSP's and answer `INVALID_OPERATION`, `destroyDirectChannel` does nothing, no channel type is supported, the highest rate level is `ASENSOR_DIRECT_RATE_STOP`.

**A queue**
- It is one `struct sensor_queue` of the app `atl_app_current()` answers on the creating thread, and one file descriptor that is added to the looper as AOSP does. It holds a reference to its looper (`ALooper_acquire`, `ALooper_release`) until it is destroyed.
- The descriptor is readable exactly while `getEvents` would return an event, and `hasEvents` says the same. The service makes that take some care: it signals once, on the thread that brings the event and under its own lock, so the callback may only write the descriptor; a take of any size, also one that leaves events behind, clears its pending signal; a disable drops the sensor's waiting events without a signal. An app that reads one event per callback gets them all without a new event coming, and a looper never spins on an empty queue.
- The app may end while the queue lives. The queue then gets no more events, enabling fails, and destroying it still works.
- `enableSensor`: period 200000 µs. `registerSensor`: the given period; the latency is checked and has no effect. `setEventRate` and `disableSensor` of a sensor that isn't enabled in the queue answer `BAD_VALUE`; an `ASensor` that can't be enabled, too.
- `getEvents` answers how many it wrote, at most `count`, oldest first; 0 on an empty queue, as AOSP's code does (`BitTube.cpp`), whatever the header's comment says.
- An event: `version` is the struct's size, 104; `sensor` the handle; `type`; `timestamp` as the service has it; the 16 values in `data`; everything else 0. For the types whose union member has a `status` (the `ASensorVector` ones: accelerometer, magnetic field, orientation, gyroscope, gravity, linear acceleration; and heart rate) it is the event's accuracy.
- A one-shot sensor (reporting mode) is disabled in the queue once its event is taken.
- `requestAdditionalInfoEvents` answers 0; no sensor sends such events.

## Building and testing here

```sh
cc -Wall -O2 -D_LARGEFILE64_SOURCE '-D__INTRODUCED_IN(api)=' -UATL_TEST_HOOKS -I. -Iinclude ...
```

- No warning from gcc or clang with `-Wall`.
- Each test is one program without arguments that links its file of `src/libandroid/`, prints a line per failed check and exits with 1 when there is one. `configuration_test` also links `-Llib/art -landroidfw` (run with `-Wl,-rpath,$PWD/lib/art`); `sensor_test` links `src/shared/sensor_service.c` and `-pthread` and brings a fake `device_sensors_list`, `device_sensors_start` and `device_sensors_stop`, `atl_app_current`, `android_log_printf` and the `ALooper_*` functions, and feeds events through `atl_upcall_sensor_event`.
- `trace_test`: the six names link and can be called in any order.
- `configuration_test`: every setter and getter, also that a masked setter leaves its field's other bits; a new one is all zero; `copy`, `diff`, `match`, `isBetterThan`; `fromAssetManager` on an `AssetManager_new()` with a configuration set, again after another is set.
- `sensor_test`: every rule above, among them one event at a time out of many, a disable that empties the queue, an event from another thread while the queue is read, a full service queue, an ended app, the list after it grew, null arguments.
- A run script, `tests/run.sh`, builds and runs all three with gcc, clang and `-fsanitize=address,undefined` (and `thread` for `sensor_test`).
