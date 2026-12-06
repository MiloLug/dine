# Platform features

M7 of `notes/atl-port.md`, except notifications, media session, downloads and jobs: they need
parts of M8 and are its stage M8f. A platform feature is an Android API whose implementation calls
the host platform: hardware such as sensors, the vibrator and location; sound and video; state and
work the OS keeps or runs for apps, such as the clipboard, notifications and the schedulers for
background work (jobs, alarms); and the host's other apps, reached to open a link or a file or to
share. Android's `Service` components, the code an app runs in the background, are not platform
features: the jobs item maps foreground services to iOS, and starting apps as services is
`notes/service-management/proposal.md`.

Outside sensors, the vibrator and connectivity, ATL implements platform features with Linux desktop
code (GTK, D-Bus portals, ALSA, libsecret) that only the gtk build has; headless and iOS builds
throw `UnsatisfiedLinkError` when an app reaches it. Each feature moves behind its slot in an item
of its own; `notes/atl-port.md` M7 groups the items into stages M7a to M7e. Item 1 builds the
`device` slot and its test APK, and every later `device` item adds its feature's section to that
APK. The first item of each other slot builds that slot and settles which test APK and runners its
items use. Slot rules and the milestone rule are in `notes/atl-port.md`; what iOS runs while Dine is
in the background is in `notes/background-tasks.md`; M7a's plan (the `device` interface, the shared
services, the backends and the tests) is `notes/M7-base.md`.

## Slots

An app reaches platform features through system services (`Context.getSystemService`) and intents.
Behind them AOSP has four kinds of provider: hardware a system service drives through a HAL; media
pipelines; state or work the OS keeps or runs for apps; other apps reached by intents (the browser,
viewers, the chooser, DocumentsUI). ATL puts the host platform in place of Android's system_server,
HALs and system apps, with one slot per kind:

| Slot | Rule | Items |
|---|---|---|
| `device` | the machine itself: what it senses, what it actuates, its links, its power; the same for every app | sensors, vibrator (with haptics), connectivity, location; later battery |
| `media` | sound and video pipelines sharing one audio session | audio output, microphone, media playback, media codecs, media session |
| `system` | what the OS keeps or runs on an app's behalf | state: clipboard, keystore, notifications, wallpaper; work: jobs, alarms, foreground services, downloads, push |
| `shell` | the host's other apps and its file-type registry | open links and files, share, file picker, MIME lookup (the registry that decides which app opens what) |

- Each slot has one meson option with the backends `desktop-linux`, `ios` and `none`; a build
  selects one backend per slot.
- A slot comes with its first item ("How the interface grows" in `notes/atl-port.md`): `device` in
  M7a, `system` and `shell` in M7b, `media` in M7d.
- Runtime permissions have no slot: the grant table stays in shared Java (`PackageManager`), and
  each feature's backend asks the host for its own access (location's first, then the
  microphone's).
- Keep-screen-on and brightness stay in `host` (window attributes in Android); toast stays in `ui`
  (it draws).
