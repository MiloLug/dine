<!-- SPDX-License-Identifier: MIT -->
# :=atl-port::M7d=:: the `media` slot, audio output and microphone

The plan of :=atl-port::M7d=:, done, as written for its run: its paths are those of that run.
Its tasks are in the namespace `M7d` (`notes/README.md`). What was built, and how it differs from
this plan: items :=platform-features::6=: and :=platform-features::7=: in
`notes/done/platform-features.md`.

Stage :=atl-port::M7d=: of `notes/atl-port.md`: the `media` slot with items :=platform-features::6=: (audio output:
AudioTrack, SoundPool, AudioManager) and :=platform-features::7=: (microphone: AudioRecord, RECORD_AUDIO in the
runtime-permission ask path). Written for an orchestrated run (`/orchestrate notes/M7d-audio.md`):
one background session per task below, each starting with no context but this file. A task reads
the shared sections (everything before "Tasks") and its own section. Facts carry their evidence
(`path:line`, a command); what nobody checked is under "Unverified" and is checked by the task
that meets it. Paths without a repo prefix are in the superproject `/static/projects/mine/dine`;
`dine-atl/` is the ATL fork (submodule, branch `dine`); `S` = `dine-atl/src`; `J` = `S/api-impl`.

## Task, in the user's words

- "let's implement m7d"
- Answers to the questions below (their labels, verbatim).

## Questions for you (the user's answers, verbatim labels)

1. Silent switch: "Muted, like iPhone games (Recommended)": apps that don't ask for audio focus
   (most games) are muted by the switch and mix with music from other iPhone apps; apps that ask
   for audio focus play through the switch and pause other iPhone apps' music.
2. App volume: "Read-only phone volume": apps read the phone's volume, converted to Android's
   steps; their volume changes do nothing (on the iPhone).
3. Ogg sounds: "Add stb_vorbis to the iPhone build (Recommended)": a public-domain single-file
   Vorbis decoder, pinned, built only into the iPhone backend; wav, mp3, aac and flac use iOS's own
   decoders.
4. Microphone text: "Record audio (Recommended)": `NSMicrophoneUsageDescription` = "Android apps
   in Dine that you allow can record audio with the microphone."
5. Execution: "Orchestrated run (Recommended)".
6. Focus: "Android's rules (Recommended)": when one app in Dine takes audio focus, the app that
   held it is told it lost it; iPhone interruptions reach apps as focus loss, then regain.
7. Scope: "Complete the audio APIs (Recommended)": AudioTrack (stop, flush, state, float and
   non-blocking writes, static mode, position callbacks), AudioRecord (state, every read variant),
   SoundPool's full API (:=bug-tracker::ATL-101=:), AudioFormat's constants. ToneGenerator,
   Ringtone and the system click sound stay out, each with a tracker code.
8. Linux sound: "Install packages (Recommended)": pacman's `pulseaudio-alsa`, `gst-plugins-base`,
   `gst-plugins-good`, so the gtk build's sound reaches Windows through WSLg; rows in
   `docs/first-run.md`. Automated runs stay silent through a test sink.

