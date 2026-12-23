# Platform features

:=atl-port::M7=: of `notes/atl-port.md`, except notifications, media session, downloads and jobs: they need
parts of :=atl-port::M8=: and are its stage :=atl-port::M8f=:. A platform feature is an Android API whose implementation calls
the host platform: hardware such as sensors, the vibrator and location; sound and video; state and
work the OS keeps or runs for apps, such as the clipboard, notifications and the schedulers for
background work (jobs, alarms); and the host's other apps, reached to open a link or a file or to
share. Android's `Service` components, the code an app runs in the background, are not platform
features: the jobs item maps foreground services to iOS, and starting apps as services is
`notes/service-management/proposal.md`.

Outside the items done (sensors, the vibrator, connectivity, location, the clipboard, the keystore,
the wallpaper and push stubs, speech, and the `shell` slot's),
ATL implements platform features with Linux desktop code (GTK, D-Bus portals, ALSA, libsecret) that
only the gtk build has; headless and iOS builds throw `UnsatisfiedLinkError` when an app reaches it, except notifications, which
do nothing there, and MediaCodec, which throws `IOException` (:=general-todo::ATL-302=:).
Each feature moves behind its slot in an item of its own; built items are in
`notes/done/platform-features.md`; :=atl-port::M7=: groups the items
into stages :=atl-port::M7a=: to :=atl-port::M7e=:. Item :=platform-features::1=: builds the `device` slot and its test APK, and every later `device`
item adds its feature's section to that APK. The first item of each other slot builds that slot and
settles which test APK and runners its items use. Slot rules and the milestone rule are in
`notes/atl-port.md`; what iOS runs while Dine is in the background is in
`notes/background-tasks.md`; :=atl-port::M7a=:'s plan (the `device` interface, the shared services, the backends
and the tests) is `notes/done/M7a.md`, :=atl-port::M7b=:'s (the `shell` and `system` slots) is
`notes/done/M7b.md`, :=atl-port::M7c=:'s (keystore, location, runtime permissions, the motion sensors) is
`notes/done/M7c.md`.

## Slots

An app reaches platform features through system services (`Context.getSystemService`) and intents.
Behind them AOSP has four kinds of provider: hardware a system service drives through a HAL; media
pipelines; state or work the OS keeps or runs for apps; other apps reached by intents (the browser,
viewers, the chooser, DocumentsUI). ATL puts the host platform in place of Android's system_server,
HALs and system apps, with one slot per kind:

| Slot | Rule | Items |
|---|---|---|
| `device` | the machine itself: what it senses, what it actuates, its links, its power; the same for every app | sensors, vibrator (with haptics), connectivity, location; later battery |
| `media` | sound and video pipelines sharing one audio session | audio output, microphone, speech, media playback, media codecs, media session |
| `system` | what the OS keeps or runs on an app's behalf | state: clipboard, keystore, notifications, wallpaper; work: jobs, alarms, foreground services, downloads, push |
| `shell` | the host's other apps and its file-type registry | open links and files, share, file picker, MIME lookup (the registry that decides which app opens what) |

- Each slot has one meson option with the backends `desktop-linux`, `ios` and `none`; a build
  selects one backend per slot.
- A slot comes with its first item ("How the interface grows" in `notes/atl-port.md`): `device` in
  :=atl-port::M7a=:, `system` and `shell` in :=atl-port::M7b=:, `media` in :=atl-port::M7d=:.
- Runtime permissions have no slot: the grant table (kept per package in the registry) and
  Android's question stay in shared Java (`android.atl.ATLPermissions`), and the `device` slot
  reports and asks the host's access for each permission group Dine handles (location and activity
  recognition; the microphone joins in :=atl-port::M7d=:). A handled permission reads granted only when both
  allow it; as built: the location item.
- Keep-screen-on and brightness stay in `host` (window attributes in Android); toast stays in `ui`
  (it draws).
- Wake locks: :=general-todo::ATL-184=: decides between the host's idle timer and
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
  - `media`: meson requires the desktop build, `ui=gtk`. Its C prefix is `media_`: libandroid's
    own `media_status_t` is a typedef in `dine-atl/src/libandroid/media.c`, and no slot function is
    named `media_status*`.
  - `shell`: meson requires the desktop build, `ui=gtk` (GtkFileDialog, the share dialog, GIO and
    libportal).
