# Platform features

M7 of `notes/atl-port.md`, except notifications, media session, downloads and jobs: they need
parts of M8 and are its stage M8f. A platform feature is an Android API whose implementation calls
the host platform: hardware such as sensors, the vibrator and location; sound and video; state and
work the OS keeps or runs for apps, such as the clipboard, notifications and the schedulers for
background work (jobs, alarms); and the host's other apps, reached to open a link or a file or to
share. Android's `Service` components, the code an app runs in the background, are not platform
features: the jobs item maps foreground services to iOS, and starting apps as services is
`notes/service-management/proposal.md`.

ATL implements platform features with Linux desktop code (GTK, D-Bus portals, ALSA, libsecret,
sysfs) that only the gtk build has; headless and iOS builds throw `UnsatisfiedLinkError` when an
app reaches it. Each feature moves behind its slot in an item of its own; `notes/atl-port.md` M7
groups the items into stages M7a to M7e. Item 1 builds the `device` slot and its test APK, and
every later `device` item adds its feature's section to that APK. The first item of each other slot
builds that slot and settles which test APK and runners its items use. Slot rules
and the milestone rule are in `notes/atl-port.md`; what iOS runs while Dine is in the background is
in `notes/background-tasks.md`; M7a's plan (the `device` interface, the shared services, the
backends and the tests) is `notes/M7-base.md`.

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
  - `system`: meson requires `host=gtk` (the GApplication behind notifications). Downloads and
    jobs share one in-process source with `none`.
  - `media`: meson requires `host=gtk` (MPRIS is exported under a session-bus name that
    `app/android_app_NotificationManager.c` owns). The slot's C prefix is its first item's
    choice: `media_` meets the NDK's `media_status_t` (`dine-atl/src/libandroid/media.c`).
  - `shell`: its first item settles what meson requires; today's file picker and share dialog are
    GTK.
- `none` answers what Android answers when the hardware or feature is absent, where Android has
  such an answer. It logs `<slot>: none <feature> <call>` once per process for each feature and
  call, so a triage still sees what an app asked for.
- `ios`: a call that must return at once (`hasVibrator`, `getActiveNetworkInfo`, `hasPrimaryClip`)
  reads a mirror the backend keeps current, or waits for UIKit's thread with `dispatch_sync`, as
  text measurement does. UIKit's thread never waits for an Android one. Results reach the Android
  main thread through `loop_main_post`, except `device`'s events, which its delivery thread sends to
  the listener's Handler, else the app's main looper (`notes/M7-base.md`). Which thread each
  framework needs is checked in its item.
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

- The slot: the meson option `device`, `dine-atl/src/slots/device.h`,
  `dine-atl/src/backends/device/{desktop-linux,none,ios}/`, the shared services in front of it
  (event delivery and the sensor, vibrator and connectivity services, Android's system_server
  role), and the `none` log line, `device: none <feature> <call>`.
- The APK: `dine-atl/tests/interpreter/apks/device/` (package `dev.dine.device`), built by
  `tests/harness/apk.py`. One activity runs each feature's section in order, logs
  `device: <feature> <step> <result>` and ends with `device done`.
- Runners: an interpreter suite module (`dine-atl/tests/interpreter/device.py`; rows
  `device:main` on headless and gtk, `device:main-ios` on the phone); the APK in `out/tests/apks`
  from `build-ios-dev.sh` (its list), an AtlView tile.
- Done when: the APK logs `device done` on headless, gtk and the phone, with no feature sections
  yet.

### 2. Sensors

- Today: `sensors/android_hardware_SensorManager.c` polls sysfs IIO from a glib timeout. In Java,
  `getDefaultSensor` always returns a Sensor, the 4-argument `registerListener` returns true and
  never calls back, and the 3-argument one serves TYPE_ORIENTATION from
  `LocationManager.requestLocationUpdates` (the bearing).
- `none`: `getDefaultSensor` null and an empty sensor list, as on a device without sensors.
- `ios`: CoreMotion. Orientation comes from the device attitude, so sensors don't wait for the
  location item; whether `desktop-linux` keeps the bearing route is decided here.
