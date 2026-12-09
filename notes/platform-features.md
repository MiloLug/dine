# Platform features

M7 of `notes/atl-port.md`, except notifications, media session, downloads and jobs: they need
parts of M8 and are its stage M8f. A platform feature is an Android API whose implementation calls
the host platform: hardware such as sensors, the vibrator and location; sound and video; state and
work the OS keeps or runs for apps, such as the clipboard, notifications and the schedulers for
background work (jobs, alarms); and the host's other apps, reached to open a link or a file or to
share. Android's `Service` components, the code an app runs in the background, are not platform
features: the jobs item maps foreground services to iOS, and starting apps as services is
`notes/service-management/proposal.md`.

Outside the items done (sensors, the vibrator, connectivity, the clipboard and the `shell` slot's),
ATL implements platform features with Linux desktop code (GTK, D-Bus portals, ALSA, libsecret) that
only the gtk build has; headless and iOS builds throw `UnsatisfiedLinkError` when an app reaches it.
Each feature moves behind its slot in an item of its own; `notes/atl-port.md` M7 groups the items
into stages M7a to M7e. Item 1 builds the `device` slot and its test APK, and every later `device`
item adds its feature's section to that APK. The first item of each other slot builds that slot and
settles which test APK and runners its items use. Slot rules and the milestone rule are in
`notes/atl-port.md`; what iOS runs while Dine is in the background is in
`notes/background-tasks.md`; M7a's plan (the `device` interface, the shared services, the backends
and the tests) is `notes/M7-base.md`, M7b's (the `shell` and `system` slots) is
`notes/M7b-shell-system.md`.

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
- Runtime permissions have no slot: the grant table (kept per package in the registry) and
  Android's question stay in shared Java, and the `device` slot reports and asks the host's access
  for each permission group Dine handles (location and activity recognition; the microphone joins
  in M7d). A handled permission reads granted only when both allow it (the location item).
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
- `ios`: a call that must return at once (`hasVibrator`, `getActiveNetworkInfo`) reads a mirror the
  backend keeps current, or waits for UIKit's thread with `dispatch_sync`, as text measurement does,
  unless the framework answers on any thread (UIPasteboard, item 11). UIKit's thread
  never waits for an Android one. Results reach the Android main thread through `loop_main_post`,
  except `device`'s events, which its delivery thread sends to the listener's Handler, else the
  app's main looper for sensors and a per-app `ConnectivityThread` for network callbacks (the base
  item). Which thread each framework needs is checked in its item.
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
  SensorService does; events may come faster than asked, as on Android. Each queue keeps up to 1024
  events over all its sensors and drops its oldest beyond: about what an AOSP 10 connection without
  FIFO sensors holds (a 4 KiB socket and a 100 KiB cache behind it, `SensorEventConnection.cpp`),
  so a step detector's burst reaches the app whole. The delivery thread posts one drain at a time
  per queue to the listener's Handler, else to the app's main looper, as AOSP's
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
  significant motion, which has no iOS source (a code in M7c). Pressure (`CMAltimeter`, hPa), step
  counter and step detector (`CMPedometer`) come with M7c behind iOS's Motion prompt (the location
  item), listed when iOS reports them available; the step sensors need `ACTIVITY_RECOGNITION` from
  apps targeting 29 or higher, as in AOSP 10's SensorService. The NDK's `ASensorManager` lists no sensors:
  [ATL-204](general-todo.md#atl-204).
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
    accuracy change, flush, a blocked listener keeping a burst whole, a full queue dropping its
    oldest, a trigger sensor firing once. Under
    `--one-vm`, `SensorFanOutTest` (in both suites): two apps on one sensor both get its events.
  - Native `device-sensors` (periods over queues and apps, restarts, the last unregister, app end,
    a burst kept whole, a full queue dropping its oldest over all its sensors, a disabled sensor's
    waiting events) and `device-iio` (on a fake sysfs tree).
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
- Providers: each backend names its own, and Java adds `passive` when the backend has any (whether
  AOSP 10 keeps `passive` with no other provider is unverified, `notes/M7c-keystore-location.md`).
  A shared location service runs each provider at the shortest interval any app asks and delivers
  each app's fixes through the `device` slot's delivery thread to the listener's Looper.
- `desktop-linux`: `gps` and `network` over the location portal, at its EXACT and NEIGHBORHOOD
  accuracies.
- `none`: no providers, `getLastKnownLocation` null, every provider disabled.
- `ios`: CoreLocation, When In Use only: `gps` (best accuracy) and `network` (a hundred metres) on
  one `CLLocationManager`. FINE needs full accuracy (iOS's Precise switch on), COARSE any accuracy;
  Dine asks for no temporary full accuracy. Coarse-only apps get the host's fixes unfudged (AOSP
  10's LocationFudger gets a code in M7c).
- Info.plist keys: `apps/Dine/xtool.yml`'s `infoPath` is accord's partial plist (icons, accent
  color), with no place for other keys. Dine's own keys sit in a checked-in fragment,
  `apps/Dine/Resources/Info.plist`, that `tools/dine ios run` merges into accord's output; a key in
  both is an error. M7c's keys: `NSLocationWhenInUseUsageDescription`, `NSMotionUsageDescription`,
  `NSPhotoLibraryAddUsageDescription` (Save Image in the share sheet) and
  `CFBundleAllowMixedLocalizations` (the bundle's languages). No "Always" location key. The
  microphone's usage string (M7d), background modes and task identifiers (jobs, M8d), document
  types (M8a) and file sharing (the filesystem proposal) come with their stages.
- Motion sensors behind iOS's Motion prompt, under `NSMotionUsageDescription`: pressure
  (`CMAltimeter`), step counter and step detector (`CMPedometer`), item 2's iPhone list. The
  `device` slot's motion access is `CMPedometer`'s authorization; whether `CMAltimeter` shares it,
  whether either waits for the prompt and what shows it are unverified
  (`notes/M7c-keystore-location.md`). Pressure needs no Android permission; the step sensors take
  the activity recognition group (item 2). Significant motion has no iOS source and stays absent on
  the iPhone (a code in M7c).
- Runtime permissions today: `PackageManager.checkPermission` grants `ACCESS_FINE_LOCATION`,
  `ACCESS_COARSE_LOCATION` and `RECORD_AUDIO` only when `ATL_UGLY_ENABLE_LOCATION` or
  `ATL_UGLY_ENABLE_MICROPHONE` is set, and `Activity.requestPermissions` answers from it with no
  dialog.
- Runtime permissions for the groups Dine handles (location; activity recognition for the step
  sensors; the microphone joins in M7d): `Activity.requestPermissions` shows Android 10's own
  question, per app and group, as a dialog over the activity, and the answer is kept per package in
  the registry until the app is uninstalled. When an app is allowed and the host hasn't answered for
  Dine yet, the `device` slot asks the host (for location on the iPhone, iOS's prompt, shown once;
  for motion, see above); an app never allowed gets nothing. `checkPermission` grants a handled
  permission when the manifest requests it, the kept answer allows it and the
  host's access does. `ACCESS_BACKGROUND_LOCATION` stays denied and is never asked. Apps targeting
  below 23 get Android 10's permission review at their first launch. A revoke in iOS Settings reads
  denied at the next check, and running apps keep running (Android ends them; a code in M7c).
  `desktop-linux`'s host access for location is `ATL_UGLY_ENABLE_LOCATION` (unset: denied).
- Undoing "Deny & don't ask again": a temporary "Reset app permissions" item in Dine's launcher
  clears every app's kept answers, until a per-app permissions screen in the launcher's app info
  replaces it (its tracker code comes with M7c). iOS's answer for Dine stays: iOS has no API to
  reset it.
- Reach: no triage APK asks for a location. AppCompat's `TwilightManager` in accelerometerdemo and
  flower_finder calls `LocationManager` only in night mode AUTO_TIME, which neither app sets (M6c,
  static).
- Done when: headless logs no providers; on the phone Dine's question and then iOS's prompt are
  accepted by hand and a fix arrives.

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

**Status: done (2026-12-06), [M7b](atl-port.md#m7b-the-shell-and-system-slots).** As built:
- The slot: the meson option `system` (`desktop-linux` needs the desktop build, `ios` needs
  `ui=uikit`, `none` builds anywhere and is the headless build's) and
  `dine-atl/src/slots/system.h`: the host clipboard's change count, which grows on every copy or
  clear, Dine's own included; what the clipboard holds, without reading it; a read, which may wait
  for iOS's paste prompt; a write, which returns the count after it. The upcall
  `atl_upcall_clipboard_changed` comes from any thread. The clipboard's calls name no app; the
  keystore's name a package (item 12).
- Java: AOSP 10's `ClipData`, `ClipDescription` and both `ClipboardManager`s
  (`dine-atl/doc/AOSP.md`), one manager per app, and what `coerceToText` needs: `Intent.toUri`, an
  intent's ClipData and typed asset opens of the app's own providers. `android.atl.ATLClipboard`
  plays AOSP's `ClipboardService` for the whole VM: an app's clip reads back whole, intents and
  `content://` URIs included, until the host's count moves; after that a read gets a clip built
  from the host's item (text, HTML, link). A write stores the clip and puts the first item's
  `coerceToText`, its HTML and a link that isn't `content://` on the host. An item holding only an
  intent, or a `content://` URI of the app's own text file, so puts its text form on the host (the
  user's answer: "Keep: their text form goes to the host"); the Intent and URI objects stay in Dine.
- Focus, as AOSP 10's `clipboardAccessAllowed`: a read needs one of the app's activities to have
  window focus, set before `onWindowFocusChanged` (a read inside `onWindowFocusChanged(true)` is
  allowed); without it a read answers null or false and logs `Denying clipboard access to <pkg>,
  application is not in focus neither is a system service for user 0`. A write needs no focus. A
  dialog over the activity keeps reads allowed: ATL's dialogs don't move the activity's focus, and
  AOSP's `isUidFocused` allows a dialog of the same uid. A listener hears each change once, while
  its app has focus; a change made while the app had none is not told later, as in AOSP.
- Shared C (`dine-atl/src/shared/clipboard_service.c`): apps with a listener are watched, the
  upcall posts the count to each watcher's main thread, and an app's end drops its watch.
- `none`: an in-process clipboard and count: a copy pastes in Dine's apps and goes nowhere else.
- `desktop-linux`: the display's GdkClipboard. Its reads are asynchronous while the Java calls are
  synchronous, so the backend keeps a mirror (text, HTML, URI list), refreshed on the clipboard's
  `changed`, and moves the count when a refresh lands; the first fill calls no upcall. The backend
  starts when an app's ClipboardManager is made: a read before the first refresh lands answers
  empty. A write sets a content provider of the three types.
- `ios`: UIPasteboard's first item (plain text in its UTF-8, plain, text or UTF-16 type, HTML, a
  URL) and its `changeCount`; what it holds comes from `pasteboardTypes`, which shows no prompt.
  Every call runs on the calling Android thread: on iOS 27.2.1 the count, the types and Dine's own
  copy read there with no prompt. Dine's own writes post `UIPasteboardChangedNotification` inside
  the call; other apps' copies post nothing, so the backend also calls the upcall when Dine becomes
  active and shared code compares the count.
- On the iPhone 13 by hand (iOS 27.2.1): Dine's text, link and HTML paste in Notes; a copy in Notes
  is heard on the return to Dine. The first read of it shows iOS's paste prompt ("Dine quiere pegar
  desde Notas", "Permitir pegar" / "No permitir pegar"), drawn outside the app: the reading thread
  waits while UIKit's thread runs on. After an allow, reads of the same copy don't ask, and the next
  copy asks again; a denial
  reads nothing and the next read asks again. Notes' copies carry its whole HTML document beside
  the text; a link copied in Notes reads as text, HTML and the URI. Settings > Apps > Dine shows
  "Paste from Other Apps" ("Preguntar") only after the first prompt.
- On gtk by hand (WSLg): Dine's text and HTML paste in Notepad, and Notepad's copy pastes in Dine,
  also one made while Dine's window was unfocused, read after the click on Paste focused it.
- Copy and paste in text fields belong to the ui slot (M4c): the toolkit's own Copy reaches the
  same host clipboard, moves the count and reaches the app's listeners.
- Tests: the `system` APK (`dine-atl/tests/interpreter/apks/system/`, rows `system:main` on headless
  and gtk, `system:main-ios`; its `ByHandActivity` behind the "system by hand" tile); the framework
  suite `system`; native `system-none` and `system-hooks`. A test host clipboard
  (`ATLTestHooks.takeClipboard`, `hostCopy`, `hostItem`) stands for another app's copies on every
  target.
- Differs from M7b's plan: the `none` log helper is `dine-atl/src/backends/none_log.c`, which the
  `device`, `system` and `shell` `none` backends share; the iOS read takes the plain, text and
  UTF-16 text types too; on gtk the framework's moved-to-the-back test asserts nothing (gtk's host
  can't move a task to the back), so that rule is checked on headless only.
- Open: [ATL-208](bug-tracker.md#atl-208) (glib posts seen out of order),
  [ATL-221](bug-tracker.md#atl-221) (a gtk listener call with no copy),
  [ATL-231](bug-tracker.md#atl-231) (modified UTF-8 in the glue), the unchecked parts in
  [ATL-228](general-todo.md#atl-228).
- Done when: headless sets a clip, reads it back whole and gets the change listener once; a test
  hook's outside copy reaches a focused app's listener and not one moved to the back; on the phone
  an app reads back its own clip; by hand on the phone and on gtk, text, a link and HTML copied in
  an Android app paste in another app, and back.

### 12. Keystore

- Today: `security/android_security_keystore_AndroidKeyStore.c` keeps keys in libsecret; Context's
  static block registers the `AndroidKeyStore` provider.
- The slot keeps opaque key blobs per package and alias (put; get, with the creation time; delete;
  the aliases; clear a package), so its calls name a package, where the clipboard's name none. The
  crypto stays in Java on BouncyCastle. Uninstalling a package, and installing one that has no
  registry row, clears its keys.
- Java: AOSP 10's provider layout. `AndroidKeyStore` serves KeyStore and KeyGenerator; a second
  provider, just before BouncyCastle, serves Cipher and Mac for keystore keys only. Keys are not
  extractable (`getEncoded()` null), and AES/GCM encryption without an IV gets a 12-byte one, as on
  Android. Key types: AES (GCM, CBC, CTR, ECB) and HMAC (SHA-1, SHA-224 to SHA-512). Purposes and
  block modes are not enforced; RSA, EC and `KeyInfo` get codes in M7c.
- `desktop-linux`: libsecret under a schema named after the package (the gtk app id, as today), so
  the keys today's gtk build stored stay readable.
- `none`: keys in memory per package for the life of the process.
- `ios`: the Keychain: generic passwords, service `dine.keystore.<package>`, account the alias,
  accessible after first unlock, this device only.
- Done when: headless generates an AES key and encrypts and decrypts with it; on the phone the key
  survives a relaunch (by hand).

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
  `WallpaperManager` has `getInstance` and `setBitmap`, no `isSetWallpaperAllowed` and no
  `"wallpaper"` system service.
- The slot: whether setting the wallpaper is allowed, and a set from a PNG (the shared glue encodes
  the bitmap). Java gains `isSetWallpaperAllowed`, `isWallpaperSupported`,
  `getSystemService("wallpaper")` and AOSP 10's `SET_WALLPAPER` check on the setters.
- `desktop-linux`: the portal, as today.
- `none`: `isSetWallpaperAllowed` false; `setBitmap` logs and does nothing.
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
  headless and iOS; `sendBroadcast` calls it too. `PackageManager.queryBroadcastReceivers` answers
  a UnifiedPush REGISTER query with a fake distributor on every build.
- The slot: whether the host has push, exporting a package's connector, registering a token. A new
  endpoint and a message come back as upcalls posted to the app's main thread, where Java sends
  today's broadcasts. The fake distributor answers only when the slot has push.
- `desktop-linux`: today's D-Bus connector.
- `none`: no push. Apps find no UnifiedPush distributor, and a registration sent anyway gets no
  message, as on Android without a distributor app.
- `ios`: as `none`. iOS has no UnifiedPush distributor, and APNs needs a paid developer account
  (iOS knowledge, `notes/background-tasks.md`).
- Done when: headless and the phone find no distributor, and a registration sent anyway gets no
  message.

## The `shell` slot

### 18. Open links and files

**Status: done (2026-12-06), [M7b](atl-port.md#m7b-the-shell-and-system-slots).** As built:
- The slot: the meson option `shell` (`desktop-linux` needs the desktop build, `ios` needs
  `ui=uikit`, `none` builds anywhere and is the headless build's) and
  `dine-atl/src/slots/shell.h`. Its queries take any thread; the calls that show something take the
  app and run on its Android main thread, and don't wait for what they open. The ui slot's
  `ui_window_host_view` gives the backends the platform view of an app's window (gtk its
  GtkWindow, uikit the surface UIView, headless NULL) to present over.
- Matching: AOSP 10's `IntentFilter` and `PatternMatcher`, `Intent.resolveType` and `parseIntent`'s
  `<data>`, priority and autoVerify ([ATL-34](bug-tracker.md#atl-34), fixed). PackageManager queries
  and broadcasts match with the type a typeless `content://` URI's provider gives; a PackageManager
  asks the providers of the app it belongs to, so one from a package context of another package sees
  none unless that package runs. `Intent.setData` and `setType` clear each other, as AOSP 10. Stored
  package rows parse again once (parse version 2; checked on Linux). `hasDefault`, `autoVerify` and
  `order` are parsed and kept; nothing reads them.
- The host's entries are activities of package `atl` (`android.atl.ATLShell`). `atl.browser` takes
  VIEW, SENDTO and DIAL with DEFAULT and BROWSABLE for each scheme `shell_opens_scheme` accepts,
  and a typed http(s) VIEW through AOSP 10 Browser2's typed filter (text/html, text/plain,
  application/xhtml+xml, application/vnd.wap.xhtml+xml); CALL is left out (AOSP needs CALL_PHONE).
  `atl.viewer` takes VIEW of `file` and `content` data, typed or not, while `shell_opens_files`.
  Both sort after every package's entries; `atl.share` and `atl.picker` sort first (items 19 and
  20).
- One start path, `ContextImpl.atlStartActivity`, serves `startActivity` and
  `startActivityForResult`: the installer's UI first; a chooser unwrapped (`resolveActivity`
  answers null for a hand-built one: [ATL-230](bug-tracker.md#atl-230)); an explicit component
  checked against the package's declared activities (AOSP's "Unable to find explicit activity class
  …; have you declared this activity in your AndroidManifest.xml?"), an `<activity-alias>` starting
  its target; an implicit intent resolved with MATCH_DEFAULT_ONLY to the first entry it can start,
  the caller's own package's or a host entry. `resolveActivity` also lists another package's entry,
  which a start skips until multi-app MA7; an explicit start into another installed package is
  [ATL-217](bug-tracker.md#atl-217). An intent nothing starts throws `ActivityNotFoundException("No
  Activity found to handle " + intent)`, and `PendingIntent.send` throws `CanceledException`, as
  AOSP 10. A negative request code asks for no result; a result from `atl.browser`, `atl.viewer` or
  `atl.share` is RESULT_CANCELED, posted (`atl.picker` answers with the pick).
- A file reaches the host as a path: shared Java opens the app's URI, and shared C gives the path
  of the file its fd is open on (`atl_fd_path`), else the stream is copied, off the main thread,
  to `<cache dir>/atl-shell/<display name>` ([ATL-219](bug-tracker.md#atl-219)). A `file://` VIEW
  goes to `atl.viewer`: AOSP 10 throws `FileUriExposedException` there for an app targeting 24 or
  later, ATL doesn't. A SENDTO's extras don't reach the host
  ([ATL-212](bug-tracker.md#atl-212)).
- Another app's service: host.h's `host_starts_external_services` and
  `host_start_external_service(app, intent)`, both on any thread. gtk answers whether the session
  bus connects and sends the D-Bus `startService` action; cli and embedded answer false and send
  nothing. `startService` of another package returns null on every build (AOSP returns the
  service's name); GCM's `bindService` answers false where the host starts no service, as AOSP 10.
  The GVariant intent helpers (`intents.c`) and the parcel natives sit in the gtk host backend
  (`dine-atl/src/backends/host/gtk/`), which notifications and the gtk executable's actions reach
  in the `.so`. gtk's D-Bus runs are [ATL-173](general-todo.md#atl-173); the helpers' local refs
  [ATL-220](bug-tracker.md#atl-220).
- `none`: opens nothing: a link or file the app doesn't take itself throws
  `ActivityNotFoundException`, Android's answer when nothing handles an intent.
- `desktop-linux`: GIO's default handler for a scheme decides whether the host opens it; libportal's
  `xdp_portal_open_uri` opens links, and files through the portal's OpenFile with an fd. By hand: a
  link from the gtk target started Chromium through the portal (on WSLg's display); on WSLg a file
  of the app's own opened the portal's "Open With" chooser, and Text Editor showed it. The portal's
  processes run without DISPLAY or WAYLAND_DISPLAY: GTK apps reach WSLg's default display, Firefox
  starts on none.
- `ios`: `openURL:options:completionHandler:` for http, https, mailto, tel, sms, facetime and
  facetime-audio; any other scheme throws `ActivityNotFoundException` at once. Files open in
  UIDocumentInteractionController's Open-In menu over the app's container; an app with no window
  offers nothing and logs it. On the phone by hand: Safari opened an https link, and Open-In to
  Notes made a note with the file attached.
- Tests: the `shell` APK (`dine-atl/tests/interpreter/apks/shell/`, rows `shell:main` on headless
  and gtk, `shell:main-ios`, `shell:service` on headless, `shell:service-gtk`; its
  `ByHandActivity` behind the "shell by hand" tile); the framework suites `intents` (CTS's
  IntentFilterTest and PatternMatcherTest, a manifest's filters, typed broadcasts) and `shell`;
  native `shell-none`, `shell-hooks` and `shell-fd-path`. A test shell
  (`ATLTestHooks.takeShell`) answers the queries and logs the calls in place of the machine.
- Differs from M7b's plan: `atl.browser` takes SENDTO and DIAL and typed http(s) too (VIEW alone
  would make `SENDTO mailto:` and `DIAL tel:` throw); host.h has a query and a send that returns
  nothing, since `bindService` answers before its request goes; iOS opens the seven schemes above;
  on iOS a file of an app with no window is logged and offered nothing
  (`dine-atl/src/backends/shell/ios/open.m` `shell_open_file`), where the plan sent it to iOS (a
  link still goes).
- Done when: headless gets the exception for an https and a `market:` link and opens an own-scheme
  link in the app, and `resolveActivity` agrees with each; on the phone Safari opens an https link
  (by hand).

### 19. Share

**Status: done (2026-12-06), [M7b](atl-port.md#m7b-the-shell-and-system-slots).** As built:
- `shell.h`: `shell_shares` (any thread) and `shell_share(app, share)`: text, subject and files,
  each a path, a display name and a MIME type or NULL; nothing comes back to the app. The backend
  logs `shell: share shown` and `shell: share dismissed <how>`.
- `atl.share` takes SEND and SEND_MULTIPLE, typed or not, with DEFAULT and BROWSABLE, while
  `shell_shares`, and sorts before the app's own targets: the host's sheet plays Android's chooser,
  and an app that is its own SEND target still reaches it. ATL unwraps `Intent.createChooser`.
  Shared Java hands the backend EXTRA_TEXT (a CharSequence, or SEND_MULTIPLE's list joined by
  newlines), EXTRA_SUBJECT and EXTRA_STREAM. Each stream goes as item 18's files do; a name taken
  twice in one share becomes `name (1).ext`, and a stream that doesn't open is left out. A file's
  MIME type is its provider's, else the intent's when it has no `*`; its display name is the
  provider's `_display_name`, else the URI's last segment. A share with no text and no file shows
  nothing and logs `nothing to share in <intent>`.
- `none`: `ActivityNotFoundException`.
- `desktop-linux`: a GtkAlertDialog over the app's window: Cancel, Copy, Email. Copy puts the text
  and the files (a GdkFileList) on the display's GdkClipboard, as a host app's Copy does; Email
  composes through libportal's `xdp_portal_compose_email` with the files attached. By hand on WSLg:
  a shared text's Copy pasted in Notepad; a shared file's Copy pasted its path as text in Notepad
  and nothing in Explorer or Thunar ([ATL-224](bug-tracker.md#atl-224)); Email made the portal
  start Firefox, the mailto default, which found no display, so no mail showed.
- `ios`: UIActivityViewController over the app's container with the text and file URLs (the
  subject for Mail, each file's UTType from its MIME type). `excludedActivityTypes` holds Save Image
  (`UIActivityTypeSaveToCameraRoll`), which needs `NSPhotoLibraryAddUsageDescription`, until M7c's
  Info.plist merge ([ATL-218](general-todo.md#atl-218)). An app with no window shows no sheet and
  logs `shell: share not shown: the app has no window`. On the phone by hand: Copy, then paste in
  Notes; Save to Files saved a shared file; Save Image is not in the full list behind "Ver más";
  Assign to Contact opens its contact picker, whose Cancel returns to the sheet with Dine up. The
  sheet shows a file under its base name, not the provider's display name
  ([ATL-227](bug-tracker.md#atl-227)), and in English on a Spanish phone
  ([DINE-17](bug-tracker.md#dine-17)).
- The sheet runs out of process: `dbg ui ls` sees only its `dismiss popup` element, which
  `dbg ui activate` closes; `dbg ui back` over an app closes the app's container and the sheet with
  it. Both end as `dismissed cancel`: the completion handler runs on a dismissal from outside.
- Tests: `shell:main`'s share sections (headless, gtk), the framework suite `shell`, the native
  `shell-hooks` and `shell-none`, and `shell:sheet-ios` (the sheet shown, closed through its
  dimming view, closed with the container on Back).
- Differs from M7b's plan: `atl.share` takes an untyped SEND too, as Android's chooser does; only
  Save Image is excluded, since Assign to Contact ran with no privacy key in the user's check.
- Done when: headless gets the exception; a test hook sees the text, subject and files the app
  shared; on the phone the log shows the sheet shown and dismissed, and its contents are checked
  by hand.

### 20. File picker

**Status: done (2026-12-06), [M7b](atl-port.md#m7b-the-shell-and-system-slots).** As built:
- `shell.h`: `shell_pick(app, request, kind, mimes, n_mimes, name, multiple)` with the kinds
  `SHELL_PICK_OPEN` and `SHELL_PICK_CREATE` (Java's `ATLShell.PICK_OPEN` and `PICK_CREATE`, checked
  against the enum when the glue compiles); one answer, `atl_upcall_shell_picked(request, files,
  n)` from any thread, n 0 for a cancel, also when nothing shows; `shell_release(token)` gives back
  a file's access. Shared C (`dine-atl/src/shared/picked_files.c`) keeps the requests and grants,
  posts each answer to the asking app's main thread once, and at an app's end drops its requests
  and releases its grants' tokens.
- `atl.picker` takes DocumentsUI PickActivity's filters: OPEN_DOCUMENT, GET_CONTENT and
  CREATE_DOCUMENT with DEFAULT, OPENABLE and `*/*`; OPEN_DOCUMENT_TREE with DEFAULT. It sorts before
  an app's own picker; a document action with no MIME type throws `ActivityNotFoundException`, as on
  Android. The types asked are EXTRA_MIME_TYPES, else the intent's type. The result reaches
  `dispatchActivityResult` posted, also when the caller was recreated meanwhile, and is AOSP 10
  DocumentsUI's: one file as data, several as a ClipData only; GET_CONTENT grants read, the other
  actions read, write and persistable. OPEN_DOCUMENT_TREE answers `RESULT_CANCELED` on every build
  with a warning naming [ATL-103](general-todo.md#atl-103). `ATLMediaContentProvider` picks one file
  through the same call, and a cancelled pick answers a null cursor; its wait is
  [ATL-213](bug-tracker.md#atl-213).
- `ATLPickedFiles` (`content://atl.picked/<grant>/<display name>`, one per app beside `media`):
  grant ids start from the realtime clock in microseconds, so a URI kept from an earlier run opens
  nothing in the next. Only the grant's app opens it, in its modes; another URI is denied with AOSP
  10's `SecurityException` for a provider that wants MANAGE_DOCUMENTS, and insert, update and delete
  answer `UnsupportedOperationException`. `query` answers `_display_name`, `_size` and `mime_type`;
  `getType` the MIME lookup (item 21), null for another app's grant, where AOSP gives any caller the
  type. `ContentResolver`'s `takePersistableUriPermission`, `releasePersistableUriPermission` and
  `getPersistedUriPermissions` work as AOSP 10's (`UriPermission`, the flags check and its
  messages); a grant lasts for the app's life, persisted or not ([ATL-215](general-todo.md#atl-215):
  across a relaunch). An app passing a picked URI to another app:
  [ATL-223](general-todo.md#atl-223). The Bundle `query` reaches the app's providers.
- `desktop-linux`: GtkFileDialog open, open-multiple and save over the app's window. By hand on
  WSLg: a picked mp4 read whole, and a save made `dine.txt`.
- `none`: `RESULT_CANCELED`, each pick answered in its call.
- `ios`: UIDocumentPickerViewController in place (`asCopy:NO`, the MIME types as UTTypes), each
  file's security scope held until its token goes. CREATE picks a folder and makes the file there,
  `name (1)` and so on when the name is taken. A picker nobody answers answers cancelled when it is
  deallocated. On the phone by hand: picks from iCloud Drive and On My iPhone read, a not-downloaded
  iCloud Drive file included (read whole, with no NSFileCoordinator); creates in both made the file,
  `dine (1).txt` where a `dine.txt` was.
- The picker runs out of process: `dbg ui ls` sees only a Cancel element of it, which
  `dbg ui activate` and taps don't reach; `dbg ui back` closes the app's container and the picker
  with it, and the pick ends cancelled. The backend logs `shell: pick shown` and
  `shell: pick dismissed <picked n|cancel|gone|failed>`; `gone` is a picker taken down with no
  delegate call (its container or a dialog under it closed).
- Tests: `shell:main`'s pick sections (headless, gtk; a test shell answers with the app's files),
  `shell:main-ios`, `shell:picker-ios` (the picker shown and closed with the container on Back); the
  framework suite `shell`; native `shell-picked-files`, `shell-hooks`, `shell-none`.
- Differs from M7b's plan: the result Intent is DocumentsUI's at the tag (the plan had data and a
  ClipData for several); the upcall has no status; Java keeps the requests in one static table
  keyed by request id, where the plan put them on `ATLLoadedApp`. Only an instrumentation run's
  end (`ATLLoadedApp.end`) drops an app's entries there; an app that ends by finishing its last
  activity leaves them ([ATL-229](bug-tracker.md#atl-229)).
- Done when: headless gets `RESULT_CANCELED`; picks driven by a test hook give the app a
  `content://atl.picked/` URI it reads; on the phone the log shows the picker shown and dismissed,
  and a file picked by hand is read.

### 21. MIME lookup

**Status: done (2026-12-06), [M7b](atl-port.md#m7b-the-shell-and-system-slots).** As built:
- `shell.h`: `shell_mime_of(path, &mime)`, any thread: false when the host has no type registry;
  true with NULL for a type the registry doesn't know. `ATLPickedFiles` answers `getType` and its
  `mime_type` column with it, and with `MimeTypeMap` by extension when it answers false.
- `MimeTypeMap` is AOSP 10's on libcore's `MimeUtils`, without `remapGenericMimeType`. A query of
  a `file://` URI answers null, as in AOSP 10. Display names are base names in every build.
- `desktop-linux`: GIO's content type of the file (GIO also reads its content), as a MIME type;
  unknown is NULL. A just-created empty file reads as `application/x-zerosize`.
- `none`: no type registry: shared Java answers through `MimeTypeMap`.
- `ios`: the UTType of the extension, its preferred MIME type.
- Neither GIO on this machine nor UTType on iOS 27.2.1 knows `.cdy`, which `MimeTypeMap` maps to
  `application/vnd.cinderella`: `shell:main` and `shell:main-ios` tell the registry's null from
  `MimeTypeMap`'s answer by it.
- Done when: headless and the phone answer `image/png` for a .png, `text/plain` for a .txt, null
  for an unknown extension, and the display names.

## Later

- Battery: a `device` item, not planned yet.
- Wake locks: [ATL-184](general-todo.md#atl-184).
- MIME lookup by a sniffer of its own: magic bytes and the extension, maybe more on iOS.
