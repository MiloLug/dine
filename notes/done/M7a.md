<!-- SPDX-License-Identifier: MIT -->
# :=atl-port::M7=: base: the `device` slot, sensors, vibrator, connectivity

The plan of :=atl-port::M7a=:, done, as written for its run: its paths are those of that run.
Its tasks are in the namespace `M7a` (`notes/README.md`).

Stage :=atl-port::M7a=: of `notes/atl-port.md`, written for an orchestrated run (`/orchestrate notes/M7-base.md`):
one background session per task below, each starting with no context but this file. A task reads
the shared sections (everything before "Tasks") and its own section. Facts carry their evidence
(`path:line`, a command, a fetched AOSP file); what nobody checked is under "Unverified" and is
checked by the task that meets it. Paths without a repo prefix are in the superproject
`/static/projects/mine/dine`; `dine-atl/` is the ATL fork (submodule, branch `dine`).

State at writing (2026-11-30): dine `a3656b8`, dine-atl `7c22d7cc`, dine-art `bd1d1f4a`, all clean.

## Task, in the user's words

- "how big is M7a?"
- "ok, let's implement M7a then. As it's the base - be particulary pricly and paranoid - it should
  come out PERFECT"
- "my main concern is the architecture and correct naming. Like notifications, vibration etc...
  What are they. What is their purpose. Is this os? Device? Naming and categorizing is very
  importatnt at this step"
- "The plan becam quite big - let's write it down into notes/M7-base.md for execution with the
  orchestrator. DETAILED, since it will be context-less"

## Decisions (the user's answers, verbatim labels)

1. Taxonomy: "4 slots by kind (Recommended)": `device`, `media`, `system`, `shell`; :=atl-port::M7a=: builds
   only `device`; `notes/os-features.md` becomes `notes/platform-features.md`.
2. The Linux backend's name: "desktop-linux (Recommended)".
3. Haptics: "AOSP 10's path (Recommended)": `View.performHapticFeedback` checks the view's flag,
   the global setting (unless `FLAG_IGNORE_GLOBAL_SETTING`) and `hasVibrator`, maps the constant to
   a predefined effect and plays it through the vibrator; it needs no VIBRATE permission.
4. Sensors: "Full iPhone set, honest Linux (Recommended)": iPhone: accelerometer, gyroscope,
   magnetic field, gravity, linear acceleration, rotation vector, game rotation vector,
   orientation, from one CoreMotion manager; no pressure or step counter. Linux: an IIO
   accelerometer only when the PC has one; the bearing-based orientation goes; the gtk
   accelerometer apps row becomes an expected fail on a PC without IIO.
5. API depth: "Full AOSP 10 surface (Recommended)": all registerListener overloads, unregister,
   flush, SensorEvent timestamp/accuracy, onAccuracyChanged, the rotation/orientation math;
   VibrationEffect one-shot, waveform, predefined, repeat, cancel, amplitude; static
   NetworkCallback with every callback, default callbacks with the first onAvailable, null network
   info when offline; normal permissions granted when the manifest declares them; vibrate without
   VIBRATE throws as on Android.
6. Info.plist key merge: "With its first user, M7c (Recommended)": no :=atl-port::M7a=: feature needs a key; the
   merge moves to location (:=atl-port::M7c=:) in the notes.

## Taxonomy: four slots

What these features are: an app reaches every manager through `Context.getSystemService`. Behind
that one door AOSP has four kinds (AOSP layering is general knowledge; the haptics path was read
at the tag below): hardware a service drives through a HAL; media pipelines; state or work the OS
keeps or runs for apps; other apps reached by intents (browser, viewer, chooser, DocumentsUI).
ATL replaces Android's system_server, HALs and system apps with the host platform. "os" named
none of this well: ATL emulates an OS, `android.os` is a package (Vibrator is `android.os.Vibrator`;
`dine-atl/src/api-impl/android/os/` has 51 files; `dine-atl/src/api-impl-jni/os/` exists), and one
slot with a backend per feature broke the slot rule of one backend per slot per build while no
build mixed backends.

| Slot | Rule | Items |
|---|---|---|
| `device` | the machine itself: what it senses, what it actuates, its links, its power; the same for every app | sensors, vibrator (+haptics), connectivity, location; later battery |
| `media` | sound and video pipelines sharing one audio session | audio output, microphone, playback, codecs, media session |
| `system` | what the OS keeps or runs on an app's behalf | state: clipboard, keystore, notifications, wallpaper; work: jobs, alarms, foreground services, downloads, push |
| `shell` | the host's other apps and its file-type registry | open links and files, share, file picker, MIME lookup (the registry that decides which app opens what) |

- Each slot has one meson option and the backends `desktop-linux`, `ios`, `none`.
- Runtime permissions have no slot: the grant table stays in shared Java (`PackageManager`); each
  feature's backend asks the host for its own access (location's in :=atl-port::M7c=:, then the microphone's).
- Wake locks: :=general-todo::ATL-184=: decides (the host's idle timer or `system`'s
  background time); not `device`.
- `desktop-linux` for `device` requires `ui=gtk` (glib main context, gio, gudev); for `system`
  and `media` it will require `host=gtk` (GApplication for notifications, its bus for MPRIS:
  `dine-atl/src/api-impl-jni/app/android_app_NotificationManager.c:29`). Downloads and jobs share
  one in-process source between `desktop-linux` and `none`.
- Unchanged owners: keep-screen-on and brightness stay in `host` (`dine-atl/src/slots/host.h:16,19`;
  window attributes in Android); toast stays in `ui` (it draws).
- `media_` as a C prefix meets NDK's `media_status_t` (`dine-atl/src/libandroid/media.c`, 22 hits):
  the media item picks its prefix.