- Reach: accelerometerdemo's `MainActivity.initViews`, from `onCreate`, calls `getDefaultSensor`
  and the 3-argument `registerListener` for TYPE_ACCELEROMETER. On headless (`none`) and on gtk
  on a PC without an IIO accelerometer, `getDefaultSensor` is null and Kotlin's null check in
  `initViews` throws: the apps row `accelerometer` is an expected fail on both; a machine with one
  should pass on gtk (untested).
- Done when: headless logs no sensors; the phone logs accelerometer readings.

### 3. Vibrator

- Today: on gtk `src/api-impl-jni/android_os_Vibrator.c` finds a vibra device through gudev
  (feedbackd's `FEEDBACKD_TYPE=vibra`) and plays evdev force feedback; the headless and iOS
  builds take a no-op stub, `src/shared/android_os_Vibrator.c` (Gravity Defied's keypad calls
  `View.performHapticFeedback`, which creates a Vibrator; a missing native threw out of its touch
  listener). `Vibrator.hasVibrator` is hardcoded true.
- Rework both completely if needed: the stub goes, and where `View.performHapticFeedback` goes
  (today `vibrate(10)`) is decided here; it draws nothing, so not the ui slot.
- `none`: `hasVibrator` false; `vibrate` does nothing.
- `ios`: haptics, Core Haptics for durations and patterns.
- Reach (M6c, headless): multitouch's `MultiTouch.onTouchEvent` calls `Vibrator.vibrate`, and
  Gravity Defied's keypad (`KeyboardController.press`) calls `View.performHapticFeedback` with
  "Vibrate on touch" on, its default (`tap 8` on the keypad). A first touch in either resolves
  `Vibrator.native_constructor`, which multitouch builds only in the branch that calls `vibrate`
  next; the stub's -1 sends `vibrate` to a `Slog.v` line, which the log doesn't show.
- Done when: headless logs `hasVibrator` false; on the phone a 100 ms vibrate is felt (by hand).

### 4. Connectivity

- Today: `net/android_net_ConnectivityManager.c` answers from GNetworkMonitor: network available,
  metered, and `registerNetworkCallback`.
- `none`: a connected, unmetered network, so apps don't refuse to load.
- `ios`: NWPathMonitor, mirrored for the synchronous calls.
- Reach: Gravity Defied calls it only in `Helpers.isOnline`, whose callers are its level-download
  paths (`LevelsManager.downloadLevel`, `DownloadLevelsMenuScreen`, `WaitForNetworkConnection`);
  compose_demo's image loader references it (static reads). On headless `Mods>`, `Download mods>`
  throws `UnsatisfiedLinkError` for `nativeGetNetworkAvailable` from `getActiveNetworkInfo` in
  `DownloadLevelsMenuScreen.checkNetwork`; the touch listener's caller clears it and the screen
  stays empty. On gtk in a network namespace with no network, the same step shows `Waiting for
  network connection…` (M6c). Past it come `API.getLevels` (apache `DefaultHttpClient`) and a
  level's `DownloadFile` (`URL.openConnection`) to `http://gdtr.net/`, not run.
- Done when: headless logs a connected network and a callback; on the phone the network state
  follows Wi-Fi going off and on (by hand).

### 5. Location

- Today: `location/android_location_LocationManager.c` uses libportal's location portal, off
  unless `ATL_UGLY_ENABLE_LOCATION` is set. `LocationManager` names its provider `"xdgportal"`;
  the name comes from the `device` slot instead (the Java table's row in `notes/atl-port.md`).
  Sensors' TYPE_ORIENTATION uses location today.
- `none`: no providers, `getLastKnownLocation` null, every provider disabled.
- `ios`: CoreLocation, with the iOS permission prompt and a usage string in Info.plist (the merge
  below).
- Info.plist keys: `apps/Dine/xtool.yml`'s `infoPath` is accord's partial plist (icons, accent
  color), with no place for other keys. Usage strings (location, microphone), background modes
  and task identifiers (jobs, M8d) and document types (M8a) need keys merged into it. The merge
  comes with this item, its first user: no M7a feature needs a key (`CMMotionManager` has no
  authorization API).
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
  Java `getPrimaryClip` returns null, `hasPrimaryClip` false, and the change listeners do nothing.
  GdkClipboard reads are asynchronous while the Java calls are synchronous, so `desktop-linux`
  keeps a mirror of the system clipboard.
- `none`: an in-process clipboard: a copy pastes in Dine's apps and goes nowhere else.
- `ios`: UIPasteboard. `hasPrimaryClip` comes from `hasStrings`, which shows no prompt (iOS
  knowledge), and the contents are read only for a paste. Whether iOS 27 prompts when a sideloaded
  app reads another app's copy without a paste action is unverified.
- Copy and paste work as in a native app on iOS and gtk: select text, Copy from the system menu,
  paste in another app, and the other way round; an app's own Copy button reaches the same
  pasteboard. The selection and the edit menu belong to the ui slot (M4c).
- Done when: headless sets a clip, reads it back and gets the change listener; by hand on the
  phone and on gtk, text copied in an Android app pastes in another app, and back.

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
  connector and registers with a distributor). Context's static block calls it for an app with a
  UnifiedPush receiver, so such an app throws before any UI on headless and iOS; `sendBroadcast`
  calls it too.
- `none`: registration never completes, as on Android without a distributor app.
- `ios`: as `none`. iOS has no UnifiedPush distributor, and APNs needs a paid developer account
  (iOS knowledge, `notes/background-tasks.md`).
- Done when: headless and the phone register and get no message.

## The `shell` slot

### 18. Open links and files

- Today: `Activity.nativeOpenURI` opens a URI through libportal's OpenURI, `Context.nativeOpenFile`
  opens a file in another app, and `nativeStartExternalService` starts another ATL app's service
  over D-Bus (`content/android_content_Context.c`). The GVariant intent helpers in legacy
  `gtk_util.c` and the GVariant parcels move to `shell`'s `desktop-linux` here; notifications
  (`system`) and the gtk host's actions use them too, so this item settles where they live.
- `none`: `ActivityNotFoundException`, Android's answer when nothing handles an intent.
- `ios`: `UIApplication.open` for links, the open-in sheet (UIDocumentInteractionController) for
  files; another app's service stays `none` until multi-app MA7 (calls between apps through the
  `ipc` slot; on Linux its `unix` backend, with the D-Bus intent API kept as the desktop's entry,
  `notes/multi-app-support/design.md`).