- Wake locks: [ATL-184](general-todo.md#atl-184) decides between the host's idle timer and
  `system`'s background time; they are not `device`'s.

## Rules

- An item moves its feature's natives out of the gtk-only legacy list (`dine-atl/meson.build`)
  into shared JNI glue plus its slot's `desktop-linux` backend, and adds the slot's `none` and
  `ios` parts. gtk keeps its behaviour except where the item's plan changes it.
- `desktop-linux` per slot; `util.h` pulls in no GTK:
  - `device`: meson requires `ui=gtk` (the glib main context, gio, gudev).
  - `system`: meson requires the desktop build, `ui=gtk` (the display's GdkClipboard; the
    GApplication behind notifications comes with it). Downloads and jobs share one in-process
    source with `none`.
  - `media`: meson requires `host=gtk` (MPRIS is exported under a session-bus name that
    `app/android_app_NotificationManager.c` owns). The slot's C prefix is its first item's
    choice: `media_` meets the NDK's `media_status_t` (`dine-atl/src/libandroid/media.c`).
  - `shell`: meson requires the desktop build, `ui=gtk` (GtkFileDialog, the share dialog, GIO and
    libportal).
- `none` answers what Android answers when the hardware or feature is absent, where Android has
  such an answer. It logs `<slot>: none <feature> <call>` once per process for each feature and
  call, so a triage still sees what an app asked for (per app: [ATL-205](general-todo.md#atl-205)).
- `ios`: a call that must return at once (`hasVibrator`, `getActiveNetworkInfo`, `hasPrimaryClip`)
  reads a mirror the backend keeps current, or waits for UIKit's thread with `dispatch_sync`, as
  text measurement does. UIKit's thread never waits for an Android one. Results reach the Android
  main thread through `loop_main_post`, except `device`'s events, which its delivery thread sends to
  the listener's Handler, else the app's main looper for sensors and a per-app `ConnectivityThread`
  for network callbacks (the base item). Which thread each framework needs is checked in its item.
- Target: the item's section of a test APK (the `device` APK for `device`'s items), graded on
  headless against `none`'s answers and checked on the phone with `ios`: an ios row of the
  interpreter suite (`tools/dine test interpreter --ios`) where the UI agent sees the result, by
  hand otherwise. gtk's answers depend on the machine (clipboard contents, `/dev/input`, portals, an
  IIO sensor), so a gtk row grades only that the sections run without a fault, and the answers are
  checked by hand. The gtk Gravity Defied smoke and the runtime suite keep passing.
- Order: items are numbered by slot; stages run reach-first (`notes/atl-port.md` M7): the features
  the triage APKs reach come first, media last; M8f's four come after M8d. An item's Reach line
  names the triage APKs that reach it ([M6c](atl-port.md#m6c-search-ahead-of-m7)'s table). Other
  notes name an item by its feature, not its number.
- A finished item gets an "as built" status in its section, as the milestones in
  `notes/atl-port.md` do.

Native paths below are under `dine-atl/src/api-impl-jni/`.

## The `device` slot

### 1. Base: the `device` slot, its test APK and runners

**Status: done (2026-11-30), [M7a](atl-port.md#m7a-the-device-slot-sensors-vibrator-and-connectivity).**
As built:
- The slot: the meson option `device` (`desktop-linux` needs `ui=gtk`, `ios` needs `ui=uikit`,
  `none` builds anywhere and is the headless build's) and `dine-atl/src/slots/device.h`. Its calls
  carry no app handle, since every app gets the same answers: the sensor list and a sensor's start
  and stop; the vibrator as AOSP's vibrator HAL (present, amplitude control, on, off, amplitude, a
  predefined effect); the default network. Two upcalls come back from any thread,
  `atl_upcall_sensor_event` and `atl_upcall_network_changed`. Backends hold no JNI.
- Shared code in `dine-atl/src/shared/` takes Android's system_server role, one copy per process:
  - Delivery (`device_delivery.c`): one daemon thread attached to the VM, the only place device
    events reach Java. Backend threads signal it; signals that come before a job's run starts (a
    sensor queue's drain, a manager's network notice) share that one run. It attaches in
    `ThreadGroup.mainThreadGroup`, which belongs to no app: a group-less attach joins the host app's
    group on gtk and cli (`atl_app_take_attaches`).
  - The sensor, vibrator and connectivity services: items 2 to 4. An app's end (`atl_app_end`)
    ends its sensor queues, its vibrations and its network watches.
  - Each app has one manager of each kind on its `ATLLoadedApp`, the same from
    `getSystemService(String)` and `getSystemService(Class)`.
- `none`: a machine with no sensors, no vibrator and one connected, validated, unmetered Wi-Fi
  network (id 100, AOSP 10's first network id). Each call prints `device: none <feature> <call>` on
  stdout once per process ([ATL-205](general-todo.md#atl-205)).
- Permissions: `PackageManager.checkPermission` grants a normal permission iff the package requests
  it. The level comes from AOSP 10's platform table (`PlatformPermissions`, generated by the command
  in `dine-atl/doc/AOSP.md`), else from the package's own `<permission>` (`PackageParser` keeps its
  level, normal by default, as AOSP's; `VibratorTest#testRequestedNormalPermissionsAreGranted` fails
  without it), else from another installed package's. VIBRATE and ACCESS_NETWORK_STATE are enforced
  as AOSP 10 does (the user's choice): an app that reads the network without declaring it gets a
  `SecurityException`, as on Android 10 (sample_unity_app's undeclared reads, if reached). Signature
  permissions: [ATL-198](general-todo.md#atl-198); dangerous ones stay with the location item.
- Test hooks (`ATL_TEST_HOOKS`, in shared code in front of the backend, reached through
  `ATLTestHooks`): test sensors and their events, a test vibrator with a log, a test network and
  its changes. They are process-wide, so a suite under `--one-vm` takes the vibrator and the
  network and releases them in `tearDown`'s `finally`.
- The APK: `dine-atl/tests/interpreter/apks/device/` (`dev.dine.device`, declares VIBRATE and
  ACCESS_NETWORK_STATE). `MainActivity` runs the sensors, vibrator and connectivity sections, logs
  `device: <feature> <step> <result>`, ends with `device done` and finishes. `ByHandActivity` stays
  open for a person: live sensor values and headings, "vibrate 100 ms" and "key haptic" buttons, a
  default network callback, log lines `device: by-hand …`. No row starts it.
- Runners: `dine-atl/tests/interpreter/device.py` has `device:main` on headless (every `none`
  answer) and gtk (no fault, `device done`, the first reads and the default callback agree on the
  network), and `device:main-ios` on the phone lying still, face up. The phone gets the APK from
  `build-ios-dev.sh`'s list and two AtlView tiles, "device" and "device by hand". Framework suites:
  `device` (declares VIBRATE, ACCESS_NETWORK_STATE and CHANGE_NETWORK_STATE) and `device-noperm`
  (declares none). Native tests (`tools/dine test native`): `device-none`, `device-delivery`,
  `device-hooks`, `device-sensors`, `device-vibrator` and `device-connectivity` on both Linux
  builds, `device-iio` on gtk.
- Differs from M7a's plan (`notes/M7-base.md`): the delivery thread's group (above), four native
  tests it didn't list (`device-delivery`, `device-hooks`, `device-iio`, `device-connectivity`),
  and `ByHandActivity` with its tile.
- Done when: the APK logs `device done` on headless, gtk and the phone.

### 2. Sensors

**Status: done (2026-11-30), M7a.** As built:
- Java: AOSP 10's `android.hardware` sensor classes (`dine-atl/doc/AOSP.md`). `SensorManager` has
  every public method of AOSP 10's API (each `registerListener`, `unregisterListener`, `flush`, the
  static math such as `getRotationMatrix` and `getOrientation`) but
  `createDirectChannel(HardwareBuffer)` ([ATL-195](general-todo.md#atl-195)). `SensorEvent` carries
  accuracy and timestamp; listeners get `onAccuracyChanged` and `onFlushCompleted`; the deprecated
  `SensorListener` goes through `LegacySensorManager`; a trigger sensor fires once. Dynamic sensors,
  data injection and direct channels answer as a device with none of them.
- The sensor service (`dine-atl/src/shared/sensor_service.c`, no JNI) runs one hardware stream per
  sensor at the shortest period any queue of any app asks, clamped to the sensor's delays as AOSP's
  SensorService does; events may come faster than asked, as on Android. Each queue keeps a ring of
  40 events per sensor that drops the oldest (AOSP's BitTube drops too). The delivery thread posts
  one drain at a time per queue to the listener's Handler, else to the app's main looper, as AOSP's
  `SystemSensorManager`. Stamps are on `SystemClock.elapsedRealtimeNanos`'s clock.
- `none`: no sensors. `getDefaultSensor` is null, the list empty, and `registerListener` with a
  null sensor returns false.
- `desktop-linux`: an IIO accelerometer when `/sys/bus/iio/devices/` has one
  (`in_accel_{x,y,z}_raw`, `in_accel_scale`, `in_mount_matrix`), named from sysfs, polled at the
  asked period (10 ms at the shortest), its values negated and turned by the mount matrix. A PC
  without IIO lists no sensors, and TYPE_ORIENTATION doesn't come from the location bearing (the
  user's choice: Linux lists the sensors the machine has).
- `ios`: one `CMMotionManager`. TYPE_ACCELEROMETER comes from the raw accelerometer stream; the
  gyroscope, magnetic field, gravity, linear acceleration, rotation vector, game rotation vector
  and orientation come from one device-motion stream, in the `xMagneticNorthZVertical` frame while
  the rotation vector, orientation or magnetic field runs, else `xArbitraryCorrectedZVertical`.
  Ranges are Android 10's CDD minimums (4 g, 1000 °/s, 900 µT). TYPE_ORIENTATION follows AOSP 10's
  virtual orientation sensor (frameworks/native `OrientationSensor.cpp`), whose pitch and roll
  differ from `SensorManager.getOrientation`'s, as on Android 10. CoreMotion's stamps are mach
  absolute time (the SDK's `CMLogItem.h`): read against `CLOCK_UPTIME_RAW` and moved onto
  `elapsedRealtimeNanos` at receipt.
- Left out on iOS: the uncalibrated sensors ([ATL-193](general-todo.md#atl-193)) and proximity
  ([ATL-194](general-todo.md#atl-194)); light, temperature and humidity, which iOS has no API for;
  pressure, step counter and detector and significant motion, which go with the location item. The
  NDK's `ASensorManager` lists no sensors: [ATL-204](general-todo.md#atl-204).
- Measured on the iPhone 13 (iOS 27.2.1, during M7a):
  - The accelerometer reports the reaction, as Android: z +9.78 m/s² face up; +3.5 on x with the
    right edge raised and on y with the top edge raised; x -9.7 standing on its right edge.
  - The gyroscope's z is positive turning counterclockwise. The magnetic field's z is negative face
    up at 39° N (-38 to -40 µT, |B| 45 to 46 µT in a spot clear of the desk's field).
  - TYPE_ORIENTATION's pitch reads -22° with the top edge raised, its roll +20° with the right edge
    raised. The attitude matrix maps the reference frame to the device's.
  - The median stamp lags its receipt by 1 to 4 ms; values settle within 1 s of registering.
  - The heading was checked by hand once against the Compass app: the rotation vector and
    TYPE_ORIENTATION read 240° and 331° where Compass did, the field's own azimuth 235-240° and
    329-331°. Indoors the room's field bent the field heading 5° to 60° from CoreMotion's attitude
    (91 to 178 µT on a desk).
  - Unchecked: [ATL-207](general-todo.md#atl-207).
- Tests:
  - Framework `device`: the static math against AOSP 10's own code run on OpenJDK; through test
    sensors, two sensors on one listener, unregistering one, a listener's worker looper, an
    accuracy change, flush, a full ring dropping its oldest, a trigger sensor firing once. Under
    `--one-vm`, `SensorFanOutTest` (in both suites): two apps on one sensor both get its events.
  - Native `device-sensors` (periods over queues and apps, restarts, the last unregister, app end,
    the ring) and `device-iio` (on a fake sysfs tree).
  - `device:main-ios` grades the list (types 1, 4, 2, 9, 10, 11, 15, 3), events from six sensors at
    once, |gravity| 9.81 ± 0.5 m/s², the rotation vector's norm 1 ± 0.01, accelerometer = gravity +
    linear acceleration within 1 m/s² per axis, the accelerometer's z 9.81 ± 1.5 face up, the
    rotation vector's up axis against gravity (within 0.05), TYPE_ORIENTATION against the rotation
    vector's own matrix (within 1°), the median stamp lag (100 ms at most), and no event 500 ms
    after unregistering. It grades no magnetic field, which a room bends: a field, heading-frame or
    tilt-sign error passes the row, and the by-hand check above covered those once.
- Differs from M7a's plan: TYPE_ORIENTATION's formula (above); `Display.getRotation` answers 0,
  where the plan took ATL to track the display's rotation, so `LegacySensorManager` never remaps
  ([ATL-196](general-todo.md#atl-196)); a trigger sensor's queue disables the sensor after it fires,
  where AOSP's SensorService does; the phone row's checks.
- Reach: accelerometerdemo's `MainActivity.initViews`, from `onCreate`, calls `getDefaultSensor`
  and the 3-argument `registerListener` for TYPE_ACCELEROMETER. On headless (`none`) and on gtk
  on a PC without an IIO accelerometer, `getDefaultSensor` is null and Kotlin's null check in
  `initViews` throws: the apps row `accelerometer` is an expected fail on both and passes on the
  phone; a machine with one should pass on gtk (untested).
- Done when: headless logs no sensors; the phone logs accelerometer readings.

### 3. Vibrator

**Status: done (2026-11-30), M7a.** As built:
- Java: AOSP 10's `Vibrator`, `VibrationEffect` (one-shot, waveform, predefined, repeat,
  `DEFAULT_AMPLITUDE`, validation) and `HapticFeedbackConstants`; `SystemVibrator`, one per app,
  with VibratorService's and PhoneWindowManager's Java parts (`dine-atl/doc/AOSP.md`). `vibrate`
  and `cancel` without VIBRATE throw `SecurityException`, as on Android 10.
- Haptics take AOSP 10's path. `View.performHapticFeedback` checks that the view is attached, its
  `hapticFeedbackEnabled` flag, the global setting unless `FLAG_IGNORE_GLOBAL_SETTING`
  (`Settings.System.HAPTIC_FEEDBACK_ENABLED` answers 1, AOSP 10's default) and `hasVibrator`. It
  maps the constant to a predefined effect as PhoneWindowManager does and plays it under the
  system's token: it needs no VIBRATE, and an app's `cancel` or end leaves it playing. A long click
  plays LONG_PRESS. Where the machine has no predefined effect, the fallback waveform comes from
  framework-res's `config_*VibePattern` arrays through `Resources.getSystem()` (the framework
  `device` suite's haptic cases see their values), and those values aren't AOSP 10's
  ([ATL-206](bug-tracker.md#atl-206)); double click is hardcoded, as in AOSP.
- The vibrator service (`dine-atl/src/shared/vibrator_service.c`, on its own thread, not attached
  to the VM) is the one hardware timeline for every app, after AOSP 10's VibratorService:
  - The last vibration wins, but for AOSP's two keep rules (a longer one-shot of the same
    amplitude plays on, and so does a repeating one); every start cancels first; predefined
    effects are tried in turn, then the fallback waveform; waveforms keep `VibrateThread`'s timing.
  - Each step is timed from the device call's return, as AOSP's: Core Haptics' first `on` after a
    launch takes 79 to 126 ms.
  - `cancel` stops its caller's vibration only (by token). An app's end stops every vibration it
    started, stricter than AOSP 10, where only waveforms die with their caller.
  - An `on` over 30 s plays in pieces (evdev effects last at most 32767 ms).
  - The intensities are AOSP 10's defaults, so nothing is scaled; VibratorService's other policies
    (background apps, battery saver, ringer mode, app ops): [ATL-197](general-todo.md#atl-197).
- `none`: `hasVibrator` false, no amplitude control; `vibrate` plays nothing and a haptic returns
  false.
- `desktop-linux`: gudev finds feedbackd's `FEEDBACKD_TYPE=vibra` input device, and evdev force
  feedback plays a periodic sine at 80 % gain; no amplitude control and no predefined effects. On a
  PC without a vibra device `hasVibrator` is false, and Gravity Defied's haptic stops there.
- `ios`: Core Haptics (`CHHapticEngine`). One continuous event with an intensity parameter gives on,
  off and amplitude from any thread (amplitude control true); its stopped and reset handlers only
  mark the engine stopped, and the next `on` starts it again; its auto shutdown is on. Predefined
  effects go to UIKit's feedback generators on the main queue, without waiting for it: CLICK, THUD
  and POP to `UIImpactFeedbackGenerator` light, medium or heavy by strength (HEAVY_CLICK one style
  heavier), TICK and TEXTURE_TICK to `UISelectionFeedbackGenerator`, DOUBLE_CLICK to
  `UINotificationFeedbackGenerator`'s success; each counts as 30 ms. `hasVibrator` is the engine's
  `supportsHaptics`.
- Measured on the iPhone 13 by hand (during M7a): a 100 ms vibrate and the keypad haptic are felt,
  the first vibrate after a launch as long as the later ones. iOS's System Haptics switch silences
  `performHapticFeedback` (the feedback generators) and not `vibrate` (Core Haptics), which matches
  Android's split between the haptic setting and `vibrate`. After Dine comes back from Settings,
  Core Haptics plays with no relaunch. Unchecked: [ATL-207](general-todo.md#atl-207).
- Tests:
  - Framework `device` and `device-noperm`: `VibrationEffect`'s validation; the keep and cancel
    rules and the haptic mapping, through a test vibrator's log; the setting and the view flag;
    `checkPermission` for a requested and an unrequested normal permission; `vibrate` and `cancel`
    throwing without VIBRATE; a haptic without VIBRATE.
  - Native `device-vibrator`: waveform timing, repeat, the last vibration winning, cancel by token,
    app end, the timing from the call's return.
  - `device:main-ios` grades `hasVibrator` and amplitude control true, a one-shot, and an attached
    view's VIRTUAL_KEY haptic returning true. `TouchTest#testHapticFeedbackWithoutAVibrator`
    passes: its view is unattached, where AOSP's path returns false first.
- Differs from M7a's plan: the pieces of a long `on`; the calendar date's pattern as a constant,
  since ATL's framework-res lacks the array (ATL-206).
- Reach (M6c, headless): multitouch's `MultiTouch.onTouchEvent` calls `vibrate(25)` and declares
  VIBRATE. Gravity Defied's keypad (`KeyboardController.press`) calls
  `performHapticFeedback(VIRTUAL_KEY, FLAG_IGNORE_GLOBAL_SETTING)` with "Vibrate on touch" on, its
  default (`tap 8` on the keypad); it declares no VIBRATE, which the haptic path doesn't need.
- Done when: headless logs `hasVibrator` false; on the phone a 100 ms vibrate is felt (by hand).

### 4. Connectivity

**Status: done (2026-11-30), M7a.** As built:
- Java: AOSP 10's `android.net` value classes (`NetworkCapabilities`, `NetworkRequest`,
  `NetworkInfo`, `Network`, `LinkProperties` with the interface name) and `ConnectivityManager`,
  one per app, which holds ConnectivityService's per-app half (`dine-atl/doc/AOSP.md`):
  - static `NetworkCallback` with every callback, static `NetworkRequest.Builder`;
  - `registerNetworkCallback`, `registerDefaultNetworkCallback` (the first `onAvailable` on
    registering), `requestNetwork` with its timeout (`onUnavailable`), `unregisterNetworkCallback`,
    with AOSP 10's rules: a second register registers again, an unknown unregister throws
    `IllegalArgumentException`;
  - `getActiveNetwork`, `getActiveNetworkInfo` (null offline), `getNetworkInfo(type)`,
    `getAllNetworks`, `getNetworkCapabilities`, `getLinkProperties`, `isActiveNetworkMetered`,
    `getRestrictBackgroundStatus` (ENABLED while the network is restricted);
  - `CONNECTIVITY_ACTION` to registered receivers.
- Callbacks run on the callback's Handler, else on a `ConnectivityThread` per app (AOSP has one
  per process), which the app's end quits. ACCESS_NETWORK_STATE guards reads and callbacks,
  CHANGE_NETWORK_STATE guards `requestNetwork`, as ConnectivityService checks them (the
  `WRITE_SETTINGS` app op, AOSP's alternative to CHANGE_NETWORK_STATE, is never granted in ATL).
- One network: the slot reports the default network only, and a new id is the old network's
  disconnect. Every callback hears `onLost(old)`, then `onAvailable(new)`, and
  `CONNECTIVITY_ACTION` says DISCONNECTED (with `EXTRA_NO_CONNECTIVITY`), then CONNECTED. Android's
  takeover, where the old network lingers, is [ATL-202](general-todo.md#atl-202) (the user chose
  the one-network model for M7a).
- The connectivity service (`dine-atl/src/shared/connectivity_service.c`, no JNI) keeps the
  watching managers; a manager watches from its first callback, receiver or default thread to its
  app's end. On a change the delivery thread tells each of them, and the manager reads the network
  again and diffs each request in ConnectivityService's order: losses, changes, new networks.
- `none`: a connected, validated, unmetered, unrestricted Wi-Fi network, id 100, that never
  changes.
- `desktop-linux`: its own `GNetworkMonitor` on its own thread and main context, since the
  default monitor reads "unavailable" until its first idle runs on the main context (Gravity
  Defied's first `isOnline` would read offline). Connected is the network's availability,
  validated is full connectivity, metered is the monitor's; restricted is false, the transport
  Wi-Fi, the interface name empty; the id changes each time the network turns available. The
  first read waits up to 2 s for the monitor's first answer, and answers from its state at 1 s
  when it emitted nothing.
- `ios`: `nw_path_monitor` on its own queue, started by the first read, which waits up to 2 s for
  the first path and then answers disconnected. Connected and validated come from the path's
  satisfied status, metered from `nw_path_is_expensive`, restricted from `nw_path_is_constrained`
  (Low Data Mode), the interface name from the path's first interface and the transport from its
  first Wi-Fi, cellular or wired one; the id changes when the network connects or its first
  interface's name changes.
- Measured on the iPhone 13 by hand (during M7a): turning Wi-Fi or cellular off and on gives
  `onLost(old)`, then `onAvailable(new)` on every switch; cellular data turned on while Wi-Fi is up
  changes nothing; a home Wi-Fi network read metered for seconds at a time
  ([ATL-203](bug-tracker.md#atl-203)). Low Data Mode's restrict-background status is unchecked
  ([ATL-207](general-todo.md#atl-207)).
- Tests: framework `device`, through a test network (the default callback's first sequence, a
  disconnect, a replaced network, capability and link changes, a listen that stops matching, a
  Handler's looper, request timeouts, `CONNECTIVITY_ACTION`, legacy types, the offline answers,
  double register and unknown unregister), and `device-noperm` (reads, callbacks and requests
  throw); native `device-connectivity`; `device:main` and `device:main-ios` check that the first
  reads and the default callback agree on the network.
- Differs from M7a's plan:
  - `desktop-linux`'s own monitor (above).
  - Offline, `getNetworkInfo(type)` of a supported type answers a DISCONNECTED `NetworkInfo`, as
    ConnectivityService's `getFilteredNetworkState`, and null only for an unsupported type; the plan
    said null.
  - CHANGE_NETWORK_STATE on `requestNetwork`.
  - No sticky `CONNECTIVITY_ACTION` ([ATL-199](bug-tracker.md#atl-199)); `blocked` is always false,
    and manifest receivers get no `CONNECTIVITY_ACTION` ([ATL-201](general-todo.md#atl-201)).
  - PendingIntent requests, process binding, sockets, addresses and routes are left out
    ([ATL-200](general-todo.md#atl-200)).
- Reach: Gravity Defied calls it only in `Helpers.isOnline` (`getActiveNetworkInfo`,
  `isConnectedOrConnecting`; it declares ACCESS_NETWORK_STATE), whose callers are its
  level-download paths (`LevelsManager.downloadLevel`, `DownloadLevelsMenuScreen`,
  `WaitForNetworkConnection`). On headless `Mods>`, `Download mods>` reads the `none` network and
  goes on to load levels, where the app ends on [ATL-183](bug-tracker.md#atl-183). Past it come
  `API.getLevels` (apache `DefaultHttpClient`) and a level's `DownloadFile` (`URL.openConnection`)
  to `http://gdtr.net/`, not run. compose_demo constructs `NetworkCallback` and
  `NetworkRequest.Builder` (static classes, as AOSP's; not run); sample_unity_app's
  `registerDefaultNetworkCallback` reads without declaring ACCESS_NETWORK_STATE, which throws, as on
  Android 10.
- Done when: headless logs a connected network and a callback; on the phone the network state
  follows Wi-Fi going off and on (by hand).

### 5. Location

- Today: `location/android_location_LocationManager.c` uses libportal's location portal, off
  unless `ATL_UGLY_ENABLE_LOCATION` is set. `LocationManager` names its provider `"xdgportal"`;
  the name comes from the `device` slot instead (the Java table's row in `notes/atl-port.md`).
- `none`: no providers, `getLastKnownLocation` null, every provider disabled.
- `ios`: CoreLocation, with the iOS permission prompt and a usage string in Info.plist (the merge
  below).
- Info.plist keys: `apps/Dine/xtool.yml`'s `infoPath` is accord's partial plist (icons, accent
  color), with no place for other keys. Usage strings (location, microphone), background modes
  and task identifiers (jobs, M8d) and document types (M8a) need keys merged into it. The merge
  comes with this item, its first user: no M7a feature needs a key (`CMMotionManager` has no
  authorization API).
- The motion sensors behind iOS's motion-usage prompt join the merge: pressure (`CMAltimeter`), step
  counter and step detector (`CMPedometer`); both classes have an authorization API, and whether
  `CMAltimeter`'s readings wait for the prompt is unverified. Significant motion has no iOS source
  chosen (`CMMotionActivityManager`, which also has an authorization API, is a candidate;
  unverified).
- Runtime permissions: `PackageManager.checkPermission` grants `ACCESS_FINE_LOCATION`,
  `ACCESS_COARSE_LOCATION` and `RECORD_AUDIO` only when `ATL_UGLY_ENABLE_LOCATION` or
  `ATL_UGLY_ENABLE_MICROPHONE` is set, and `Activity.requestPermissions` answers from it with no
  dialog. Showing the iOS prompt for `requestPermissions` and answering `checkPermission` from
  iOS's answer is this item's; the microphone item reuses it.
- Reach: no triage APK asks for a location. AppCompat's `TwilightManager` in accelerometerdemo and
  flower_finder calls `LocationManager` only in night mode AUTO_TIME, which neither app sets (M6c,
  static).
- Done when: headless logs no providers; on the phone the prompt is accepted by hand and a fix
  arrives.

## The `media` slot

### 6. Audio output

- Today: `audio/android_media_AudioTrack.c` plays PCM through ALSA,
  `audio/android_media_SoundPool.c` plays short sounds through GtkMediaFile, and
  `audio/android_media_AudioManager.c` handles the volume through the ALSA mixer; `audio/audio.c`
  holds the ALSA helpers.
- `none`: AudioTrack consumes writes at the real-time rate, so a game's audio loop keeps its
  timing; SoundPool loads and plays silently; the volume is fixed.
- `ios`: AVAudioEngine for AudioTrack and SoundPool; AVAudioSession for volume and focus, its
  category picked from the app's audio usage (a game mixes with other audio, media takes over).
- Reach: no triage APK plays audio. AppCompat's `onKeyUpPanel` in accelerometerdemo and
  flower_finder calls `AudioManager.playSoundEffect` when the MENU key opens a panel, and neither
  app defines an options menu (M6c, static).
- Done when: on headless writing 1 s of a tone takes about 1 s; on the phone the tone is heard (by
  hand).

### 7. Microphone

- Today: `audio/android_media_AudioRecord.c` captures through ALSA, off unless
  `ATL_UGLY_ENABLE_MICROPHONE` is set.
- `none`: AudioRecord stays uninitialized, as on a device without a microphone.
- `ios`: AVAudioEngine's input, with the iOS permission prompt (through location's runtime
  permissions) and a usage string in Info.plist (location's merge).
- Done when: headless logs an uninitialized recorder; on the phone, after the prompt, 1 s of
  recording has a level above silence (by hand).

### 8. Media playback

- Today: `media/android_media_MediaPlayer.c` plays through GtkMediaFile.
- `none`: `prepare` fails and `onError` fires, as for an unsupported file.
- `ios`: AVPlayer (files, http streams, HLS).
- Done when: headless gets `onError`; on the phone a bundled clip is heard (by hand).

### 9. Media codecs

- Today: `media/android_media_MediaCodec.c` decodes with FFmpeg (aac, mp3, opus, h264, vp8, vp9;
  VAAPI when present) and hands video frames over as GTK textures. `MediaCodec` calls
  `System.exit(1)` for a codec it doesn't know; the item makes it throw, as Android does.
- `none`: no codecs: `createDecoderByType` throws and the codec list is empty.
- `ios`: AudioToolbox for audio, VideoToolbox for video. Video into a Surface waits for SurfaceView
  (M9).
- Done when: headless gets the exception; on the phone an AAC frame decodes to PCM.

### 10. Media session

- Today: `media/android_media_session_MediaSession.c` exports MPRIS over D-Bus;
  `NotificationManager.c` owns the bus name, and a MediaStyle notification calls `nativeShowMPRIS`.
- `none`: metadata and commands do nothing.
- `ios`: the Now Playing info and remote commands (lock screen, Control Center). Dine has one Now
  Playing; which of several apps holds it is open (multi-app MA8).
- Needs: playing on after Dine leaves the front waits for M8d's answer on background audio.
- Done when: headless sets metadata and state; on the phone the lock screen shows them (by hand).

## The `system` slot

### 11. Clipboard

- Today: `content/android_content_ClipboardManager.c` writes the GdkClipboard and reads nothing. In
  Java `getPrimaryClip` returns null, `hasPrimaryClip` false, and the change listeners do nothing;
  `ClipData` and `ClipDescription` are stubs.
- Plan (M7b, `notes/M7b-shell-system.md`): `ClipData`, `ClipDescription` and both
  `ClipboardManager`s ported from AOSP 10. One process-wide clipboard service in shared Java
  (`ATLClipboard`) plays AOSP's `ClipboardService`, with the host clipboard behind it: plain text,
  links and HTML cross both ways between Android apps and the host; `content://` URIs and intents
  stay inside Dine. As in Android 10, only an app with a focused window reads the clipboard and
  gets change notices; a write needs no focus.
- `desktop-linux`: the display's GdkClipboard. Its reads are asynchronous while the Java calls are
  synchronous, so the backend keeps a mirror (text, HTML, URI list) refreshed on the clipboard's
  `changed`.
- `none`: an in-process clipboard: a copy pastes in Dine's apps and goes nowhere else.
- `ios`: UIPasteboard, one item with plain text, HTML and a URL, and its `changeCount`. What the
  pasteboard holds comes from `hasStrings`, `hasURLs` and `pasteboardTypes`, which show no prompt
  (Apple's docs); the contents are read only for a paste. On iOS 27.2.1 an Android thread gets
  these answers, the change count and Dine's own copy with no prompt, and `setString:` works there
  and posts `UIPasteboardChangedNotification` inside the call. Reading another app's text copy
  (`string`) shows iOS's paste prompt (on a Spanish phone "Permitir pegar" / "No permitir pegar"),
  drawn outside the app: the reading thread waits for the answer while UIKit's thread runs on; a
  denial reads nil and the next read asks again; after an allow, reads of the same copy don't
  ask. Another app's copy moves `changeCount` but posts no notification to Dine, in the back or on
  its return. (Probed with lldb: Dine's own copy on an Android thread, another app's copy with
  `string` on an NSOperation thread; HTML and URL reads of another app's copy, and whether one
  allow covers them, are unprobed.) So the backend reads on the calling thread, and sees other
  apps' copies by comparing `changeCount` when Dine becomes active.
- Copy and paste work as in a native app on iOS and gtk: select text, Copy from the system menu,
  paste in another app, and the other way round; an app's own Copy button reaches the same
  pasteboard. The selection and the edit menu belong to the ui slot (M4c).
- Done when: headless sets a clip, reads it back whole and gets the change listener once; a test
  hook's outside copy reaches a focused app's listener and not one moved to the back; on the phone
  an app reads back its own clip; by hand on the phone and on gtk, text, a link and HTML copied in
  an Android app paste in another app, and back.

### 12. Keystore

- Today: `security/android_security_keystore_AndroidKeyStore.c` keeps keys in libsecret; Context's
  static block registers the `AndroidKeyStore` provider.
- `none`: keys in memory for the life of the process. With several apps in one process the keys
  need to be per app (multi-app's app record).
- `ios`: the Keychain.
- Done when: headless generates an AES key and encrypts and decrypts with it; on the phone the key
  survives a relaunch.

### 13. Notifications

- Today: `app/android_app_NotificationManager.c` sends GApplication desktop notifications, with
  actions as GVariant intents. `Service.stopForeground(true)` cancels through it. Toast is the ui
  slot's (`ui_toast_show`, M6b3b).
- `none`: `notify` does nothing; `areNotificationsEnabled` false.
- `ios`: UNUserNotificationCenter local notifications, after the iOS permission prompt. Whether a
  free account gets the permission is open (`notes/background-tasks.md`, question 5); M8d's
  answer may change this design.
- A tap delivers the notification's PendingIntent to the running app. A tap after Dine was killed
  has to start the app, which needs M8a. With several apps the PendingIntent is a registry row
  that reaches its owning app (multi-app MA1, MA7), and a tap after iOS ended Dine loads only that
  app (MA8).
- Done when: headless notifies and cancels; on the phone the notification shows and a tap opens the
  app (by hand).

### 14. Wallpaper (stub)

- Today: `app/android_app_WallpaperManager.c` sets the wallpaper through libportal.
- `none`: `isSetWallpaperAllowed` false; `setBitmap` does nothing.
- `ios`: as `none`. iOS has no API for apps to set the wallpaper (iOS knowledge).
- Done when: headless and the phone log `none`'s answers.

### 15. Jobs and foreground services (JobScheduler, WorkManager, AlarmManager, Service)

- Today: `Service.startForeground` logs and keeps the id. AlarmManager and `JobScheduler.schedule`
  post to the app's main Looper with `postDelayed` (a job's service starts after its minimum
  latency),
  so alarms and jobs run only while Dine runs; `JobScheduler.enqueue` is a stub.
- `desktop-linux` and `none`: in-process, as today.
- `ios`: BGProcessingTask for jobs, BGContinuedProcessingTask for foreground services, and the
  opt-in keep-alive (`notes/background-tasks.md`, Options), chosen from M8d's answers; their
  Info.plist keys come through location's merge.
- Needs: M8b (the iOS lifecycle) and M8d (the background probes).
- Reach: Gravity Defied's Full Reset (`Options>`, `Clear highscore>`, `Full Reset>`, `Yes`, then
  `Ok` in its dialog) finishes its activity and calls `GDActivity.doRestartApp`, which sets an
  `AlarmManager` alarm 100 ms out to start the activity again. With its last activity gone ATL exits
  0, the in-process alarm dies with it, and the app doesn't come back; gtk does the same, and nothing
  restarts it within 110 s. The log prints the delay, in ms, through `DateUtils.formatElapsedTime`,
  which takes seconds (`setExact() delay: 1:40`). An alarm that outlives the process and that log
  line are this item's (M6c).
- Done when: headless runs a job and an alarm (in-process, as today); on the phone a job runs
  after Dine went to the background (by hand; it may take hours).

### 16. Downloads

- Today: `DownloadManager.enqueue` logs and returns 0; nothing downloads.
- `desktop-linux` and `none`: DownloadManager in shared Java on a worker thread: enqueue, query,
  the files, `ACTION_DOWNLOAD_COMPLETE`.
- `ios`: a background URLSession takes the transfer, so it continues while Dine is suspended
  (iOS knowledge, `notes/background-tasks.md`).
  Delivering the completion after iOS relaunches Dine in the background needs a start path without
  UI, after M8a and M8d; M8d's answers may change this design.
- Done when: headless downloads a small file with `--network` and gets the completion broadcast;
  on the phone a download finishes while Dine is in the background (by hand).

### 17. Push (stub)

- Today: `content/android_content_Context.c` registers UnifiedPush over D-Bus (it exports a
  connector and registers with a distributor). `ATLLoadedApp.start()` calls it for an app with a
  UnifiedPush receiver (`Context.exportUnifiedPush`), so such an app throws before any UI on
  headless and iOS; `sendBroadcast` calls it too.
- `none`: registration never completes, as on Android without a distributor app.
- `ios`: as `none`. iOS has no UnifiedPush distributor, and APNs needs a paid developer account
  (iOS knowledge, `notes/background-tasks.md`).
- Done when: headless and the phone register and get no message.

## The `shell` slot

### 18. Open links and files

- Today: `Activity.nativeOpenURI` opens a URI through libportal's OpenURI, `Context.nativeOpenFile`
  opens a file in another app, and `nativeStartExternalService` starts another ATL app's service
  over D-Bus (`content/android_content_Context.c`). `ContextImpl.startActivity` sends every implicit
  intent with data but SEND to the host, matches the app's own activities by action alone, and logs
  and returns when nothing matched.
- Plan (M7b, `notes/M7b-shell-system.md`): AOSP 10's intent-filter matching and `<data>` parsing
  ([ATL-34](bug-tracker.md#atl-34)). An app's own links and deep links open in the app; the links
  and files the host opens are the host entries `atl.browser` and `atl.viewer`, after every
  package's entries. `resolveActivity` and `startActivity` give one answer; an intent nothing can
  start throws `ActivityNotFoundException`.
- The GVariant intent helpers in legacy `gtk_util.c` and the GVariant parcel natives move to the
  gtk host backend (`src/backends/host/gtk/`): notifications and the gtk host's actions use them,
  and a backend outside `host` holds no JNI. Starting another app's service becomes the host call
  `host_start_external_service`: gtk sends it over D-Bus; headless and the iPhone answer as
  Android does when no app has the service.
- `desktop-linux`: GIO's default handler for a scheme decides whether the host opens it; libportal's
  OpenURI opens links and the portal's OpenFile opens files.
- `none`: opens nothing: `ActivityNotFoundException`, Android's answer when nothing handles an
  intent.
- `ios`: `UIApplication.open` for the schemes iOS itself handles (http, https, mailto, tel, sms,
  facetime, facetime-audio and the other system schemes of Apple's URL Scheme Reference); any other
  scheme throws `ActivityNotFoundException` at once. Files open in the open-in sheet
  (UIDocumentInteractionController). Another app's service gets the no-such-service answer until
  multi-app MA7 (calls between apps through the `ipc` slot; on Linux its `unix` backend, with the
  D-Bus intent API kept as the desktop's entry, `notes/multi-app-support/design.md`).
- This item settles the Java table's "external intents sent over D-Bus" row in
  `notes/atl-port.md`.
- Done when: headless gets the exception for an https and a `market:` link and opens an own-scheme
  link in the app, and `resolveActivity` agrees with each; on the phone Safari opens an https link
  (by hand).

### 19. Share

- Today: ACTION_SEND goes to `nativeShareFile` (`content/android_content_Context.c`), a GTK dialog
  that offers the Email portal (`org.freedesktop.portal.Email`) and a Copy button.
- Plan (M7b, `notes/M7b-shell-system.md`): SEND and SEND_MULTIPLE resolve to the host entry
  `atl.share` first, where the host's sheet plays Android's chooser; an app that is its own SEND
  target still reaches the sheet. Shared files reach the backend as paths with display names and
  MIME types; a stream with no path (a pipe) is copied to the app's cache dir first.
- `desktop-linux`: the GTK dialog; its Copy writes the GdkClipboard directly, as a host app's Copy
  does.
- `none`: `ActivityNotFoundException`.
- `ios`: the share sheet (UIActivityViewController) with the text and file URLs: Mail, Copy and
  other apps. Activities that need an Info.plist privacy key Dine lacks stay out of it until
  M7c's Info.plist merge: Save Image needs `NSPhotoLibraryAddUsageDescription`, and iOS ends an
  app that saves to Photos without it (iOS knowledge).
- The sheet runs out of process: `dbg ui ls` sees none of its contents, and `dbg ui back` over an
  app closes the app's container and the sheet with it (probed on iOS 27.2.1). The backend logs
  `shell: <feature> shown` and `shell: <feature> dismissed <how>`.
- Done when: headless gets the exception; a test hook sees the text, subject and files the app
  shared; on the phone the log shows the sheet shown and dismissed, and its contents are checked
  by hand.

### 20. File picker

- Today: `Activity.nativeFileChooser` (`app/android_app_Activity.c`) opens a GtkFileDialog, and
  `Activity` passes `GTK_FILE_CHOOSER_ACTION_*` ints (open, save, select folder); the app gets a
  `file://` URI of the host path. `content/android_atl_ATLMediaContentProvider.c` opens a
  GtkFileDialog titled "Open Media Folder" that picks one file.
- Plan (M7b, `notes/M7b-shell-system.md`): the `shell` request kinds OPEN (ACTION_OPEN_DOCUMENT,
  ACTION_GET_CONTENT and ATLMediaContentProvider's one-file pick) and CREATE
  (ACTION_CREATE_DOCUMENT) take the ints' place (the Java table's row in `notes/atl-port.md`);
  the host entry `atl.picker` resolves first for OPEN_DOCUMENT, GET_CONTENT, CREATE_DOCUMENT and
  OPEN_DOCUMENT_TREE, as Android's DocumentsUI. Every build hands the app
  `content://atl.picked/<grant>/<display name>` URIs from Dine's provider
  (`ATLPickedFiles`), which opens a grant only for the app it was given to. The result Intent is
  AOSP 10 DocumentsUI's: one URI as data, several in a ClipData only; GET_CONTENT grants read,
  the other actions read, write and persistable. `atl.picker` takes PickActivity's filters, so a
  document action with no MIME type throws `ActivityNotFoundException`. A persisted grant lasts for the process's life. ACTION_OPEN_DOCUMENT_TREE
  answers `RESULT_CANCELED` on every build until a DocumentsProvider exists
  ([ATL-103](general-todo.md#atl-103)).
- `desktop-linux`: GtkFileDialog open, open-multiple and save.
- `none`: `RESULT_CANCELED`.
- `ios`: UIDocumentPickerViewController in place, with no copy: the app works on the original
  file, and Dine holds iOS's access to it until the app ends (not across a relaunch). Create
  document: the user picks a folder and Dine creates the file there, as `name (1)` and so on when
  the name is taken.
- The picker runs out of process: `dbg ui ls` sees only a Cancel element of it, which
  `dbg ui activate` and taps don't reach; `dbg ui back` closes the app's container and the picker
  with it, and the pick ends cancelled (probed on iOS 27.2.1). The backend logs `shell: pick shown`
  and `shell: pick dismissed <picked n|cancel|gone|failed>`; `gone` is a picker taken down with no
  delegate call (its container or a dialog under it closed).
- Done when: headless gets `RESULT_CANCELED`; picks driven by a test hook give the app a
  `content://atl.picked/` URI it reads; on the phone the log shows the picker shown and dismissed,
  and a file picked by hand is read.

### 21. MIME lookup

- Today: `content/android_content_ContentResolver.c` (`native_query_file_info`) answers a file's
  MIME type and `_display_name` from GIO. `MimeTypeMap` is a plain Java table.
- Plan (M7b, `notes/M7b-shell-system.md`): a `shell` call answers the host registry's MIME type for
  a path; `ATLPickedFiles` answers `getType` and its `mime_type` column with it. A query of a
  `file://` URI answers null, as in AOSP 10: picks hand out only `content://` URIs. AOSP 10's
  `MimeTypeMap`, on libcore's `MimeUtils`, replaces ATL's table. Display names are base names in
  every build.
- `desktop-linux`: GIO's content type of the file, as a MIME type.
- `none`: no type registry: shared Java answers from the extension through `MimeTypeMap`.
- `ios`: UTType from the extension (its preferred MIME type).
- Done when: headless and the phone answer `image/png` for a .png, `text/plain` for a .txt, null
  for an unknown extension, and the display names.

## Later

- Battery: a `device` item, not planned yet.
- Wake locks: [ATL-184](general-todo.md#atl-184).
- MIME lookup by a sniffer of its own: magic bytes and the extension, maybe more on iOS.