- `none` answers what Android answers when the hardware or feature is absent, where Android has
  such an answer. It logs `<slot>: none <feature> <call>` once per process for each feature and
  call, so a triage still sees what an app asked for (per app: :=general-todo::ATL-205=:).
- `ios`: a call that must return at once (`hasVibrator`, `getActiveNetworkInfo`) reads a mirror the
  backend keeps current, or waits for UIKit's thread with `dispatch_sync`, as text measurement does,
  unless the framework answers on any thread (UIPasteboard, item :=platform-features::11=:). UIKit's thread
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
- Order: items are numbered by slot; stages run reach-first (:=atl-port::M7=:): the features
  the triage APKs reach come first, media last; :=atl-port::M8f=:'s four come after :=atl-port::M8d=:. An item's Reach line
  names the triage APKs that reach it (:=atl-port::M6c=:'s table). Other
  notes name an item by its feature, not its number.
- A finished item gets an "as built" status in its section, as the milestones in
  `notes/atl-port.md` do.

Native paths below are under `dine-atl/src/api-impl-jni/`.

## The `media` slot

Built: speech, :=platform-features::22=:.

### 6. Audio output

- Today: `audio/android_media_AudioTrack.c` plays PCM through ALSA,
  `audio/android_media_SoundPool.c` plays short sounds through GtkMediaFile, and
  `audio/android_media_AudioManager.c` handles the volume through the ALSA mixer; `audio/audio.c`
  holds the ALSA helpers.
- `none`: AudioTrack consumes writes at the real-time rate, so a game's audio loop keeps its
  timing; SoundPool loads and plays silently; the volume is fixed.
- `ios`: AVAudioEngine for AudioTrack and SoundPool (iOS's decoders, and stb_vorbis for Ogg
  Vorbis); AVAudioSession's category follows audio focus and recording across Dine's apps: with
  no focus holder apps mix with other iPhone apps' audio and obey the silent switch; a holder
  plays through the switch and takes over, or ducks the others; a recording app plays and records
  (:=atl-port::M7d=:'s plan, decision 9). Apps read the phone's volume and can't change it.
- Focus: Android's focus stack in shared Java, across Dine's apps; an iOS interruption reaches
  them as a transient focus loss, and its end as a regain, or a loss when iOS says not to resume.
- Scope: AudioTrack, SoundPool's whole API (:=bug-tracker::ATL-101=:), AudioManager's volume and
  focus, AudioFormat's constants. ToneGenerator, Ringtone, `playSoundEffect` and the rest of the
  plan's decision 19 stay out, each with a code.
- Reach: no triage APK plays audio. AppCompat's `onKeyUpPanel` in accelerometerdemo and
  flower_finder calls `AudioManager.playSoundEffect` when the MENU key opens a panel, and neither
  app defines an options menu (:=atl-port::M6c=:, static).
- Done when: on headless writing 1 s of a tone takes about 1 s; on the phone the tone is heard (by
  hand).

### 7. Microphone

- Today: `audio/android_media_AudioRecord.c` captures through ALSA, off unless
  `ATL_UGLY_ENABLE_MICROPHONE` is set.
- `none`: AudioRecord stays uninitialized, as on a device without a microphone.
- `ios`: a capture AVAudioEngine of its own, running only while an app records (the output engine
  never touches the input, so the microphone indicator shows only then), with
  `NSMicrophoneUsageDescription` in location's Info.plist merge.
- Permission: `PackageManager.checkPermission` grants `RECORD_AUDIO` only under
  `ATL_UGLY_ENABLE_MICROPHONE`; this item moves it into `ATLPermissions`' ask path as the
  MICROPHONE group (:=atl-port::M7c=:'s plan, decision 13 and the handled groups), with the host's
  access `DEVICE_ACCESS_MICROPHONE` in the `device` slot: iOS's prompt through
  AVAudioApplication; `desktop-linux` reads `ATL_UGLY_ENABLE_MICROPHONE`, `none` grants
  (:=atl-port::M7d=:'s plan, decision 14).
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
  (:=atl-port::M9=:).
- Done when: headless gets the exception; on the phone an AAC frame decodes to PCM.

### 10. Media session

- Today: `media/android_media_session_MediaSession.c` exports MPRIS over D-Bus;
  `NotificationManager.c` owns the bus name, and a MediaStyle notification calls `nativeShowMPRIS`.
- `none`: metadata and commands do nothing.
- `ios`: the Now Playing info and remote commands (lock screen, Control Center). Dine has one Now
  Playing; which of several apps holds it is open (:=multi-app::MA8=:).
- Needs: playing on after Dine leaves the front waits for :=atl-port::M8d=:'s answer on background audio.
- Done when: headless sets metadata and state; on the phone the lock screen shows them (by hand).

## The `system` slot

### 13. Notifications

- Today: `app/android_app_NotificationManager.c` (gtk only) sends GApplication desktop notifications
  with title, text, icon, actions and click, the actions as GVariant intents. On headless and iOS
  `notify` does nothing and `areNotificationsEnabled` answers false (:=general-todo::ATL-336=:).
  `Service.startForeground` posts nothing (:=bug-tracker::ATL-354=:); `stopForeground(true)` cancels. Toast is the ui
  slot's (`ui_toast_show`, :=atl-port::M6b3b=:).
- `none`: `notify` does nothing; `areNotificationsEnabled` false.
- `ios`: UNUserNotificationCenter local notifications, after the iOS permission prompt. Whether a
  free account gets the permission is open (`notes/background-tasks.md`, question 5); :=atl-port::M8d=:'s
  answer may change this design.
- A tap delivers the notification's PendingIntent to the running app. A tap after Dine was killed
  has to start the app, which needs :=atl-port::M8a=:. With several apps the PendingIntent is a registry row
  that reaches its owning app (:=multi-app::MA1=:, :=multi-app::MA7=:), and a tap after iOS ended Dine loads only that
  app (:=multi-app::MA8=:).
- Done when: headless notifies and cancels; on the phone the notification shows and a tap opens the
  app (by hand).

### 15. Jobs and foreground services (JobScheduler, WorkManager, AlarmManager, Service)

- Today: `Service.startForeground` logs and keeps the id. AlarmManager and `JobScheduler.schedule`
  post to the app's main Looper with `postDelayed` (a job's service starts after its minimum
  latency),
  so alarms and jobs run only while Dine runs; `JobScheduler.enqueue` is a stub.
- `desktop-linux` and `none`: in-process, as today.
- `ios`: BGProcessingTask for jobs, BGContinuedProcessingTask for foreground services, and the
  opt-in keep-alive (`notes/background-tasks.md`, Options), chosen from :=atl-port::M8d=:'s answers; their
  Info.plist keys come through location's merge.
- Needs: :=atl-port::M8b=: (the iOS lifecycle) and :=atl-port::M8d=: (the background probes).
- Reach: Gravity Defied's Full Reset (`Options>`, `Clear highscore>`, `Full Reset>`, `Yes`, then
  `Ok` in its dialog) finishes its activity and calls `GDActivity.doRestartApp`, which sets an
  `AlarmManager` alarm 100 ms out to start the activity again. With its last activity gone ATL exits
  0, the in-process alarm dies with it, and the app doesn't come back; gtk does the same, and nothing
  restarts it within 110 s. The log prints the delay, in ms, through `DateUtils.formatElapsedTime`,
  which takes seconds (`setExact() delay: 1:40`). An alarm that outlives the process and that log
  line are this item's (:=atl-port::M6c=:).
- Done when: headless runs a job and an alarm (in-process, as today); on the phone a job runs
  after Dine went to the background (by hand; it may take hours).

### 16. Downloads

- Today: `DownloadManager.enqueue` logs and returns 0; nothing downloads.
- `desktop-linux` and `none`: DownloadManager in shared Java on a worker thread: enqueue, query,
  the files, `ACTION_DOWNLOAD_COMPLETE`.
- `ios`: a background URLSession takes the transfer, so it continues while Dine is suspended
  (iOS knowledge, `notes/background-tasks.md`).
  Delivering the completion after iOS relaunches Dine in the background needs a start path without
  UI, after :=atl-port::M8a=: and :=atl-port::M8d=:; :=atl-port::M8d=:'s answers may change this design.
- Done when: headless downloads a small file with `--network` and gets the completion broadcast;
  on the phone a download finishes while Dine is in the background (by hand).

## Later

- Battery: a `device` item, not planned yet.
- Wake locks: :=general-todo::ATL-184=:.
- MIME lookup by a sniffer of its own: magic bytes and the extension, maybe more on iOS.