Defaults taken without asking (the user may object at the gate):
9. Session category, computed VM-wide from focus and recorders (answers 1 and 6): no focus holder:
   `.ambient` (mixes, obeys the switch); top of the focus stack holds `GAIN`, `GAIN_TRANSIENT` or
   `GAIN_TRANSIENT_EXCLUSIVE`: `.playback`, no mixing; top holds `GAIN_TRANSIENT_MAY_DUCK`:
   `.playback` with `.duckOthers`; any AudioRecord recording: `.playAndRecord` with
   `.defaultToSpeaker` and `.allowBluetoothA2DP`, plus `.mixWithOthers` unless a `GAIN` holder
   exists (recording plays through the switch: iOS's rule for that category). Leaving `.playback`
   deactivates the session with `notifyOthersOnDeactivation`, so other iPhone apps' music resumes.
10. Focus (answer 6): AOSP MediaFocusControl's stack, VM-wide in shared Java
    (`android.atl.ATLAudioFocus`, the process-wide service role of `ATLClipboard`), with automatic
    ducking for targetSdk ≥ 26 listeners that don't pause when ducked (a gain factor on the ducked
    app's tracks, no callback, as AOSP). An iOS interruption is a host entry pushed as
    `GAIN_TRANSIENT`: holders get `LOSS_TRANSIENT`; its end with `shouldResume` pops it (the top
    regains `GAIN`), without `shouldResume` holders get `LOSS`. A request while interrupted:
    `AUDIOFOCUS_REQUEST_DELAYED` when the request accepts delayed gain, else `FAILED` (AOSP's
    in-call rule, with the interruption as the call).
11. Volume (answer 2): `media_volume_get()` is the host's output level 0..1; Java maps it per stream
    to AOSP's maximums (music 15, ring/alarm/notification/system 7, voice call 5 — the task
    rechecks them at the tag). `setStreamVolume`/`adjustStreamVolume`/`adjustVolume`: `ios` does
    nothing (no API; a permanent decision with its own code), `desktop-linux` sets ALSA `Master` as
    today (gtk keeps its behaviour, now on a 0..1 scale) and reads it back, `none` a fixed level
    (AOSP's default music index over its maximum) and set does nothing, logged once.
12. While iOS interrupts or Dine is in the background, the `ios` output consumes writes at the
    real-time rate (as `none`), so a game's audio thread never hangs. The engine restarts, while
    any track or voice remains, after every interruption end (with or without `shouldResume`:
    that flag only decides whether focus holders regain focus), after Dine's own deactivation
    when leaving `.playback`, on Dine's return to the front, and after an engine configuration
    change. A rebuild never reactivates in a way that posts another change it then handles
    (debounced; the task records how). Playing on in the background stays :=atl-port::M8d=:'s.
13. Capture uses its own AVAudioEngine, made at the first recording start and stopped at the last
    stop (the mic indicator shows only while recording); the output engine never touches
    `inputNode`.
14. Microphone permission: group MICROPHONE {RECORD_AUDIO} in `ATLPermissions` with host access
    `DEVICE_ACCESS_MICROPHONE` in the `device` slot (`notes/platform-features.md:46-49`); AOSP
    10's question "Allow <b>%1$s</b> to record audio?" with "Allow"/"Deny" (+"Deny & don't ask
    again" on a repeat). `desktop-linux`'s access reads `ATL_UGLY_ENABLE_MICROPHONE` as location's
    reads its env (M7c decision 13); `none` GRANTED; `ios` `AVAudioApplication` (iOS 17+, Dine's
    minimum 17.4). PackageManager's env case and `AudioRecord.c`'s env checks go.
15. stb_vorbis: WrapDB has no `stb` (`meson wrap info stb`: "Wrap stb not found"), so a
    `[wrap-git]` in `dine-atl/subprojects/` pinned to one commit of
    `https://github.com/nothings/stb` (as `graphene.wrap`), with `patch_directory` pointing at
    `subprojects/packagefiles/stb/meson.build`, which only
    `declare_dependency(sources: files('stb_vorbis.c'), ...)`: the file compiles into
    `atl_media_ios` itself and reaches Dine inside `libtranslation_layer_main.a` (no extra archive
    or modulemap `link`). `dine-atl/.gitignore:7` (`subprojects/*/`) ignores that path today: add
    `!subprojects/packagefiles/`. Configured only when `media=ios`. A row in
    `notes/licensing-future.md` "Licenses of what Dine ships".
16. SoundPool decodes each sample to at most 1 MB of PCM, as AOSP (`SoundPool.cpp`), on every
    backend that decodes.
17. Phone rows make no sound, change no other app's audio and never touch the microphone: the
    main section plays at track volume 0; the row grades frames the render blocks rendered (a
    hook counter apart from frames the clock credits, decision 12) > 0; the microphone section
    answers "Deny" with `activate`; focus requests run only in a headless/gtk row (`media:focus`),
    since a `GAIN` would pause the phone's music. Sound, mixing, the switch, take-over and the mic
    are hand checks in :=M7d::T8=:.
18. A test sink (test hooks builds only) with two modes: real-time (frames counted on the wall
    clock, like `none`) for gtk rows, turned on by the row's `Start.env`
    `ATL_TEST_MEDIA_SINK=realtime` (`tests/harness/scenario.py:56`), so gtk rows are silent and a
    blocking write returns; stepped (frames counted only when a test calls
    `ATLTestHooks.stepMediaClock(frames)`) for framework suites, taken with
    `ATLTestHooks.takeMediaSink()` and released in `tearDown`. The real ALSA and GtkMediaFile paths
    are checked by hand. `ATL_TEST_MEDIA_SINK` joins `DEV_MARKERS` (`tools/py/dine/ios.py:352-362`).
19. Out of :=atl-port::M7d=:, each with an ATL code in :=M7d::T10=:: ToneGenerator (`startTone` is missing: a
    `NoSuchMethodError`, its own code), Ringtone, `playSoundEffect` (View and AudioManager),
    AudioDeviceCallback/`getDevices`/`ACTION_AUDIO_BECOMING_NOISY`, `setStreamVolume` on iOS
    (decision 11), SoundPool's rate on gtk if GtkMediaStream can't do it. OpenSL ES and AAudio:
    app native code doesn't load on iOS or headless (`notes/atl-port.md:136-137`), gtk's
    libopensles stays as is; no code.
20. "Audio playing" as a background-freeze exemption (`notes/multi-app-support/design.md:239-244`)
    is :=multi-app::MA4=:'s; :=atl-port::M7d=: adds no query (a pointer line in its todo item).
21. C prefix `media_`: `media_status_t` is a typedef private to `S/libandroid/media.c:61`; no
    slot function is named `media_status*`.

## Approach

### Slot interface (`S/slots/media.h`), process-wide calls, no app handle

Sketch; the task fixes exact shapes and records them.
- Output stream (AudioTrack's sink): `media_out_open(rate, channels, encoding{PCM_16,
  PCM_FLOAT}, buffer_frames) → handle or NULL` (the glue converts `ENCODING_PCM_8`, which has no
  `AVAudioCommonFormat`, to PCM_16) (NULL: the track is `STATE_UNINITIALIZED`);
  `media_out_write(h, data, frames) → frames accepted` (never blocks); `media_out_wait(h, max_ms)`
  (returns when space may have freed or after `max_ms`); `media_out_played(h) → frames rendered`
  (monotonic); `media_out_start/pause/flush/close`; `media_out_gain(h, left, right)`;
  `media_out_rate()` and `media_out_frames_per_buffer()` (hardware; for `getProperty`,
  `getNativeOutputSampleRate`, `getMinBufferSize`).
- Sounds and voices (SoundPool): `media_sound_load(path) → handle` with an upcall when decoded
  (`atl_upcall_media_sound_loaded(sound, ok)`), `media_sound_unload`; `media_voice_play(sound,
  left, right, loops, rate) → voice`, `media_voice_stop/pause/resume/gain/rate/loops`,
  `media_voice_active(voice)`.
- Input stream (AudioRecord): `media_in_open(rate, channels, encoding, buffer_frames)`,
  `media_in_read(h, data, frames) → frames` (never blocks), `media_in_wait`,
  `media_in_start/stop/close`.
- Session and volume: `media_session_set(policy{MIX, TAKE, DUCK} , recording)` (decision 9),
  `atl_upcall_media_interruption(began, should_resume)`; `media_volume_get()`,
  `media_volume_set(level)`.
- Thread rules in the header, as `device.h`: every call any thread, never UIKit's thread for a call
  that may wait.

### Where the logic lives (why a sink-level slot)

AudioTrack's semantics (play states, blocking writes, the playback head, markers and periods,
static mode and loop points, stop draining, flush) are the same on every platform: they live in
Java and the shared JNI glue, so headless grades the state machine the phone runs. Backends stay
per-platform with their best library and only move frames: ALSA, AVAudioEngine, a clock. SoundPool
voices are per backend (GtkMediaFile, AVAudioPlayerNode, silence), because decoding is: answer 3
puts the Vorbis decoder only in the iPhone backend.
- Blocking write: the shared glue copies chunks out of the Java array (`Get<T>ArrayRegion`, never
  a critical section held while waiting) and loops `media_out_write` / `media_out_wait`.
- Static mode: the glue keeps the static buffer and feeds the stream from a feeder thread per
  static track (loop points, loop count); backends see only streams.
- Markers and periodic notifications: Java polls `media_out_played` on the event Handler (the
  listener's Handler, else the creating thread's Looper, else the main looper, as AOSP's
  `NativePositionEventHandlerDelegate`).
- Writers: a per-track mutex in the glue serializes producers (two app threads may write one
  track), so the backend ring stays single-producer; `flush`, `stop` and loop changes reach the
  render side as an epoch it applies, never by touching the ring from another thread.
- Head position: Java keeps a base over the monotonic `media_out_played`, so AOSP's resets
  after `stop` (stream mode, once drained) and `flush` hold (rules from frameworks/av
  `AudioTrack.cpp`, fetched in :=M7d::T1=:).
- Per-app ownership: `S/shared/media_service.c` keeps each app's tracks, recorders and sounds and
  closes them from `atl_app_end` (`S/shared/app.c:110-121` calls no media code today). The app
  is the constructing thread's (`ATLLoadedApp.ofCurrentThread`, `atl_app_current()` =
  `art_thread_embedder_tag()`, `S/shared/app.c:156-165`); whether a thread the app started
  carries the tag is :=M7d::T2=:'s first check (null there: stop and ask). Handles are refcounted:
  close sets a closing flag that wakes every `_wait` (the blocked write returns its count), joins
  the static feeder, and frees on the last reference, so `atl_app_end` racing a blocked writer
  can't free under it.

### Backends

- `none`: output = a clock sink (`played` = elapsed × rate while playing, capped by frames
  written; writes accept while `written − played < buffer`); sounds load (upcall ok) without
  decoding, voices end at once; input open fails (`STATE_UNINITIALIZED`, a device with no
  microphone); session and volume set logged once; `media: none <feature> <call>` once per call.
- `desktop-linux` (meson: the desktop build, `ui=gtk`, as the other slots' gates
  `meson.build:58-75`; `host=gtk` is the same condition, `meson.build:38`): today's ALSA code moved
  and fixed: `SND_PCM_NONBLOCK`, `snd_pcm_wait` for `_wait`, `written − snd_pcm_delay` for
  `played`, a failed open returns NULL (today it goes on with an uninitialized handle,
  `audio/android_media_AudioTrack.c:15-25`), gain scaled into a copy (today in place on the app's
  array, assuming stereo, `:202-236`), no JNI anywhere (today the SIGIO-era async handler attaches
  and calls Java, `:136-167`); SoundPool on GtkMediaFile as today plus volume, loop, stop, pause,
  run on GTK's main context (today called from the app's thread, `android_media_SoundPool.c`);
  capture on ALSA; volume on the `Master` mixer; session a no-op.
- `ios` (`S/backends/media/ios/*.m`, ARC, `@autoreleasepool` on Android-thread entries):
  - One output AVAudioEngine for the VM, built on a serial session queue of its own, never UIKit's
    thread waiting; an AVAudioSourceNode per track, float32 at the track's rate and channels (the
    write converts PCM_16 on the producer side), into `mainMixerNode` (rate conversion there). The
    render block reads only a lock-free SPSC ring and atomics (gain, state, flush epoch, frames
    rendered): no locks, no allocation, no JNI, no ObjC messaging. `_wait` sleeps a quarter of
    the buffer's duration (the render thread signals nothing). A hook counter totals frames the
    render blocks rendered (decision 17).
  - While the engine is stopped (interruption, background, before a restart), `played` advances
    on the clock (decision 12).
  - Configuration change (`AVAudioEngineConfigurationChangeNotification`) and route change: the
    engine is rebuilt off the notification's thread, nodes reattached.
  - Session: category per `media_session_set`; activation when something plays; interruption
    observers (the pre-27 notification, and iOS 27's `DidBecomeInactive`/resumption
    recommendation behind `@available`), upcall `atl_upcall_media_interruption`.
  - Sounds: `ExtAudioFile` for wav, mp3, aac, caf, flac; stb_vorbis for `.ogg`; decoded on a
    serial queue to `AVAudioPCMBuffer` (decision 16's cap); voices as AVAudioPlayerNode, rate
    through AVAudioUnitVarispeed (the task may pick the engine's own mixing if node churn
    glitches; recorded).
  - Capture: decision 13's engine; `media_in_start` sets `.playAndRecord` on the session queue and
    touches `inputNode` only after the category landed (an input format with 0 channels throws);
    the input tap (not a realtime thread: it may message ObjC and run AVAudioConverter) converts to
    the app's format into a ring sized at open; `media_in_open` refuses unless
    `device_access_get(DEVICE_ACCESS_MICROPHONE)` is GRANTED, so no path touches the microphone
    without access.
  - Volume: `AVAudioSession.outputVolume` (a KVO mirror); set does nothing.
  - Frameworks: `link framework "AVFAudio"` and `"AudioToolbox"` in
    `apps/Dine/Sources/CArtBridge/module.modulemap` in the task that first uses them.

### Java (`J/android/media/`, AOSP public API; ATL's own implementation)

- AudioTrack: every constructor and `Builder`, `MODE_STREAM`/`MODE_STATIC`, `STATE_*`,
  `WRITE_BLOCKING`/`WRITE_NON_BLOCKING`, `write` for `byte[]`, `short[]`, `float[]`, `ByteBuffer`
  (direct or not), `play/pause/stop/flush/release`, `getPlaybackHeadPosition`,
  `setNotificationMarkerPosition`, `setPositionNotificationPeriod`, both
  `setPlaybackPositionUpdateListener` overloads, `setLoopPoints`, `reloadStaticData`,
  `setVolume`/`setStereoVolume` (× the duck factor), `getMinBufferSize`,
  `getNativeOutputSampleRate`, `getTimestamp`, AOSP's error codes and exceptions.
- AudioFormat and AudioAttributes completed (constants, getters, content type, legacy stream).
- SoundPool: static `Builder`, every `load`, `play` with stream ids, maxStreams and priority
  stealing (in Java over `media_voice_active`), `pause/resume/stop/setVolume/setPriority/setLoop/
  setRate/autoPause/autoResume/unload/release`, `OnLoadCompleteListener` on the creating Looper
  (else main); closes :=bug-tracker::ATL-101=:. Loads take the app from `ATLLoadedApp`, as today.
- AudioManager: volume per decision 11, `getProperty` from the slot, focus through
  `ATLAudioFocus` (both request forms, abandon, listener on its Handler else the app's main
  looper), `isMusicActive` from live tracks.
- AudioRecord: constructors and `Builder`, `STATE_*`, `read` for `byte[]`, `short[]`, `float[]`,
  `ByteBuffer`, blocking and non-blocking, `startRecording/stop/release`, `getMinBufferSize`;
  `STATE_UNINITIALIZED` without RECORD_AUDIO or when `media_in_open` fails.
- `ATLAudioFocus` computes decision 9's policy and calls `media_session_set` on change;
  AudioRecord start/stop feed its recorder count. Entries are keyed by (app, listener): AOSP's
  client id is AudioManager's `toString()` plus the listener's, which misses when an abandon goes
  through another AudioManager, and `ContextImpl.java:178-179` makes a new one per call; it
  becomes `new AudioManager(context)`, so the Handler fallback and app end find the app. App end
  drops the app's focus entries.

### Tests

- New APK `dine-atl/tests/interpreter/apks/media/` (`dev.dine.media`, manifest RECORD_AUDIO),
  `MainActivity` sections chained as the device APK: AudioOut (min buffer, open, volume 0, time a
  blocking 1 s write, head position, stop/flush states, float write, a static track with a marker),
  SoundPool (a `res/raw` wav and an ogg we generate ourselves and commit, load statuses, play ids,
  stop), AudioManager (maximums, volume in range; focus only in `FocusActivity`, row `media:focus`), Microphone (asks; then
  recorder state and a short read when granted). `ByHandActivity`: audible tone, a looping sound
  over other apps' music, a focus-taking player, record 1 s and show its level. Tiles in
  `apps/Dine/Sources/Dine/Dev/AtlView.swift`, `media` in `tools/libexec/build-ios-dev.sh:29`.
- Rows (`dine-atl/tests/interpreter/media.py`): `media:main` on headless (exact `none` lines,
  write time bounds, `serial=True` as `frames.py:31`) and gtk (no fault, `media done`, the
  real-time test sink); `media:focus` on headless and gtk (a `FocusActivity`: request, abandon,
  two listeners); `media:main-ios` (no fault, `media done`, rendered frames > 0 through the hook
  counter; mic answered "Deny"; no focus request).
- Framework suite `dine-atl/tests/framework/media/`: AudioTrack state machine, write codes,
  non-blocking writes, markers and periods on the hook clock, static mode loops; SoundPool API
  over the test sink; focus stack (two listeners: GAIN costs the other its focus, transient and
  ducking, hook-driven interruption, delayed); volume mapping; AudioRecord over a hook microphone
  (injected samples). `permissions` gains the MICROPHONE group; `permissions-legacy` its review.
- Native: `media-none` (every `none` answer and log line), `media-hooks`, a `media-service` test of
  the blocking loop, static feeder and app end over a fake backend; `device-none`/`device-hooks`/
  `device-access` follow the new kind.

## Rejected

- Shared C decoders and a voice mixer for SoundPool on every backend (diverger 1): answer 3 puts
  the decoder only in the iPhone build; per-backend voices keep gtk's GtkMediaFile path.
- Dine's Swift app owning AVAudioSession (diverger 2): the slot table gives the session to
  `media` (`notes/atl-port.md:128`); ATL's ios build would play nothing without Dine's Swift part.
- Object-level slot with each backend pacing, counting and firing markers (the first idea):
  headless would grade only `none`'s copy of AudioTrack's state machine.
- Per-stream volume gain in Dine's mix: answer 2.
- One engine for output and input: touching `inputNode` keeps the mic indicator on while any sound
  plays.
- Category from each track's AudioAttributes: legacy games and media apps share `STREAM_MUSIC`;
  focus is the signal apps give (diverger 5).
- Today's ALSA natives moved as they are: JNI in the async handler breaks the no-JNI rule, and a
  failed open crashes the gtk row on a machine without sound.

## Facts from the code (checked 2026-12-13 by reading; recon agents)

- Legacy audio: `legacy_srcs` `dine-atl/meson.build:258-262` (AudioManager, AudioRecord,
  AudioTrack, SoundPool, `audio.c`), `-lasound` `:295`, desktop only (`desktop = ui_backend ==
  'gtk'`, `:37`); headless and iOS throw `UnsatisfiedLinkError` only when an app constructs
  AudioTrack/AudioRecord/SoundPool, calls a `getMinBufferSize` or `setStreamVolume`.
- AudioTrack Java (`J/android/media/AudioTrack.java`): `getState` always 1 (`:94-96`), `stop`
  and `flush` stubs (`:80`, `:85`), only blocking `byte[]`/`short[]`/`ByteBuffer` writes, the
  last via `.array()` (`:116`), no marker, period stub (`:65-68`), `getNativeOutputSampleRate`
  −1 (`:181`); `AudioAttributes.streamType` never set (`AudioAttributes.java:33,83-87`);
  `AudioFormat` has no constants or getters.
- SoundPool (`SoundPool.java`): `play` drops volume, priority, loop, rate (`:48`); no `stop`,
  `pause`, `resume`, `unload`, `setLoop`, `setRate`; `Builder` non-static (`:64`); load extracts the
  file with `AssetManager.extractFromAPK` (`:29-38`); native returns stream id 0.
- AudioManager: `getStreamVolume` 0, max 100 (`:57-63`), focus calls return GRANTED and keep
  nothing (`:65-84`), `OnAudioFocusChangeListener` empty, `getProperty` "44100"/"256"
  (`:13-24`); `ContextImpl.java:178-179` makes a new AudioManager per `getSystemService`.
- AudioRecord: `getState` always 1 (`:32`), only `read(short[])`; natives gated by
  `ATL_UGLY_ENABLE_MICROPHONE` (`AudioRecord.c:16,88,98,108,134`) except `getMinBufferSize`
  (`:57-84`); `PackageManager.java:1882-1887` grants RECORD_AUDIO from the env, before the
  requested-permissions test; env also at `S/main-executable/main.c:431`, `dine-atl/doc/Envs.md:26`.
- Permissions: `ATLPermissions.java:47-53` kinds, `:74-79` groups, `check` `:124-130`, ask path
  `step` `:278-326`; `_Static_assert`s `S/shared/android_atl_ATLPermissions.c:14-18`;
  `S/slots/device.h:72-95` (`DEVICE_ACCESS_KINDS`); arrays by kind in `access_service.c:20`,
  `device_hooks.c:189-192`, `backends/device/ios/access.m:23`, `tests/device/{hooks,none,
  access}_test.c`; `ATLTestHooks.java:212-213` `releaseAccess`.
- Slots: options `meson_options.txt:12-17`, gates `meson.build:58-75`, selection
  `:374-391,422-442,450-463`, `none_log` condition `:370` (three slots), hooks sources `:182`,
  native tests in `if not apple` blocks; headless `-Wl,--no-undefined` `:486-490`. Build options:
  `tools/libexec/build-linux-stack.sh:46` (headless), `tools/libexec/build-ios-atl.sh:54` (iOS).
  Docs that list slots: `docs/first-run.md:330-331`, `dine-atl/doc/Architecture.md:5-7`,
  `tests/README.md`, `notes/atl-port.md` build table (no `media` column).
- Patterns to copy: header `S/slots/system.h`; post to an app `S/shared/clipboard_service.c:68-92`;
  mirror `S/backends/device/ios/connectivity.m`; async-only `S/backends/device/ios/vibrator.m:160-176`;
  hooks `S/shared/system_hooks.{h,c}`, `ATLTestHooks.java:104-112`; APK and rows
  `dine-atl/tests/interpreter/apks/device/`, `device.py`; timing row `looper.py:10-17`; native
  `tests/device/none_test.c`, `tests/system/hooks_test.c`; `none_log_once` `S/backends/none_log.c:6-12`.
- iOS: no AVFoundation anywhere (`module.modulemap:38-49` lists 12 frameworks); Info.plist fragment
  has 4 keys, no microphone; `DEV_MARKERS` (`tools/py/dine/ios.py:352-362`) already catch
  `Java_android_atl_ATLTestHooks_*`. SDK iOS 27.0: `AVAudioSourceNode` (iOS 13),
  `AVAudioApplication.recordPermission`/`requestRecordPermissionWithCompletionHandler:` (iOS 17,
  `AVAudioApplication.h:109,119`; AVAudioSession's are deprecated); no Vorbis format and no Ogg
  file type (`CoreAudioBaseTypes.h:393-433`, `AudioFile.h:79-100`); FLAC and Opus present.
- Reach: no third-party APK has audio assets or references AudioTrack/SoundPool/AudioRecord; none
  declares RECORD_AUDIO (manifest grep, 0 of 7); Gravity Defied has no sound. No test APK has an
  audio section.
- This machine: no `/proc/asound`, ALSA `default` doesn't open; `PULSE_SERVER=unix:/mnt/wslg/PulseServer`;
  `pulseaudio-alsa`, `gst-plugins-base`, `gst-plugins-good` in `extra`, not installed.

## Unverified (the task that meets one checks it and records the answer)

- The iPhone's hardware rate and IO buffer duration; whether `outputVolume` reads current before
  the session is active (:=M7d::T1=: probe, lldb reads only).
- Which thread iOS posts session and engine notifications on (:=M7d::T4=:).
- That `pulseaudio-alsa` makes ALSA's `default` open through WSLg here, and that GStreamer plays
  `.ogg` with the two plugin packages (:=M7d::T1=:).
- Whether the ALSA async handler runs in signal context (moot: it goes in :=M7d::T3=:).
- Whether `new SoundPool.Builder()` fails to link today (:=M7d::T5=: writes the test first).
- Whether `SoundPool.load(Context, resId)` finds a `res/raw` file through `getString(resId)` and
  `extractFromAPK` (:=M7d::T5=:).
- AOSP's default stream volumes and maximums at the tag (:=M7d::T1=: fetches).
- Whether AVAudioPlayerNode churn per voice glitches under many short sounds (:=M7d::T5=:, by
  ear in :=M7d::T8=:).
- Whether a thread blocked in a native write affects :=multi-app::MA4=:'s freeze (noted, not
  tested).
- iOS 27's interruption API vs the deprecated notification on this phone (:=M7d::T6=:).
- Whether lldb can call `[AVAudioSession sharedInstance]` before Dine links AVFAudio (:=M7d::T1=:'s
  probe; if not, :=M7d::T4=: reads the values once AVFAudio is linked).
- Whether CHHapticEngine (`S/backends/device/ios/vibrator.m:45`) shares Dine's session and stops on
  a category flip (:=M7d::T6=: checks the vibrator rows after its flips).
- Whether a thread an app starts carries the app's embedder tag (:=M7d::T2=:, first).
- That meson compiles a dependency's `sources:` into `atl_media_ios` and they land in the
  installed archive (:=M7d::T5=:, `nm`).

## Rules every task follows

- `/static/projects/mine/dine/CLAUDE.md` in full, in particular:
  - Never build the two Linux ATL builds at once (`tools/dine linux build atl`, then
    `atl-headless`). `tools/dine ios build-atl` needs the Linux build first; a release `ios run`
    needs `DINE_RELEASE=1 tools/dine ios build-atl` first and the dev `build-atl` after.
  - Both forks keep building and passing on Linux; `tools/dine test runtime` shows no regressions;
    `tools/dine test apps --gtk -f '^gd$'` passes.
  - Phone and Linux-build debugging only through `dine-peek` and `dine-debugger`. Reinstall the
    app (`tools/dine ios run`) before phone runs.
  - After a fix makes tests pass or after adding tests: rerun with `--update-expectations`, with a
    reason per changed entry in the result file.
  - No commits in the forks without asking; the orchestrator commits per task.
- `notes/atl-port.md` "Backend slots", "Interface rules", "How the interface grows": backends hold
  no JNI; shared JNI glue converts Java arguments and calls the slot (through `atl_media_*` hook
  wrappers, as `device_hooks.h`); a slot function lands with an implementation in every backend;
  no GTK or glib outside the desktop build; headless links with `-Wl,--no-undefined`.
- UIKit's thread never waits for an Android thread; results reach an Android main thread through
  `loop_main_post`; ios entry points on Android threads wrap themselves in `@autoreleasepool`;
  posted code frees its local refs. The render blocks (and an `AVAudioSinkNode` block, if one is
  used): no locks, allocation, JNI or ObjC messaging. An input tap is not realtime and may
  convert, writing into a ring sized at open.
- A test or check counts only after a run where it fails without its change (mutate the guarded
  line, run, see it fail, restore); name that run in the result file.
- Comments state only what the code can't show (`~/.claude/rules/comments.md`); sweep every
  touched file.
- No shims: each legacy native and file goes in the task that proves its replacement. A renamed
  thing: grep its readers in both repos (code, notes, docs, tests, tools).
- A probe answer that breaks a decision above, or a new Info.plist key beyond decision 4's: stop
  and ask the orchestrator, which asks the user.
- AOSP ports cite their tag, any release (fetch: `curl -s
  "https://android.googlesource.com/platform/frameworks/base/+/refs/tags/<tag>/<path>?format=TEXT"
  | base64 -d`; other repos at the port's tag, else `android-10.0.0_r47`;
  `android-security-10.0.0_r75` is the tag dine-art's ART is on) and get rows in
  `dine-atl/doc/AOSP.md`. Code must build and run on our ART and libcore. A step may fetch a
  newer tag when it fits better; behaviour pinned to the level apps see (SDK 29) stays as written.
- No task session triggers iOS's microphone prompt (one-time, SpringBoard-drawn, out of uidrive's
  reach; only deleting Dine resets it). Phone rows stay silent and prompt-free (decision 17).
- A task that changes what the iOS build runs ends with `tools/dine ios run` and its `-ios` rows
  (it holds the phone for that).

## Tasks

Order: :=M7d::T1=: to :=M7d::T10=:, one at a time (shared `meson.build`, `media.h`, `upcall.h`, `ATLTestHooks`,
the media APK and rows). Every task that builds holds the Linux build slot; :=M7d::T1=:, :=M7d::T8=: and :=M7d::T9=: hold
the phone, :=M7d::T4=: to :=M7d::T7=: hold it for their closing `-ios` rows. Each task starts by rereading the
result files before it and ends with both Linux builds green, its checks run, and, when it touched
anything the iOS build compiles, `tools/dine ios build-atl` green. An "audible" check that needs
the user's ears never blocks a task's Done: it goes on :=M7d::T8=:'s list.

### T0 (main session, before the run): this file becomes `notes/M7d-audio.md`

Copy this plan to `notes/M7d-audio.md`; `notes/steps.md`'s M7d line and the M7d row and bullet of
`notes/atl-port.md` point at it. Nothing committed. Then open an independent session in a new tab
of the current Windows Terminal window, with Remote Control on, and stop:
`wt.exe -w 0 new-tab --title "M7d" wsl.exe -d archlinux --cd /static/projects/mine/dine -- zsh -lic 'claude --remote-control m7d'`.
The user types `/orchestrate notes/M7d-audio.md` there.

### T1: Baseline, packages, probes, AOSP sources, spec corrections

Repos: superproject (notes, `docs/first-run.md`); no fork edits. Holds the Linux build slot and
the phone.
1. Baseline with counts in the result file: `tools/dine test runtime`, `test framework`
   (+`--gtk`, `--one-vm`), `test interpreter` (+`--gtk`), `test native` (+`--gtk`), `test apps`
   (+`--gtk`), `test package`, `test unit`; on the phone `test interpreter --ios`,
   `test apps --ios`, `test runtime --ios`, `test smoke`. Name pre-existing failures.
2. Install `pulseaudio-alsa`, `gst-plugins-base`, `gst-plugins-good` (pacman, through paru as
   usual); rows in `docs/first-run.md`. Check ALSA's `default` opens (a short C probe or a tool the
   packages bring) and GStreamer decodes an ogg; whether a tone is heard through WSLg goes on
   :=M7d::T8=:'s list. If ALSA's `default` still doesn't open: stop and ask.
3. Phone probe through `dine-debugger`, lldb reads only, nothing started: AVAudioSession
   `sampleRate`, `IOBufferDuration`, `outputVolume`, `category`; `AVAudioApplication`
   `recordPermission`. It must read undetermined (:=M7d::T8=:'s mic check needs the first prompt): if
   not, stop and ask (resetting it means deleting Dine, which wipes the prefix).
4. Fetch and keep (under `out/handoff/m7d/aosp/`) AOSP's `AudioTrack.java`, `AudioRecord.java`,
   `SoundPool.java`, `AudioManager.java`, `AudioFormat.java`, `AudioAttributes.java`,
   `AudioFocusRequest.java`, `MediaFocusControl.java`, `FocusRequester.java`, `AudioSystem.java`
   (default volumes), `AudioService.java` (maximums), frameworks/av `AudioTrack.cpp` (head
   position after stop and flush) and `media/jni/soundpool/` (the 1 MB cap: truncate or fail), the
   RECORD_AUDIO permission strings.
5. Spec corrections: items :=platform-features::6=: and :=platform-features::7=:, the `media` gate wording (`host=gtk`) in
   "Rules", the M7d bullet of `notes/atl-port.md`, :=bug-tracker::ATL-101=:'s "Also in" line.
Done when: baseline, packages, probe answers and the fetched sources are in the result file.

### T2: The slot, `none`, the shared service and hooks (C only)

Repos: dine-atl, superproject (`tools/libexec/build-linux-stack.sh`, `build-ios-atl.sh`,
`docs/first-run.md`, `tests/README.md`, `tools/py/dine/ios.py` `DEV_MARKERS`).
1. First: whether a thread an app starts carries its embedder tag (`atl_app_current()` non-null
   on a `new Thread` of the app), on headless through `dine-peek` or a throwaway test; null: stop
   and ask.
2. Meson option `media` (`desktop-linux|ios|none`), its gates, `none_log`'s list, `-Dmedia=none`
   and `-Dmedia=ios` in both scripts in this task; `S/slots/media.h` (the whole interface, so
   later tasks only implement); `none` complete; `desktop-linux` and `ios` compile every call,
   answering as `none` until their task (each such stub named in the result file, not in a
   comment); `upcall.h` block.
3. Shared, no JNI yet: `media_service.c` (per-app handles, refcounts and the closing flag,
   `atl_app_end`), the blocking-write loop, the static feeder, gain;
   `media_hooks.{h,c}` with the test sink's two modes (decision 18).
4. Native tests `media-none`, `media-hooks`, `media-service` (blocking loop, static feeder, app end
   racing a blocked writer) over a fake backend. No Java change: the legacy natives keep serving
   gtk until :=M7d::T3=:.
Done when: native tests green with mutation runs; both Linux builds and `ios build-atl` green.

### T3: AudioTrack and volume in Java, the glue, `desktop-linux` output

Repos: dine-atl.
1. Java: AudioTrack, AudioFormat, AudioAttributes, AudioManager's volume and `getProperty`
   (decision 11), `ContextImpl`'s `new AudioManager(context)`; `ATLTestHooks` `takeMediaSink`,
   `stepMediaClock`, `releaseMediaSink`, the rendered-frames counter read.
2. Shared JNI glue for AudioTrack and AudioManager over the service.
3. `desktop-linux` output and volume: the ALSA code moved and fixed (Approach). The legacy
   `AudioTrack.c` and `AudioManager.c` go with their `handle_cache` entry
   (`audio_track_periodic_listener`, `S/api-impl-jni/handle_cache.{c,h}`); `audio.c` stays for
   `AudioRecord.c` until :=M7d::T7=:.
4. Tests: media APK (`AudioOut`, AudioManager volume); `media:main` headless and gtk (real-time
   sink through `Start.env`); framework `media` AudioTrack tests on the stepped sink.
Done when: headless's 1 s write takes 1 s within the row's bounds; framework green with mutation
runs (a non-blocking `media_out_wait`, a head position without the base); gtk row no fault; the
gtk by-hand tone on :=M7d::T8=:'s list.

### T4: Output on `ios`

Repos: dine-atl, superproject (`module.modulemap`: AVFAudio, AudioToolbox; `build-ios-dev.sh`,
`AtlView.swift` tiles).
1. The output engine, source nodes, ring, flush epoch, clock while stopped, configuration-change
   rebuilds (debounced), session activation with `.ambient`, the `outputVolume` mirror, the
   rendered-frames counter; :=M7d::T1=:'s probe values if lldb couldn't read them then.
2. `media:main-ios` (silent, rendered frames > 0); the by-hand tone in `ByHandActivity`.
Done when: `media:main-ios` green, and red in two mutation runs: the engine never started, and the
render block returning silence without consuming; notification threads recorded.

### T5: SoundPool

Repos: dine-atl (`subprojects/stb.wrap`, `subprojects/packagefiles/stb/meson.build`,
`.gitignore`), superproject (`notes/licensing-future.md` row).
1. Slot sound and voice calls in three backends: `none`, `desktop-linux` (GtkMediaFile on GTK's
   main context), `ios` (ExtAudioFile, stb_vorbis via the wrap, decision 16's cap, AVAudioPlayerNode
   voices).
2. Java SoundPool's full API; the load upcall to the creating Looper; the legacy `SoundPool.c`
   goes.
3. Tests: written first, the framework test that builds `new SoundPool.Builder()`; the APK's
   SoundPool section with our own `res/raw` wav and ogg (generated, command in the result file);
   framework SoundPool tests on the stepped sink; native cases.
Done when: headless loads and plays both files with ids and statuses as AOSP; `media:main-ios`
loads both (volume 0); `nm` of the iOS `.a` shows `stb_vorbis_*` defined; `git status` in dine-atl
lists the packagefile; wav and ogg by ear on :=M7d::T8=:'s list.

### T6: Focus and the session policy

Repos: dine-atl.
1. `ATLAudioFocus` (AOSP MediaFocusControl/FocusRequester rules, decision 10) keyed by (app,
   listener), AudioManager's focus API, automatic ducking through the tracks' duck factor,
   app-end cleanup.
2. `media_session_set` and the interruption upcall in three backends (`ios`: decision 9's
   categories, deactivation with `notifyOthersOnDeactivation`, the restarts of decision 12,
   interruption observers for both SDK paths); posted to the focus holders' main threads (the
   clipboard pattern).
3. Tests: framework focus tests (two listeners, transient, duck, hook interruption, delayed); the
   `media:focus` row (headless, gtk); native policy cases. `device:main-ios` (vibrator) rerun
   after a category flip.
Done when: framework focus suite and `media:focus` green with mutation runs; `media:main-ios` green
with no focus request; mixing, the switch and take-over on :=M7d::T8=:'s list.

### T7: Microphone

Repos: dine-atl, superproject (`apps/Dine/Resources/Info.plist`: `NSMicrophoneUsageDescription`
with answer 4's text; `tools/py/dine/test_ios.py` if it lists keys).
1. `DEVICE_ACCESS_MICROPHONE` in `device.h`, the `_Static_assert`s, `access_service`, hooks,
   three access backends (`ios`: `AVAudioApplication`, prompt only through `device_access_request`);
   MICROPHONE group in `ATLPermissions`; PackageManager's env case goes; `doc/Envs.md`.
2. Input calls in three backends (`ios`: decision 13's engine and the category-first start;
   `desktop-linux`: ALSA capture, no env checks); AudioRecord in Java; `ATLAudioFocus` recorder
   count (`.playAndRecord`); the legacy `AudioRecord.c` and `audio.c` go.
3. Tests: `permissions` MICROPHONE cases (+ legacy review), framework AudioRecord over the hook
   microphone, APK Microphone section (ios row answers "Deny"), native `device-*` for the kind.
Done when: headless logs the uninitialized recorder after a grant (no microphone on `none`);
framework green with mutation runs; `media:main-ios` green and prompt-free; the dev build's
Info.plist has the key.

### T8: By-hand checks on the phone and gtk

Holds the phone. `tools/dine ios run` first. Through the orchestrator to the user, one list in
this order (the one-time mic prompt last); a fix a check needs is made here, with its rows rerun:
1. Tone heard; ringer switch on mutes it, off unmutes (answer 1).
2. A looping SoundPool sound over Music playing in another iPhone app: both heard (mixing); a
   focus-taking player pauses Music and plays through the switch; abandoning lets Music resume.
3. wav and ogg sounds heard; many short sounds in a row without glitches.
4. Headphones (or a Bluetooth device) connected and disconnected mid-tone: sound continues on the
   new route, no rebuild loop in the log.
5. A call or Siri during the tone: the app logs focus loss, then regain; ambient sound comes back
   either way.
6. Dine to the background and back: the tone's thread didn't hang; sound resumes.
7. Last: the mic tile: Dine's question "Allow", iOS's prompt "Allow", 1 s recorded with a level
   above silence; the mic indicator off after stop; the launcher's reset item, then Dine's
   question again.
8. gtk: tone, SoundPool wav and ogg, and `ATL_UGLY_ENABLE_MICROPHONE=1` capture through WSLg's
   source, as far as :=M7d::T1=: found them working.
Done when: each check's answer recorded.

### T9: Release build and whole-stage runs

Repos: dine-atl (expectations), superproject. Holds the Linux build slot and the phone.
1. Every suite of the baseline, Linux and phone; `--update-expectations` per
   `tests/harness/README.md` "Baselines".
2. `DINE_RELEASE=1 tools/dine ios build-atl` and `ios run` (bundle check green, Info.plist has
   `NSMicrophoneUsageDescription`); then the dev build again.
3. `nm` of the headless `.so` and the iOS `.a`: every AudioTrack, AudioRecord, SoundPool,
   AudioManager and focus native defined; `legacy_srcs` without the audio files.
Done when: no regression against :=M7d::T1=:'s baseline; every number in the result file.

### T10: Docs as built

Repos: superproject notes, dine-atl `doc/`.
Items :=platform-features::6=: and :=platform-features::7=: "as built" moved to `notes/done/platform-features.md` under "The
`media` slot"; :=atl-port::M7d=: status (Built, Checks, Open) as :=atl-port::M7c=:; the slot table and build table
`media` column, `dine-atl/doc/Architecture.md`, `tests/README.md`; `notes/decisions.md`;
`dine-atl/doc/AOSP.md` rows; codes for decision 19's items, delayed focus outside an interruption
if not built, and any probe leftovers; :=bug-tracker::ATL-101=: closed; MA4's freeze item gets the
pointer of decision 20; `notes/steps.md` :=atl-port::M7d=: done, :=atl-port::M7e=: next; the Unverified list reread
against the result files.

## Checks for the whole stage

- `tools/dine linux build atl`, then `atl-headless`; `tools/dine ios build-atl`, dev and
  `DINE_RELEASE=1`.
- No regressions against :=M7d::T1=:'s baseline: every Linux suite (+`--gtk`, `--one-vm` where they
  take it) and the phone's `test interpreter --ios`, `test apps --ios`, `test smoke`,
  `test runtime --ios`.
- `media:main` (headless timing; catches a write that doesn't block or blocks too long),
  `media:main-ios` (rendered frames; catches an engine that doesn't start or doesn't pull), `media:focus`, framework `media` and
  `permissions` (state machine, focus, MICROPHONE), native `media-*` (none's answers, the blocking
  loop, app end) — each with its mutation run named.
- `nm` checks of :=M7d::T9=:; the release bundle check; the Info.plist key in both builds.
- :=M7d::T8=:'s list answered.

## Review focus

- The render blocks: realtime-safe (atomics, the ring and the flush epoch only); the tap converts
  into a ring sized at open.
- No UIKit-thread wait; engine rebuilds off notification threads, debounced (no rebuild loop on a
  route change).
- Category flips: only on policy change; deactivation with notify-others when leaving `.playback`,
  then the engine restarted for remaining tracks; the record category set before `inputNode`.
- `media_in_open` never reached without GRANTED access; no row touches the input or asks focus on
  the phone.
- AudioTrack's state machine against AOSP (states, return codes, head position after stop and
  flush, static loops); one producer per ring.
- App end and `release` racing a blocked writer or a feeder: refcounts, the closing flag; no JNI in
  backends.

## State

- Frame HEADs: dine `2a21e0b`, dine-atl `669ec9e2`, dine-art `85da4ad6`; all three trees clean at
  the frame (no changes snapshot needed).
- Plan file: `/home/liava/.claude/plans/immutable-conjuring-mist-of-23c5ffd4-cdc7-4e28-b683-cb9a86576a07.md`;
  becomes `notes/M7d-audio.md` in :=M7d::T0=:.

## Review notes

Reviewer round 1 (verdict: fix first, 4 major, 11 minor, pre-mortem): all applied.
- stb packagefile ignored by `dine-atl/.gitignore:7` and no route into Dine's link: decision 15
  (`declare_dependency(sources:)`, the gitignore exception, :=M7d::T5=:'s `nm` and `git status` checks).
- The ios row graded the clock, not the engine: a rendered-frames hook counter, two mutation runs
  (decision 17, :=M7d::T4=:).
- The test sink had no clock on gtk rows: real-time and stepped modes and their switches
  (decision 18).
- The tap rule contradicted the capture design: the rule covers render blocks only.
- Category before `inputNode`; restarts after Dine's own deactivation and every interruption end
  (decision 12); `AudioManager(context)` and focus keyed by (app, listener); handle refcounts and
  the closing flag, the app lookup checked first in :=M7d::T2=:; producer mutex and flush epoch;
  PCM_8 converted in the glue, float32 source nodes; legacy natives removed in the task that
  replaces them (:=M7d::T3=: with `handle_cache`); by-hand checks (:=M7d::T8=:) before the whole-stage and
  release runs (:=M7d::T9=:); the release Info.plist check moved to :=M7d::T9=:; focus kept off the phone
  rows; the old T2 split into :=M7d::T2=: (C) and :=M7d::T3=: (Java, glue, ALSA).
- Pre-mortem: audible checks never block a task (all on :=M7d::T8=:'s list); :=M7d::T1=: stops if ALSA still
  doesn't open or the phone's mic permission is already decided; rebuilds debounced; AOSP's
  head-position rules fetched from `AudioTrack.cpp`; CHHapticEngine checked after flips (:=M7d::T6=:).