- Only `device` is built in :=atl-port::M7a=:; the other slots get headers when their items extract them ("How
  the interface grows", `notes/atl-port.md`).

## Architecture of the `device` slot

### Interface: `dine-atl/src/slots/device.h`

Process-wide downcalls: no app handle, since the answers are the same for every app. Header style
as `dine-atl/src/slots/host.h`: guard `SLOTS_DEVICE_H`, a one-line banner, a comment per function
with its thread rule, tab indent, about 100 columns (`dine-atl/doc/CodeStyle.md`). The vibrator part
is AOSP's vibrator HAL (`IVibrator`: on, off, amplitude, perform), so waveform timing and effect
fallback live in shared code, as in AOSP's VibratorService. Starting shape (a task may refine names
or fields; its result file's "Interfaces" records each difference and why):

```c
struct device_sensor {
	int type;                // Sensor.TYPE_*
	const char *name, *vendor;
	int version;
	float max_range, resolution, power_ma;
	int min_delay_us, max_delay_us;
};
/* The machine's sensors, fixed for the process. Any thread. */
int device_sensors_list(const struct device_sensor **sensors);
/* Starts the sensor, or changes its period; events come through atl_upcall_sensor_event. */
void device_sensors_start(int index, int period_us);
void device_sensors_stop(int index);

bool device_vibrator_present(void);
bool device_vibrator_amplitude_control(void);
void device_vibrator_on(int ms);
void device_vibrator_off(void);
void device_vibrator_set_amplitude(int amplitude); // 1..255
/* A predefined effect (VibrationEffect.EFFECT_*, EFFECT_STRENGTH_*): its length in ms, or -1 when
 * the machine has none, and the caller falls back to a waveform. */
int device_vibrator_perform(int effect, int strength);

struct device_network {
	bool connected, validated, metered, restricted; // restricted: data saver / Low Data Mode
	unsigned transports;   // a bit per NetworkCapabilities.TRANSPORT_*
	char interface[16];    // "" when the host doesn't say
	uint32_t id;           // changes when the default network is replaced
};
/* May wait for the backend's first answer (ios: up to 2 s after the first call). Never on UIKit's
 * thread. */
void device_connectivity_get(struct device_network *out);
```

Upcalls, declared in `dine-atl/src/shared/upcall.h` ("What backends call in shared code"), any
thread, no JNI in backends:
- `void atl_upcall_sensor_event(int index, int64_t timestamp_ns, int accuracy, const float *values, int n)`
- `void atl_upcall_network_changed(void)`

Timestamps: one shared `int64_t atl_elapsed_ns(void)` on the clock `SystemClock.elapsedRealtimeNanos`
uses (`dine-atl/src/api-impl-jni/android_os_SystemClock.c:7-13`: `CLOCK_BOOTTIME` on Linux,
`CLOCK_MONOTONIC` on Darwin), so no backend copies that choice.

### Shared code: Android's system_server role

All in `dine-atl/src/shared/`, in the `atl_shared` library (no GTK, no glib: `dine-atl/meson.build:80`).
- **Delivery thread** (`device_delivery.c`): one pthread attached to the VM as a daemon with no
  app group (a thread attached without a group belongs to no app:
  `notes/multi-app-support/todo.md:193-196`), started on first use, woken by a condvar. It is the
  only place device events touch JNI. For a queue with new events and no drain pending it sends
  one drain `Message` to the queue's `Handler`: the listener's Handler looper, else the app's main
  looper, as AOSP delivers sensor events (`SystemSensorManager.java:173` at the tag). Backend
  threads (CoreMotion's queue, glib's main context, NW's queue) only fill C buffers and signal it.
  Global refs are freed on it. Rejected first design: posting each event with `loop_main_post` to
  the main thread (a Handler on a worker looper would wait on a busy main thread, and one post per
  event grows without bound).
- **Sensor service** (`sensor_service.c`, pure C, no JNI, unit-tested): per-app queues (app, the
  Java queue, its sensors and periods); a bounded ring per queue and sensor that drops the oldest
  event (AOSP's BitTube drops too; pick a capacity and say why in a comment); one hardware stream
  per sensor at the minimum period over every queue of every app (AOSP: events may come faster
  than asked); stop at the last unregister; restart when the minimum changes; drop an app's queues
  at its end. At most one drain pending per queue.
- **Vibrator service** (`vibrator_service.c`, pure C, unit-tested): the one hardware timeline. It
  plays a waveform (timings, amplitudes, repeat index) on its own pthread, not attached to the VM,
  through `device_vibrator_on/off/set_amplitude`, with AOSP's `VibrateThread` semantics (port from
  `services/core/java/com/android/server/VibratorService.java`); the last vibration wins; cancel
  by token; an ending app's vibration stops. Rejected first design: one Java VibratorService per VM
  (its thread and receiver would join the first app's thread group, and freezing that app in :=multi-app::MA4=:
  would stop vibration for all).
- **Connectivity service** (`connectivity_service.c`): the apps with callbacks or receivers; on
  `atl_upcall_network_changed` the delivery thread tells each such app's `ConnectivityManager`,
  which re-reads `device_connectivity_get`, diffs per callback and posts to the callback's Handler
  (default: a per-app `ConnectivityThread`, as AOSP's per-process singleton), and sends
  `CONNECTIVITY_ACTION` to registered receivers.
- **App end**: `atl_app_end` (`dine-atl/src/shared/app.c:102-106`, today: `running = false` and
  `host_app_end`) also ends the app's sensor queues, its vibration and its network registrations.
  Every app end passes there (`ui_window_close` in `dine-atl/src/backends/ui/records/ui.c:397-400`,
  `ATLLoadedApp.end()`).
- **Test hooks** (`ATL_TEST_HOOKS` only, in shared code in front of the backend, beside
  `dine-atl/src/shared/test_hooks.c`): append a fake sensor to the list, inject
  `atl_upcall_sensor_event`, override the network state and inject `atl_upcall_network_changed`.
  Java reaches them through `ATLTestHooks` natives (`dine-atl/src/shared/android_atl_ATLTestHooks.c`).
- **JNI glue**, one file per Java class, as `dine-atl/src/shared/android_app_Dialog.c`:
  `android_hardware_SystemSensorManager.c`, `android_os_SystemVibrator.c`,
  `android_net_ConnectivityManager.c`.

### Java: AOSP ports

Tag `android-security-10.0.0_r75` (ART's), fetched with
`curl -s "https://android.googlesource.com/platform/frameworks/base/+/refs/tags/android-security-10.0.0_r75/<path>?format=TEXT" | base64 -d`
(`dine-atl/doc/AOSP.md:18`). Each port gets an AOSP.md row in its format (`| File | AOSP file |
Ported |`, the header rules at `dine-atl/doc/AOSP.md:1-22`); `hardware/Sensor.java` is an AOSP copy
with no row today and gets one. Binder calls of the app-side classes become calls into the shared
services.
- **Sensors**: `SensorManager` (abstract; every public method of AOSP's `api/current.txt`; the
  static math: `getRotationMatrix`, `getInclination`, `remapCoordinateSystem`, `getOrientation`,
  `getAltitude`, `getAngleChange`, `getRotationMatrixFromVector`, `getQuaternionFromVector`); a
  `SystemSensorManager` whose queues drain the shared ring; `Sensor` (fields from the backend's
  list; reporting modes as AOSP); `SensorEvent` (values, sensor, accuracy, timestamp);
  `SensorEventListener` (+ `onAccuracyChanged`), `SensorEventListener2`, `SensorEventCallback`;
  the deprecated `SensorListener` API through `LegacySensorManager`, whose
  `IWindowManager.watchRotation` becomes the display rotation ATL already tracks, read at dispatch.
  Trigger, dynamic-sensor and direct-channel APIs answer as a device with none of them.
  `onAccuracyChanged` fires when a sensor's accuracy changes, as AOSP. Delay constants become
  periods as AOSP (`SENSOR_DELAY_NORMAL` = 200000 µs, `UI` = 66667, `GAME` = 20000, `FASTEST` = 0).
- **Vibrator**: `Vibrator` (abstract), `SystemVibrator` (one per app: validation, the VIBRATE
  check against the app's package, the settings check, a Prebaked effect through
  `device_vibrator_perform` or its fallback waveform from framework-res's
  `config_virtualKeyVibePattern`, `config_longPressVibePattern`, `config_clockTickVibePattern`;
  double click hardcoded, as AOSP), `VibrationEffect` (OneShot, Waveform, Prebaked, validation,
  `DEFAULT_AMPLITUDE`), `HapticFeedbackConstants`, `View.performHapticFeedback`,
  `isHapticFeedbackEnabled`, `setHapticFeedbackEnabled`, the long-press haptic in
  `performLongClickInternal`, PhoneWindowManager's constant-to-effect mapping
  (`PhoneWindowManager.java:5297-5367` at the tag) running without VIBRATE as AOSP (it clears the
  caller's identity), `Settings.System.HAPTIC_FEEDBACK_ENABLED` answering 1 (AOSP's
  `def_haptic_feedback`). AOSP's intensity settings: defaults only, so no scaling.
- **Connectivity**: `ConnectivityManager` with a static `NetworkCallback` (the composite
  onAvailable calling onAvailable, onNetworkSuspended unless NOT_SUSPENDED, onCapabilitiesChanged,
  onLinkPropertiesChanged with a `LinkProperties` holding the interface name, onBlockedStatusChanged;
  onLosing, onLost, onUnavailable), `NetworkRequest` with a static `Builder`,
  `registerNetworkCallback`, `registerDefaultNetworkCallback`, `requestNetwork` (with a timeout:
  onUnavailable), `unregisterNetworkCallback`, `getActiveNetwork`, `getActiveNetworkInfo` and
  `getNetworkInfo` (null offline), `getAllNetworks`, `getNetworkCapabilities`,
  `getLinkProperties`, `isActiveNetworkMetered`, `getRestrictBackgroundStatus` (from
  `restricted`), `CONNECTIVITY_ACTION`. AOSP's register rules: a second register of the same
  callback logs `NetworkCallback was already registered` and registers again
  (`sendRequestForNetwork`, ConnectivityManager.java ~3541); an unregister of a callback never
  registered throws IllegalArgumentException (`:4009`); a second unregister logs and returns.
  `NetworkCapabilities` of a plain network as ConnectivityService builds them (INTERNET,
  NOT_RESTRICTED, TRUSTED, NOT_VPN, NOT_ROAMING, NOT_CONGESTED, NOT_SUSPENDED, VALIDATED when
  validated, NOT_METERED when unmetered; port the exact set). `NetworkInfo` fields as AOSP.
- **One manager per app**: stored on the app's `ATLLoadedApp` (the context's `process_app`), from
  both `ContextImpl.getSystemService(String)` and `getSystemService(Class)`. Today the former
  makes `new SensorManager(this)` and `new ConnectivityManager()` per call and keeps the vibrator in
  the static `Context.vibrator` (`dine-atl/src/api-impl/android/app/ContextImpl.java:167-182`,
  `dine-atl/src/api-impl/android/content/Context.java:93`, process-global across apps); the latter
  falls back to `serviceClass.getConstructors()[0].newInstance()` (`ContextImpl.java:~260`), which an
  abstract `Vibrator` breaks and androidx's `ContextCompat.getSystemService` reaches. The static
  `Context.vibrator` goes.
- **Permissions**: `PackageManager.checkPermission` (`dine-atl/src/api-impl/android/content/pm/PackageManager.java:1858-1898`)
  grants a permission whose base protection level is `normal` iff the package requests it
  (`requestedPermissions`, `PackageParser.java:438-443`). The normal set is AOSP's
  (`core/res/AndroidManifest.xml` at the tag; base level = the first token of `protectionLevel`,
  so `normal|instant` is normal), a table generated once and checked in, its command in
  `dine-atl/doc/AOSP.md`; ATL's framework-res has 300 of AOSP's 534 permissions and misses 25
  normal ones (e.g. FOREGROUND_SERVICE, USE_BIOMETRIC), so it can't be the source. Plus `normal`
  permissions the apps declare themselves. Today's hardcoded ACCESS_NETWORK_STATE grant goes.
  VIBRATE is enforced in `SystemVibrator` (`SecurityException`, AOSP's text from
  `VibratorService.java:556-558`); ACCESS_NETWORK_STATE in ConnectivityManager reads (AOSP's
  `enforceAccessPermission` text). Dangerous permissions (location, microphone, storage) stay as
  today; they are :=atl-port::M7c=:'s.

### Backends: `dine-atl/src/backends/device/<backend>/`

- **`desktop-linux`** (meson requires `ui=gtk`), today's code moved, `static_library('atl_device_desktop_linux')`:
  - `sensors.c` from `dine-atl/src/api-impl-jni/sensors/android_hardware_SensorManager.c`: the
    IIO accelerometer only when present (`/sys/bus/iio/devices/*` with `in_accel_{x,y,z}_raw`,
    `in_accel_scale`, `in_mount_matrix`), its name from the device's sysfs `name`; the period in
    µs (today the Java's microseconds reach `g_timeout_add` as ms; minimum 10 ms kept); the leaked
    `g_file_get_contents` strings and the NULL `atof` on a failed read fixed; the timer removed on
    stop; values negated and mount-matrix transformed as today; stamps from `atl_elapsed_ns()`.
    The unused `#include <libportal/portal.h>` goes.
  - `vibrator.c` from `dine-atl/src/api-impl-jni/android_os_Vibrator.c`: gudev finds the
    `FEEDBACKD_TYPE=vibra` input device, evdev FF plays (FF_GAIN 80 %, periodic sine) as today,
    under a mutex (its static effect is not thread-safe today, `:76`); no amplitude control;
    `perform` returns -1. Its wrong include of `android_hardware_SensorManager.h` (`:9`) goes.
  - `connectivity.c` from `dine-atl/src/api-impl-jni/net/android_net_ConnectivityManager.c`:
    GNetworkMonitor; `connected` = network available, `validated` = `G_NETWORK_CONNECTIVITY_FULL`,
    `metered` as today, `restricted` false, transport WIFI (today's answer), interface "";
    `network-changed` -> the upcall.
- **`none`** (any build): no sensors; no vibrator; a connected, validated, unmetered WIFI network
  with a fixed id. Every call logs `device: none <feature> <call>` once per process (one helper;
  no log-once helper exists in the tree today).
- **`ios`** (meson requires an Apple target and `ui=uikit`, the only build with ObjC enabled,
  `dine-atl/meson.build:47-54`): `.m` files with ARC; each entry point on a non-UIKit thread wraps
  itself in `@autoreleasepool` (Android threads have none; `dine-atl/src/backends/ui/uikit/view.m:890`).
  - `sensors.m`: one `CMMotionManager` (Apple: one per app), a serial `NSOperationQueue`. The raw
    accelerometer stream for TYPE_ACCELEROMETER; one device-motion stream for gyroscope
    (bias-corrected rotation rate), magnetic field (calibrated), gravity, linear acceleration
    (user acceleration), rotation vector, game rotation vector, orientation. Frame rule: the
    device-motion frame is `xMagneticNorthZVertical` while any of rotation vector, orientation or
    magnetic field is active, else `xArbitraryCorrectedZVertical`; game rotation vector comes from
    whichever runs; the interval is the minimum over the active derived sensors. Conversions to
    Android: g to m/s² (× 9.80665) with the sign flip for accelerometer, gravity and linear
    acceleration (CoreMotion reports +g where Android reports the reaction; unverified, the
    numeric phone row decides); rad/s; µT; the attitude quaternion from CoreMotion's north-west-up
    frame to Android's east-north-up; orientation (azimuth, pitch, roll in degrees) from the
    rotation matrix as `SensorManager.getOrientation`. Stamps: CoreMotion's (seconds since boot,
    believed to exclude sleep; unverified) moved onto `atl_elapsed_ns()` by the offset at receipt.
  - `vibrator.m`: Core Haptics (`CHHapticEngine`, not main-actor): a continuous event with a
    dynamic intensity parameter gives on/off/amplitude from any thread; amplitude control true;
    the engine restarts from its `stoppedHandler` and `resetHandler` (it stops on background and
    interruptions). `perform` maps effects to `UIImpactFeedbackGenerator` (light, medium, heavy by
    strength), `UISelectionFeedbackGenerator` (ticks), `UINotificationFeedbackGenerator` (double
    click), by `dispatch_async` to the main queue (`NS_SWIFT_UI_ACTOR`,
    `UIFeedbackGenerator.h:15`); never `dispatch_sync` (UIKit's thread never waits for an Android
    one, and this runs on the vibrator service's thread). Min-iOS trap: `+feedbackGeneratorWithStyle:forView:`
    is iOS 17.5 (`UIImpactFeedbackGenerator.h:28`) and `DINE_IOS_MIN` is 17.4; `-initWithStyle:` is
    deprecated (`:38`): guard with `@available` or use the deprecated init with a reason.
    `device_vibrator_present` from `CHHapticEngine.capabilitiesForHardware.supportsHaptics`.
  - `connectivity.m`: `nw_path_monitor_create` (iOS 12) on its own serial queue, started on first
    use; a mirror under a lock; the first `device_connectivity_get` waits on a semaphore for the
    first path, up to 2 s, then answers disconnected. `connected` and `validated` from
    `nw_path_get_status == nw_path_status_satisfied`, `metered` from `nw_path_is_expensive`,
    `restricted` from `nw_path_is_constrained`, transports and interface from
    `nw_path_enumerate_interfaces` (`nw_interface_type_wifi/cellular/wired`); the id changes when
    the first interface changes. The path handler calls the upcall.
  - Frameworks: `link framework "CoreMotion"`, `link framework "CoreHaptics"`,
    `link framework "Network"` in `apps/Dine/Sources/CArtBridge/module.modulemap:40-46` (the only
    place Dine links system frameworks; ATL's archives carry no autolink).
- iPhone sensors left out, each with its owner: pressure, step counter and detector, significant
  motion (need the motion-usage prompt: they join location's Info.plist merge in :=atl-port::M7c=:; whether
  CMAltimeter needs it is unverified); uncalibrated accelerometer, gyroscope and magnetic field
  (raw streams, no prompt; a new `notes/general-todo.md` code); proximity (enabling it blanks the
  screen on iOS; a code); light, temperature, humidity (no iOS API: answered absent, noted).

### Tests

- **Interpreter APK `device`** (`dine-atl/tests/interpreter/apks/device/`, package
  `dev.dine.device`, label `device`, manifest as `apks/looper/AndroidManifest.xml` with minSdk and
  targetSdk 27, plus `uses-permission` VIBRATE and ACCESS_NETWORK_STATE; one `MainActivity` that
  finishes at the end). Sections in order: sensors, vibrator, connectivity. Each line
  `Log.i("device", "device: <feature> <step> <result>")`; the last line is `device done` (the
  `looper` APK's style: `looper done`). The `none` backend's own line starts `device: none `; no
  APK step is named `none`.
- **Rows** (`dine-atl/tests/interpreter/device.py`; rows `device:<name>`):
  - `device:main`, targets headless and gtk: headless grades every `none` answer exactly with
    `only("headless", …)`; gtk grades start, no fault and `device done` (its answers depend on
    the machine: IIO, vibra device, network).
  - `device:main-ios`, target ios, ending on `nav: container dismissed exit` like
    `looper:main-ios`: the sensor list; accelerometer events; |gravity| = 9.81 ± 0.5 m/s²; the
    rotation-vector quaternion norm 1 ± 0.01; accelerometer ≈ gravity + linear acceleration per
    axis within 1 m/s² (catches a sign or frame mistake in any phone pose); two derived sensors
    at once; unregister stops events within 500 ms; `hasVibrator` true; an attached view's
    `performHapticFeedback(VIRTUAL_KEY, FLAG_IGNORE_GLOBAL_SETTING)` returns true; the network
    connected with the first `onAvailable`. Numeric bounds go through `check(fn)`.
- **Framework suites** (`dine-atl/tests/framework/<suite>/`, JUnit 3 APKs run in-VM on headless,
  `--gtk`, and `--one-vm` for several apps in one VM; `dine-atl/tests/framework/README.md`): a
  `device` suite (declares VIBRATE and ACCESS_NETWORK_STATE) and a `device-noperm` suite
  (declares neither). Cases: the static math against values computed from AOSP's code;
  `VibrationEffect` validation; the haptic constant mapping; `getSystemService(X.class)` and
  `getSystemService(String)` give the same per-app manager for the three; `checkPermission`
  for a requested and an unrequested normal permission; `vibrate` without VIBRATE throws;
  haptics on an attached view without VIBRATE works; a ConnectivityManager read without
  ACCESS_NETWORK_STATE throws; through the test hooks: two sensors on one listener, unregister
  of one, a Handler on a worker looper gets its events on that looper, an accuracy change calls
  `onAccuracyChanged`, ring overflow drops the oldest; onLost / onAvailable /
  onCapabilitiesChanged / onBlockedStatusChanged sequences, a callback with a Handler,
  `CONNECTIVITY_ACTION`, double register and unknown unregister as AOSP. Under `--one-vm`,
  two apps registered for one sensor both get its events (the fan-out).
  `TouchTest#testHapticFeedbackWithoutAVibrator`
  (`dine-atl/tests/framework/input/src/dev/dine/framework/input/TouchTest.java:295-309`) stays:
  its view is unattached, so AOSP's path returns false before the vibrator.
- **Native tests** (meson `test()` in `dine-atl/meson.build`, both Linux builds, graded by
  `tools/dine test native` against `dine-atl/tests/native/expectations/`; pattern:
  `dine-atl/tests/loop/loop_test.c` compiles the backend source in, stubs what it calls, counts
  `check()` failures, `alarm(30)`, exit code): `device-none` (every answer, the log once),
  `device-sensors` (`sensor_service.c` with a fake backend: minimum period over queues and apps,
  restart on a rate change, stop at the last unregister, app-end cleanup, ring drop-oldest, a
  failed post frees), `device-vibrator` (`vibrator_service.c`: waveform timing, repeat, last
  wins, cancel by token, app end stops).

## Rules every task follows

- `/static/projects/mine/dine/CLAUDE.md` in full, in particular:
  - Never build the two Linux ATL builds at once (`tools/dine linux build atl`, then
    `tools/dine linux build atl-headless`; both write `src/api-impl-jni/generated_headers`).
    `tools/dine ios build-atl` needs the Linux build first (it compiles no Java; JNI headers come
    from the Linux build).
  - Both forks keep building and passing on Linux; `tools/dine test runtime` shows no regressions;
    the milestone row `tools/dine test apps --gtk -f '^gd$'` passes.
  - Phone and Linux-build debugging only through the `dine-peek` (fully specified reads) and
    `dine-debugger` (diagnosis) agents, never raw lldb/pymobiledevice3 with sleeps. Reinstall the
    app (`tools/dine ios run`) before phone runs.
  - After a fix makes tests pass or after adding tests: rerun with `--update-expectations`; it
    writes nothing while a regression stands.
  - No commits in the forks without asking; the orchestrator commits per the user's answer.
  - New tools come through pacman, paru, then `uv add --group tools`; none is expected here.
- `notes/atl-port.md` "Backend slots", "Interface rules", "How the interface grows", "Shared C
  without glib": backends contain no JNI; shared JNI glue converts Java arguments and calls the
  slot; one backend per slot per build, bound at link time; the shared library includes no GTK,
  and no glib outside the desktop build (a stray glib include fails `atl-headless` and iOS).
- Posted code runs in the Android thread's base JNI frame, which never pops: free local refs
  (`dine-atl/src/shared/input.c:15-16`). In ported upstream or AOSP code that describes an exception
  and goes on, call `exit_on_exception`, not `clear_app_exception` (`notes/decisions.md`).
- `dine-atl/meson.build` headless links with `-Wl,--no-undefined` (`:363-368`): a missing slot
  function fails there, not at run time; the desktop build resolves at run time.
- A test or check counts only after a run where it fails without its change (mutate the guarded
  line, run, see it fail, restore). Name that run in the result file.
- Comments state only what the code can't show (`~/.claude/rules/comments.md`); sweep every
  touched file before finishing.
- No shims or fallbacks for replaced code (`~/.claude/rules/design.md`): the legacy natives and the
  `src/shared/android_os_Vibrator.c` stub are removed once their replacement is proven, in the
  same task. A renamed thing: grep its readers in both repos (code, notes, docs, tests, tools) and
  update each.

## Facts from the code (checked 2026-11-30)

- Slot options today: `dine-atl/meson_options.txt:5-12` (`host`, `loop`, `ui`, `gfx` combos,
  `test_hooks` at `:14`); combination `error()`s at `dine-atl/meson.build:35-46`; `desktop = ui ==
  'gtk'` (`:34`); `apple` (`:13`); ObjC and `-fobjc-arc` only for `ui=uikit` (`:47-54`);
  `-DATL_TEST_HOOKS` for `['c','objc']` only under uikit (`:58`); backends are static libraries
  appended to `backend_libs` (`:283-349`); the embedded host links them `link_whole`
  (`:351-361`); gtk and cli build `translation_layer_main` as a shared library (`:362-379`).
- Build scripts: gtk configures with meson defaults (`tools/libexec/build-linux-stack.sh:70`);
  headless with `-Dhost=cli -Dloop=poll -Dui=headless -Dgfx=record`
  (`build-linux-stack.sh:47-48`), and options apply only when `build.ninja` is missing
  (`:32-35,45-48`), so an existing headless dir would take a new option's default (reproduced by
  the reviewer with meson 1.12.1: the default `desktop-linux` would then fail the rule; `meson
  configure -D…` on the dir works). iOS: `tools/libexec/build-ios-atl.sh:53-54` passes
  `-Dhost=embedded -Dloop=cfrunloop -Dui=uikit -Dgfx=coregraphics -Dtest_hooks=$hooks` and
  reconfigures existing dirs (`:55-65`). `docs/first-run.md:326-327` lists the slot options.
- The legacy natives: `dine-atl/meson.build:216-271` (gtk-only list): `android_os_Vibrator.c`
  (`:222`), `net/android_net_ConnectivityManager.c` (`:248`),
  `sensors/android_hardware_SensorManager.c` (`:252`); legacy deps include `gudev-1.0` (`:276`).
  Non-desktop builds take the no-op `src/shared/android_os_Vibrator.c` (`meson.build:139`). On
  headless and iOS, the sensor and connectivity natives throw `UnsatisfiedLinkError` today.
- Java at :=atl-port::M7a=:'s start (`dine-atl/src/api-impl/android/`): `hardware/SensorManager.java` (60 lines;
  `getDefaultSensor` always returns `new Sensor(type)`; the 4-argument `registerListener` returns
  true and never calls back; the 3-argument one serves TYPE_ORIENTATION from
  `LocationManager.requestLocationUpdates`'s bearing (1 value, off unless
  `ATL_UGLY_ENABLE_LOCATION`) and TYPE_ACCELEROMETER through the native; `unregisterListener` is a
  print stub); `hardware/Sensor.java` (AOSP copy, fields unset); `hardware/SensorEvent.java`
  (values, sensor; no accuracy or timestamp); `hardware/SensorEventListener.java` (no
  `onAccuracyChanged`); `os/Vibrator.java` (concrete, `hasVibrator` true, a Java thread for
  patterns, no `vibrate(VibrationEffect)`); `os/VibrationEffect.java` (empty objects);
  `net/ConnectivityManager.java` (`NetworkCallback` and `NetworkRequest.Builder` are non-static
  inner classes: compose_demo and unity hit `NoSuchMethodError` on `<init>()V`; register and
  unregister of default callbacks are no-ops; `getActiveNetworkInfo` never null);
  `net/NetworkInfo.java` (`isAvailable` false, type 1 when connected);
  `view/View.java:2203-2212` (`performHapticFeedback` = `vibrate(10)`, returns true),
  `View.java:3271` (`setHapticFeedbackEnabled` empty), `View.java:404`
  (`HAPTIC_FEEDBACK_ENABLED` flag), `View.java:2354` (stale comment "the vibrator is gtk-only");
  `provider/Settings.java` `getIntOrNull` answers null for unknown keys.
- `handle_cache.sensor_event` (`dine-atl/src/api-impl-jni/handle_cache.c:45-46`,
  `handle_cache.h:47`) binds `SensorEvent.<init>([FLandroid/hardware/Sensor;)V` for every build;
  its only user is the legacy sensor native.
- `atl_app_of(env, context)` and `atl_app_current()` (`dine-atl/src/shared/app.h`) give a native
  its app; `ATLLoadedApp` (`dine-atl/src/api-impl/android/atl/ATLLoadedApp.java:42`) holds per-app
  Java state (precedent: `location_listeners`, `:76`).
- `loop_main_post` (`dine-atl/src/slots/loop.h:25-27`): any thread; false, and fn never runs, for a
  NULL loop and after `loop_main_quit`; the glib backend ignores the loop argument (one main loop
  per process) and has no quit.
- Calls from real APKs (dexdump, `third_party/apks`, `third_party/atl_test_apks`): Gravity Defied
  `getActiveNetworkInfo`, `isConnectedOrConnecting`, `performHapticFeedback(1, 2)` (VIRTUAL_KEY,
  FLAG_IGNORE_GLOBAL_SETTING); multitouch `getSystemService("vibrator")`, `vibrate(25)` with no
  `hasVibrator` check; accelerometerdemo Kotlin `checkExpressionValueIsNotNull(getDefaultSensor(1))`
  then the 3-argument `registerListener(…, 3)`, reads `values[0..2]`; the SDL2 sample: the
  4-argument `registerListener` with a Handler, `unregisterListener(l, s)`, `hasVibrator`,
  `cancel`, `VibrationEffect.createOneShot`; unity: `registerDefaultNetworkCallback`,
  `hasTransport`, `onCapabilitiesChanged`, `onUnavailable`; compose_demo: `NetworkCallback()`,
  `NetworkRequest.Builder()`; androidx in accelerometerdemo, flower_finder and oculus:
  `getRestrictBackgroundStatus`. Permissions: multitouch and sdl2 declare VIBRATE; Gravity Defied
  declares ACCESS_NETWORK_STATE (not VIBRATE: its haptics take the exempt path); compose_demo
  declares neither.
- Apps suite (`tests/android-compat/apps/apps.toml`): rows `gd`, `adaptive-icon`, `flower-finder`,
  `multitouch`, `accelerometer`; `expectations/linux-x86_64-headless.json` and
  `ios-arm64-uikit.json` list `accelerometer` as fail (reason: the native, M7 sensors); the gtk
  file is `{}`.
- Interpreter suite: modules are `dine-atl/tests/interpreter/*.py` with `SCENARIOS`, rows
  `<module>:<name>` (`tests/harness/interpreter.py:44-58`); a template is
  `dine-atl/tests/interpreter/looper.py`; targets default to headless
  (`tests/harness/scenario.py:443-451`); a fault line (`UnsatisfiedLinkError`, `^\tat `, …) fails a
  row (`scenario.py:21-22`); ios rows need a `wait` after each `back`/`minimize`/`restore`/`start`
  (`tests/harness/test_interpreter.py:871-889`, run by `tools/dine test unit`); expectations are
  `dine-atl/tests/interpreter/expectations/{linux-x86_64-headless,linux-x86_64-gtk,ios-arm64-uikit}.{json,tests.txt}`.
  Test APKs build with `tests/harness/apk.py` against ATL's `hax.jar` and libcore (no android.jar);
  headless and gtk need no list; the phone needs the name in
  `tools/libexec/build-ios-dev.sh:29` (`for name in looper dialog nav views widgets windows`) and
  an AtlView tile (`apps/Dine/Sources/Dine/Dev/AtlView.swift:14-54`, `tile(_:activity:)` at
  `:61-67`; 36 tiles fit the iPhone 13 screen, :=general-todo::TOOL-15=:: a 37th may land off screen; rows use the
  dev control, not tiles).
- iOS SDK (`$DINE_IOS_SDK`, iPhoneOS 27.0; `DINE_IOS_MIN=17.4`, `env.sh:25`): CoreMotion,
  CoreHaptics, Network (`path_monitor.h`), UIKit feedback headers present; `CMMotionManager` has no
  authorization API (the classes that do: `CMMotionActivityManager`, `CMPedometer`, `CMAltimeter`,
  `CMSensorRecorder`, `CMHeadphoneMotionManager`); no :=atl-port::M7a=: framework needs an Info.plist key.
- Upstream ATL (GitLab API, no fetch, 2026-11-30): since our merge base `d658957d` the :=atl-port::M7a=: files
  got only `4704f93e` (Export annotations) and `b17fe9a5` (generated upcall wrappers), refactors;
  nothing to port. `notes/decisions.md:156-158` (port upstream Vibrator edits into the gtk file)
  goes stale with this stage.

## Unverified (the task that meets one checks it and records the answer)

- CoreMotion's timestamp clock (excludes sleep?) and its acceleration sign against Android's
  (:=M7a::T3=:, the numeric ios row).
- Gyroscope and magnetic-field axes and signs against Android's; the reference-frame conversion
  of the rotation vector (:=M7a::T3=:, ios row with the phone flat and turned).
- Whether `UIFeedbackGenerator` and Core Haptics follow iOS's System Haptics switch (:=M7a::T6=:, by hand).
- `CHHapticEngine` behaviour on background and the restart (:=M7a::T6=:).
- AOSP details named above beyond the ones quoted with a line: each port reads the file at the
  tag first.
- Whether ATL's Java can read `com.android.internal.R.array.config_*VibePattern` (:=M7a::T4=:).
- Whether ATL's broadcasts support sticky intents for `CONNECTIVITY_ACTION` (:=M7a::T5=:; if not: send to
  registered receivers on change, a code for the sticky part).
- Whether `PackageParser` keeps an app's own `<permission>` declarations with their levels (:=M7a::T4=:).
- Whether CMAltimeter needs the motion-usage prompt (owner: :=atl-port::M7c=:).

## Rejected (and why)

- One `os` slot with per-feature options: see "Taxonomy".
- Other taxonomies: owner slots (ui/host/fs absorb items: reopens fs's decided picker, `none`
  spread over four slots); Wine's driver model (ui grows features that draw nothing); two slots by
  scope (AVFoundation beside CoreMotion; state beside handoff); Android-package slots (8 options,
  GTK-bound and stateless items mixed); slots by Linux link dependency (a Linux-centric cut).
- Slot shapes: iOS backends in Dine's Swift (two-repo change per feature, no standalone iOS
  link); generic query/stream/act verbs (untyped, a dispatch table by another name); a generated
  manifest for `none` (generator upkeep); weak-symbol `none` (silent fallback hides a missing
  backend); Java polling a mirror (misses samples, CPU per app).
- Event fan-out by `loop_main_post` and a Java VibratorService per VM: see "Shared code".
- A separate haptics call, `vibrate(10)` kept, accelerometer only, natives-only depth, the
  Info.plist merge now: declined by the user.

## Tasks

Order: :=M7a::T1=:, :=M7a::T2=:, :=M7a::T3=:, :=M7a::T4=:, :=M7a::T5=:, :=M7a::T6=:, :=M7a::T7=:, one at a time (:=M7a::T2=: to :=M7a::T5=: share `meson.build`, `upcall.h`,
`device.h`, the delivery thread, the test APK and its rows). Every task that builds holds the
Linux build slot; :=M7a::T6=: also holds the phone. Each task ends with both Linux builds green and its
checks run; each starts by rereading the result files of the tasks before it ("Notes for later
tasks", "Interfaces").

### T1: Notes: the taxonomy and the rename

Repos: superproject only (notes). No build.
1. `notes/os-features.md` -> `notes/platform-features.md`. Rewrite its intro around the four
   slots: the table and rules of "Taxonomy" above, per-slot sections holding today's items :=platform-features::2=: to :=platform-features::21=:
   (renumber or keep numbers; keep every item's content), item :=platform-features::1=: becomes "the `device` slot
   base" (slot, test APK `device`, runners), the Info.plist merge moved under location (:=atl-port::M7c=:) with
   the reason, the `none` log line as `<slot>: none <feature> <call>`, the Rules section reworded
   per slot (one option per slot; `desktop-linux` requires `ui=gtk` for `device`, `host=gtk` for
   `system` and `media`). Items :=platform-features::2=: to :=platform-features::4=: keep their "Today" and "Reach" text; their "as built" comes in
   :=M7a::T7=:.
2. `notes/atl-port.md`: stage table rows :=atl-port::M7=:, :=atl-port::M7a=: to :=atl-port::M7e=: (`:36-42`; :=atl-port::M7a=:: "`device` slot, sensors,
   vibrator, connectivity: `notes/M7-base.md`"); the slot table's `os` row (`:127`) becomes four
   rows; the build table's `os` column (`:129-133`) becomes `device` (gtk `desktop-linux`,
   headless `none`, iOS `ios`) with the planned slots named; the Java table's three `os` cells
   (`:239-242`: file picker and open links -> `shell`, location's provider name -> `device`);
   `:211` (GVariant intent helpers -> `shell`'s `desktop-linux`; their :=atl-port::M7b=: home:
   `notes/M7b-shell-system.md`) and `:217` (content-type lookup
   -> `shell`, the network monitor -> `device`); the :=atl-port::M7=: section (`:1793-1807`).
3. Every other reader of `os-features`, `` `os` `` (the slot), "os slot", "OS feature(s)": grep
   both repos excluding `out/`, `.git`, `third_party`; at writing 14 files: `notes/meta.md`,
   `notes/background-tasks.md`, `notes/general-todo.md`, `notes/bug-tracker.md`,
   `notes/new-test-suite.md` (its `os_features.py` mention -> `device.py`), `notes/decisions.md`
   (`:156-158`), `notes/filesystem/proposal.md` (`:140` "Picker (decided: the `os` slot)" and
   `:176` MIME -> `shell`), `notes/filesystem/findings.md`, `notes/service-management/proposal.md`
   (`:26`), `notes/multi-app-support/{todo,design,findings-hosting}.md`, `notes/atl-port.md`,
   `notes/os-features.md`. Use "platform features" as the umbrella term. Update link anchors
   (`os-features.md#…` -> `platform-features.md#…`).
4. `notes/steps.md`: :=atl-port::M7a=:'s line points at `notes/M7-base.md`.
Done when: the grep finds no reader of the old names (expected 0 hits outside this file), every
markdown link to the renamed file resolves (check anchors with a grep of each `#anchor` against
the headings), and the slot tables in `notes/atl-port.md` agree with "Taxonomy".

### T2: Base: build plumbing, slot skeleton, delivery, hooks, test APK

Repos: dine-atl, superproject (tools, modulemap, AtlView, docs). Holds the Linux build slot.
1. Baseline before any edit, with counts, recorded in the result file: `tools/dine test runtime`,
   `test framework` (+`--gtk`, `--one-vm`), `test interpreter` (+`--gtk`), `test native`
   (+`--gtk`), `test apps` (+`--gtk`), `test package`, `test unit`. Name pre-existing failures.
   Permission dump of every APK in `third_party/apks`, `third_party/atl_test_apks` and the test
   APKs (`aapt2 dump permissions`), crossed with dexdump callers of `Vibrator.vibrate` and
   ConnectivityManager reads; an app that calls without declaring goes to the orchestrator before
   :=M7a::T4=:'s enforcement.
2. `dine-atl/meson_options.txt`: `option('device', type: 'combo', choices: ['desktop-linux',
   'ios', 'none'], value: 'desktop-linux')` beside the others. `dine-atl/meson.build`: read the
   option with the others (`:28-31`); `error()`s in the style of `:35-46`: `desktop-linux` needs
   the desktop build (`ui=gtk`), `ios` needs an Apple target with `ui=uikit`; one
   `static_library('atl_device_<backend>')` appended to `backend_libs` (desktop-linux with
   `glib-2.0`, `gio-2.0`, `gudev-1.0`, `graphene` deps; ios plain ObjC).
3. `tools/libexec/build-linux-stack.sh`: headless passes `-Ddevice=none`; an existing build dir
   gets `meson configure` with its options every run (as `build-ios-atl.sh:55-65` does), for both
   ATL builds. `tools/libexec/build-ios-atl.sh:53-54`: `-Ddevice=ios`. `docs/first-run.md:326`:
   the new option.
4. `apps/Dine/Sources/CArtBridge/module.modulemap`: `link framework "CoreMotion"`,
   `"CoreHaptics"`, `"Network"`.
5. `dine-atl/src/slots/device.h` ("Interface"), the two upcalls in `upcall.h`,
   `atl_elapsed_ns()` (shared, next to SystemClock's clock choice; SystemClock uses it too),
   `device_delivery.c`, the test-hook layer and its `ATLTestHooks` natives, the `none` backend
   complete (`dine-atl/src/backends/device/none/{sensors,vibrator,connectivity}.c` + its log-once
   helper), and the `desktop-linux`/`ios` files only as far as the build needs (the feature tasks
   fill them). The legacy natives stay until each feature task proves its replacement.
6. Native test `device-none` (`dine-atl/tests/device/none_test.c`, `test('device-none', …)` for
   both Linux builds) and its rows in `dine-atl/tests/native/expectations/*.tests.txt`.
7. Test APK `device` logging only `device done` (sections come with :=M7a::T3=: to :=M7a::T5=:);
   `dine-atl/tests/interpreter/device.py` with `device:main` (headless, gtk) and
   `device:main-ios`; `tools/libexec/build-ios-dev.sh:29` gets `device`; AtlView tile
   `tile("device", activity: "dev/dine/device/MainActivity")`; `tests/README.md` and
   `dine-atl/tests/interpreter/README.md` APK lists if they list APKs.
8. `tools/dine ios build-atl` compiles (no phone needed).
Done when: both Linux builds and the iOS ATL build pass; `meson setup` with `-Ddevice=desktop-linux
-Dui=headless …` fails with the new message and the gtk configure passes (positive control); an
existing headless build dir reconfigures to `device=none`; `test native` (+`--gtk`) passes
`device-none` and fails it with the log-once flag removed; `device:main` passes on headless and
gtk; `test unit` passes (it loads the new module); the baseline set shows no regressions.

### T3: Sensors

Repos: dine-atl (+ superproject expectations if touched). Holds the Linux build slot.
1. Read the AOSP files first: `core/java/android/hardware/{SensorManager,SystemSensorManager,
   Sensor,SensorEvent,SensorEventListener,SensorEventListener2,SensorEventCallback,SensorListener,
   LegacySensorManager,TriggerEventListener,SensorAdditionalInfo}.java` and `api/current.txt`'s
   `android.hardware` sensor entries.
2. Java ports ("Java: Sensors"), per-app manager on `ATLLoadedApp` from both `getSystemService`s;
   the bearing route and `register_accelerometer_listener_native` go.
3. `sensor_service.c`, `android_hardware_SystemSensorManager.c`, the delivery path for sensor
   queues; native test `device-sensors`.
4. Backends: `desktop-linux/sensors.c` (moved, fixes listed in "Backends"), `none/sensors.c`,
   `ios/sensors.m` (frame rule, conversions, stamps).
5. APK section sensors: on headless the list is empty, `getDefaultSensor(TYPE_ACCELEROMETER)` null,
   `registerListener` with a null sensor returns false (AOSP), each logged; on iOS the steps the
   ios row grades ("Tests").
6. Framework suite `device`: the math cases and the hook-driven dispatch cases; `--one-vm` fan-out.
7. Remove `sensors/android_hardware_SensorManager.c` from the legacy list (`meson.build:252`) and
   `handle_cache.sensor_event` (`handle_cache.c:45-46`, `handle_cache.h:47`), after the gtk build
   runs the moved backend (on a PC without IIO: the list is empty and logs nothing alarming).
8. `tools/dine ios build-atl` compiles.
Done when: both Linux builds; `device-sensors` passes and fails on its mutations (max instead of
min period; the ring drops the newest); the framework cases pass and each fails on its mutation;
`device:main` passes on headless and gtk; no regressions against :=M7a::T2=:'s baseline except the apps
`accelerometer` rows, whose new reasons go to :=M7a::T6=:.

### T4: Vibrator, haptics, permissions

Repos: dine-atl. Holds the Linux build slot.
1. Read at the tag: `core/java/android/os/{Vibrator,SystemVibrator,VibrationEffect}.java`,
   `services/core/java/com/android/server/VibratorService.java`,
   `core/java/android/view/{View,HapticFeedbackConstants}.java` (performHapticFeedback,
   performLongClickInternal), `services/core/java/com/android/server/policy/PhoneWindowManager.java`
   (`performHapticFeedback`, `getVibrationEffect`), `core/res/res/values/config.xml` (the vibe
   patterns), `core/res/AndroidManifest.xml` (protection levels),
   `core/java/android/content/pm/PermissionInfo.java` (base-level mask).
2. Java ports ("Java: Vibrator"); `SystemVibrator` per app; the static `Context.vibrator` goes;
   `Settings.System.HAPTIC_FEEDBACK_ENABLED` answers 1.
3. `vibrator_service.c`, `android_os_SystemVibrator.c`; native test `device-vibrator`.
4. Backends: `desktop-linux/vibrator.c` (moved, mutex, include fixed), `none/vibrator.c`,
   `ios/vibrator.m`. Delete `src/shared/android_os_Vibrator.c` and its `meson.build:139` clause,
   then the legacy entry (`:222`); fix `View.java:2354`'s stale comment.
5. Permissions ("Java: Permissions"): the generated normal-permission table (its generator
   command in `dine-atl/doc/AOSP.md`), `checkPermission`, VIBRATE in `SystemVibrator`; the
   ACCESS_NETWORK_STATE enforcement lands with :=M7a::T5=:'s reads (put the shared check here).
6. APK section vibrator: headless `hasVibrator` false, `hasAmplitudeControl` false, a one-shot
   `vibrate` returns quietly, an attached view's `performHapticFeedback(VIRTUAL_KEY,
   FLAG_IGNORE_GLOBAL_SETTING)` false; iOS as "Tests".
7. Framework suites `device` and `device-noperm`: VibrationEffect validation, the haptic mapping,
   checkPermission, vibrate without VIBRATE throws, haptics without VIBRATE works, the manager
   identity cases.
8. `tools/dine ios build-atl` compiles.
Done when: both Linux builds; `device-vibrator` passes and fails on its mutation (first vibration
wins); the framework cases pass and fail on theirs (VIBRATE's level missing from the table;
haptics routed through the checked path); `TouchTest` unchanged; Gravity Defied's keypad haptic
runs without `SecurityException` on gtk (`tools/dine dbg` gtk target, tap the keypad, through
`dine-peek`); no regressions.

### T5: Connectivity

Repos: dine-atl. Holds the Linux build slot.
1. Read at the tag: `core/java/android/net/{ConnectivityManager,NetworkCapabilities,NetworkInfo,
   NetworkRequest,Network,LinkProperties,ConnectivityThread}.java` and ConnectivityService's
   capability building and `enforceAccessPermission`
   (`services/core/java/com/android/server/ConnectivityService.java`).
2. Java ports ("Java: Connectivity"); per-app manager; ACCESS_NETWORK_STATE enforcement.
3. `connectivity_service.c`, `android_net_ConnectivityManager.c`, the delivery path.
4. Backends: `desktop-linux/connectivity.c` (moved), `none/connectivity.c`, `ios/connectivity.m`.
   Remove the legacy entry (`meson.build:248`).
5. APK section connectivity: headless the active network, its capabilities, metered false,
   `getRestrictBackgroundStatus`, a default callback's first onAvailable sequence, unregister, the
   AOSP register rules; iOS as "Tests".
6. Framework hook-driven sequences and the permission case.
7. `tools/dine ios build-atl` compiles.
Done when: both Linux builds; the framework cases pass and fail on their mutations (a double
register that throws; onLost skipped on a disconnect); `device:main` passes on headless and gtk;
Gravity Defied's `Mods>` / `Download mods>` no longer throws on headless (it reaches its network
check; the download itself is out of scope); no regressions.

### T6: Phone runs and expectations

Repos: dine-atl, superproject. Holds the phone and the Linux build slot.
1. iOS dev: `tools/dine ios build-atl`, `tools/dine ios run`; `tools/dine test interpreter --ios`
   (`device:main-ios`, mutation: drop the accelerometer sign flip and see the consistency check
   fail), `test apps --ios`, `test smoke`, `test runtime --ios`. Fix conversions found wrong
   (record the measured values for the Unverified items).
2. iOS release: `DINE_RELEASE=1 tools/dine ios build-atl` and `DINE_RELEASE=1 tools/dine ios run`
   (links the new frameworks, passes the bundle check); reinstall the dev build after.
3. By hand, through the orchestrator to the user: in the `device` tile a 100 ms vibrate and a
   key's haptic tap are felt; with Wi-Fi turned off and on, onLost and onAvailable lines appear
   (read by `dine-peek`); whether haptics stop with System Haptics off.
4. Expectations with `--update-expectations` per `tests/harness/README.md` "Baselines": apps
   `accelerometer` on headless (reason: `none` has no sensors, so Kotlin's null check in
   `initViews` throws), on ios (passes now: the stale entry goes), on gtk (expected fail, reason
   "this PC has no IIO accelerometer; passes on a machine with one", the same note in
   `notes/platform-features.md`); the interpreter, framework and native lists.
5. Full Linux run of :=M7a::T2=:'s baseline set and `tools/dine test apps --gtk -f '^gd$'`.
Done when: every row named passes on the phone, the release build installs and passes its check,
the by-hand answers are recorded, and the expectation files hold no stale entry.

### T7: Docs as built

Repos: dine-atl, superproject.
1. `dine-atl/doc/AOSP.md` rows for every port and `hardware/Sensor.java`; the permission table's
   generator command.
2. `dine-atl/doc/Architecture.md` slot list (`:5-7`) with `device`.
3. items :=platform-features::1=: to :=platform-features::4=:: "as built" status with what differs from this file;
   :=atl-port::M7a=: status "done" with its as-built lines; `notes/decisions.md` (the
   Vibrator entry `:156-158` replaced: the `device` slot owns the vibrator; upstream Vibrator edits
   port into `desktop-linux/vibrator.c`).
4. Codes in `notes/general-todo.md` (its header has the rules): the NDK `ASensor` stub
   (`dine-atl/src/libandroid/sensor.c`) not routed through `device`; device events for frozen apps
   (:=multi-app::MA4=:; the rings bound them); `none`'s log once per process, not per app; the uncalibrated
   sensors; proximity; the sticky `CONNECTIVITY_ACTION` if :=M7a::T5=: left it. Pressure, step counter and
   significant motion go under location in `notes/platform-features.md`.
5. A reread of this file's Unverified list against the result files: each answered item moves to
   the notes with its evidence.
Done when: every link resolves, every code has an entry, and a grep for `os-features` and the
`` `os` `` slot finds nothing outside history-free mentions of this stage.

## Checks for the whole stage

- `tools/dine linux build atl`, then `tools/dine linux build atl-headless`.
- `tools/dine test runtime`, `test framework` (+`--gtk`, `--one-vm`), `test interpreter`
  (+`--gtk`, `--ios`), `test native` (+`--gtk`), `test apps` (+`--gtk`, `--ios`), `test package`,
  `test unit`, `test smoke`, `test runtime --ios`: no regressions against :=M7a::T2=:'s baseline; the new
  rows pass; each new check failed once on its mutation.
- `tools/dine test apps --gtk -f '^gd$'` (the milestone rule).
- The iOS release build installs and passes its bundle check.

## Review focus

Naming and categorizing first (the user's main concern): every new name follows "Taxonomy"; no
`os` slot naming survives. Then: JNI only in shared code and on the delivery thread; UIKit's
thread never waits for an Android one; every buffer bounded; app end frees everything an app
registered; AOSP behaviour where this file says so, quoted from the tag; each check failing on
its mutation.