- This item settles the Java table's "external intents sent over D-Bus" row in
  `notes/atl-port.md`.
- Done when: headless gets the exception for an https link; on the phone Safari opens it (by hand).

### 19. Share

- Today: ACTION_SEND goes to `nativeShareFile` (`content/android_content_Context.c`), a GTK dialog
  that offers the Email portal (`org.freedesktop.portal.Email`) and a Copy button.
- `none`: `ActivityNotFoundException`.
- `ios`: the share sheet (UIActivityViewController): Mail, Copy and other apps.
- Done when: headless gets the exception; on the phone the share sheet shows in `dbg ui ls` and
  closes.

### 20. File picker

- Today: `Activity.nativeFileChooser` (`app/android_app_Activity.c`) opens a GtkFileDialog, and
  `Activity` passes `GTK_FILE_CHOOSER_ACTION_*` ints (open, save, select folder).
  `content/android_atl_ATLMediaContentProvider.c` opens a GtkFileDialog to pick a media folder.
- ACTION_OPEN_DOCUMENT, ACTION_GET_CONTENT, ACTION_CREATE_DOCUMENT and ACTION_OPEN_DOCUMENT_TREE
  become neutral request kinds in place of the ints (the Java table's row in `notes/atl-port.md`).
- `none`: `RESULT_CANCELED`.
- `ios`: UIDocumentPickerViewController; the picked file reaches the app as a content URI.
- Done when: headless gets `RESULT_CANCELED`; on the phone the picker shows in `dbg ui ls`, and a
  file picked by hand is read.

### 21. MIME lookup

- Today: `content/android_content_ContentResolver.c` (`native_query_file_info`) answers a file's
  MIME type and `_display_name` from GIO. `MimeTypeMap` is a plain Java table.
- `none`: the type from the extension through `MimeTypeMap`; the display name is the file's base
  name.
- `ios`: UTType from the extension; the base name.
- Done when: headless and the phone answer `image/png` for a .png, `text/plain` for a .txt, null
  for an unknown extension, and the display names.

## Later

- Battery: a `device` item, not planned yet.
- Wake locks: [ATL-184](general-todo.md#atl-184).
- MIME lookup by a sniffer of its own: magic bytes and the extension, maybe more on iOS.
