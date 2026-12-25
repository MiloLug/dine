<!-- SPDX-License-Identifier: MIT -->
# :=atl-port::M7e=:: media playback and media codecs

The plan of :=atl-port::M7e=:, done, as written for its run: its paths are those of that run.
What was built, and how it differs from this plan: items :=platform-features::8=: and
:=platform-features::9=: in `notes/done/platform-features.md`. :=M7e::T16=: was added during the run.

Stage :=atl-port::M7e=: of `notes/atl-port.md`: items :=platform-features::8=: (media playback) and
:=platform-features::9=: (media codecs) of `notes/platform-features.md`, behind the `media` slot that
:=atl-port::M7d=: built. Its tasks are in the namespace `M7e` (`notes/README.md`). Written for an
orchestrated run (`/orchestrate notes/M7e.md`): one background session per task, each starting with no
context but this file. A task reads the shared sections (everything before "Tasks") and its own section.
Paths without a repo prefix are in the superproject `/static/projects/mine/dine`; `dine-atl/` is the ATL
fork (submodule, branch `dine`); `S` = `dine-atl/src`; `J` = `S/api-impl`; `T` = `dine-atl/tests`.

## Context

`MediaPlayer` and `MediaCodec` work only in the gtk build, over GtkMediaFile and FFmpeg natives. On
headless and iOS, `MediaPlayer` throws `UnsatisfiedLinkError` and `MediaCodec` throws `IOException`. Most of
`MediaPlayer`'s methods are empty everywhere, and `MediaExtractor` doesn't exist. After this stage an app
in Dine plays files and streams, takes media files apart and decodes their audio on the phone; headless
answers as a machine without players or codecs.

## Task, in the user's words

- "plan M7e from notes/platform-features.md items 8 and 9, write it to notes/M7e.md as orchestrate tasks"
- The answers to the questions below.

## Questions for you (the user's answers, verbatim)

1. Player scope: "Full plus MediaExtractor". As offered: all of MediaPlayer except copy protection and
   subtitles, plus playback speed, apps feeding their own data (MediaDataSource), reading a file's
   title and duration (MediaMetadataRetriever) and ringtones that sound; and also MediaExtractor.
   MediaRecorder and VideoView stay missing, each filed as a ticket.
2. Ogg on the iPhone: "option 1. Also file a ticket for integrating more advanced endecoding later".
   Option 1: "Play Ogg Vorbis files (Recommended)": local Ogg Vorbis files play through the decoder already
   in the iPhone build; Opus, webm, mkv and Ogg streams from the network report an error to the app.
3. Plain http: "Allow for media only (Recommended)": the key `NSAllowsArbitraryLoadsForMedia`.
4. iPhone video: "Sound now, video in M9 (Recommended)": the iPhone lists only audio decoders,
   MediaPlayer plays a video file's sound without a picture, VideoToolbox moves to :=atl-port::M9=:.
5. gst-libav: "option 1. Same ticket as ios for advanced codecs later". Option 1: "Install it (Recommended)".
6. GPL codec file: "New audio, video left alone (Recommended)": audio decoding is written new by a
   session that never opens the old file; Linux video decoding stays in the old file with two crash
   fixes, and the purge replaces it later.

Defaults taken without asking (the user may object at the gate):

7. MediaExtractor on iOS lists only a file's audio tracks, so its answer agrees with the codec list
   (answer 4). A file with no audio track has no tracks. gtk lists audio and video tracks.
8. MediaExtractor and MediaMetadataRetriever read local sources only: paths, file descriptors, assets,
   `content:`, `file:` and `android.resource:` Uris, MediaDataSource. An http(s) address throws
   `IOException` from the extractor and `IllegalArgumentException` from the retriever, on every
   backend; filed as a ticket. MediaPlayer plays http(s) and HLS.
9. Http headers an app gives MediaPlayer: `User-Agent` and cookies are used, as iOS has public options for
   them (`AVURLAssetHTTPUserAgentKey`, `AVURLAssetHTTPCookiesKey`); any other header is logged once per
   name and not sent. Ticket.
10. A MediaDataSource is read whole into a file at prepare, on the preparing thread, not on demand.
    An endless one never prepares. Ticket.
11. While iOS interrupts Dine or Dine is in the background, a MediaPlayer on iOS holds its position and
    goes on afterwards; `isPlaying()` stays true. Sound in the background is :=atl-port::M8d=:'s.
12. `setSurface` and `setDisplay` are accepted on every backend; the sound plays, a log line once per app
    says there is no picture, and `getVideoWidth`/`getVideoHeight` answer 0, which AOSP documents for "no
    display surface was set". The picture is :=atl-port::M9=:'s.
13. MediaCodec's audio decoders: AAC (LC, HE, HE v2), MP3, Opus, FLAC on gtk and iOS. Vorbis, AMR and
    G.711 decoders and every encoder go into answer 2's ticket.
14. A `Ringtone` plays the Uri it is given. `RingtoneManager` still knows no ringtones: the rest of
    :=general-todo::ATL-337=: stays open.
15. NDK media (`AMediaCodec_*`, `S/libandroid/media.c`) stays a stub: ticket. No app's native code loads on
    headless or iOS.
16. `getTrackInfo` gives the audio track only; `addTimedTextSource` and `prepareDrm` throw, as AOSP does
    for an unsupported source. Subtitles and DRM are out (answer 1).
17. The PlaybackParams a backend can't play throw `IllegalArgumentException`, as AOSP allows: a speed outside
    0.5 to 2, a pitch other than 1 (gtk and iOS), and for an Ogg file on iOS any speed but 1. Ticket.
18. A looping file on iOS uses AVPlayerLooper, which Apple says isn't guaranteed to be gapless. If a gap is
    measured, it ships so and gets a ticket.
19. :=M7e::T1=: also installs `fdkaac` (pacman `extra`), only to make the HE-AAC test file: `ffmpeg`'s own encoder
    makes AAC-LC.

## Approach

Three parts, each behind its own block of `S/slots/media.h`: a player, an audio decoder, and an
extractor with metadata.

### Player: AOSP's Java over a shared C state machine

- `J/android/media/MediaPlayer.java` is a new port of AOSP's file. Its natives go to a shared JNI glue
  file, `S/shared/android_media_MediaPlayer.c`, over a shared service, `S/shared/media_player_service.{c,h}`:
  the states and error rules of AOSP's `mediaplayer.cpp`, per app. This is the split
  :=atl-port::M7d=: used for AudioTrack (`S/shared/media_service.h:9-13`), so headless and the test
  player grade the state machine the phone runs.
- A failed synchronous `prepare()` throws `IOException` and sends no `onError`; a failed
  `prepareAsync()` ends in `onError`. (Item :=platform-features::8=: says `onError` for both; :=M7e::T1=: corrects it.)
- Slot sketch (:=M7e::T2=: fixes the exact shapes and records them):
  - `media_player_open(token, source) → handle`: starts preparing; `source` = path or URL, user agent,
    cookies;
  - `media_player_start/pause/seek(ms, mode)/loop/gain(left, right)/params(speed, pitch)/close`;
  - `media_player_position(handle) → ms`;
  - `atl_upcall_media_player(token, event, a, b)`: PREPARED (duration in ms, -1 when unknown), SEEKED,
    COMPLETED, BUFFERED (percent), ERROR (what, extra).
- The upcall only takes the service's lock, records the event and signals, so UIKit's thread may make it. A
  synchronous `prepare()` waits on the service's condition. Events for Java go through the delivery thread
  (`S/shared/device_delivery.h`), then to the player's EventHandler, never through the app's main loop:
  that detour is :=bug-tracker::ATL-372=:.
- Duck, app end, "music active": the service multiplies a player's gain by
  `media_service_app_duck_factor`, `media_service_app_duck` also reaches players, `media_player_service_app_end` runs
  from `atl_app_end` before `media_java_app_end`, `AudioManager.isMusicActive` and
  `ATLAudioFocus.duckPlayers`'s speech check ask MediaPlayer too.
- `setNextMediaPlayer`: the service starts the next player at COMPLETED. Signals to the delivery thread
  coalesce, so the service queues a player's events and one run delivers them all, in order.

### Sources become files

`android.atl.ATLMediaSource` (Java) turns every local source into a path, and the slot sees a path or an
http(s) URL, no file descriptors. A path stays as it is. `setDataSource` dups a descriptor, as the app may close
its own at once. When the range is the whole of a regular file, `atl_fd_path` (`S/shared/fd_path.h`) gives the path;
else the range is copied with `Os.pread` into a file in the app's cache directory: by the player at prepare, on the
preparing thread (`prepareAsync`: a worker), by the extractor and the retriever in `setDataSource`. The copy lives until
its owner's `reset` or `release`; leftovers of a killed process are deleted at the app's first use.

### Backends of the player

- `none`: `media_player_open` reports ERROR; logs `media: none player open` once.
- `desktop-linux` (`S/backends/media/desktop-linux/player.c`): GStreamer, `uridecodebin3` to an `appsink`, a
  thread per player moving frames into a `media_out` stream; `scaletempo` for speed. GtkMediaFile goes.
- `ios` (`S/backends/media/ios/player.m`): an AVPlayer per player, on the session queue
  (`media_ios_queue()`), observers calling the upcall; a looping one is an AVQueuePlayer with an
  AVPlayerLooper, and `setLooping` during playback switches between the two at the same position. Local files starting with `OggS` go to a second path:
  stb_vorbis decoding on a thread of its own into a `media_out` stream. `player.m` includes `stb_vorbis.c`
  under `STB_VORBIS_HEADER_ONLY`, as `sound.m:11` does; meson compiles the code once.
  - AVPlayer plays outside Dine's engine, so nothing stops it today. `player.m` gives `setup.h`
    `media_ios_players_hold()` and `media_ios_players_resume()`, called beside speech's from
    `media_ios_engine_stop`, `media_ios_reactivate` and `began()` in `session.m`: an interruption's start
    calls neither of the first two. A start while `media_ios_engine_held()` only marks the player; the
    resume plays it.
  - The hold also pauses the Ogg players' streams: a started `media_out` stream goes on by the clock while the
    engine is held (`out.m:205-232`), so an Ogg file would end during a call, against default 11.
- Test player (in `media_hooks`, test builds): while the test sink is on, a player's file is its bytes as
  16-bit stereo at 48000 Hz, as a sink sound is; an empty or missing file fails; it plays on the sink's
  clock, stepped or real-time.

### Audio decoder

- Slot: `media_codec_types(...)` lists `{name, mime}`; `media_codec_open(mime, rate, channels, csd, size)`,
  `media_codec_send(h, packet, size, pts)` (accepted, or full), `media_codec_receive(h, pcm, capacity, &frames,
  &pts, &rate, &channels)`, `media_codec_drain`, `media_codec_flush`, `media_codec_close`. Synchronous: a
  packet in, 16-bit PCM out. No thread and no upcall. A frame larger than `capacity` is given in parts, the
  rest at the next receive.
- `MediaCodec.java` (already rewritten and ours) keeps its buffer queues and gains what they lack: real
  timeouts in both `dequeue*` calls (waiting on the monitor), `INFO_OUTPUT_FORMAT_CHANGED` before the first
  buffer and at a change of rate or channels, the end-of-stream flag on the last output, `setCallback`,
  `getInputFormat`, `CodecException`. Rate and channels come from the decoder, not from the app's format.
- `MediaCodecList` and `MediaCodecInfo` are new ports of AOSP over `media_codec_types`.
- `none`: no types, so the list is empty and `createDecoderByType` throws `IOException`. `desktop-linux`: a new
  libavcodec file for audio; the list also names h264, vp8 and vp9 when FFmpeg has them. `ios`:
  AudioConverter; audio types only.
- gtk's video keeps its legacy natives in `S/api-impl-jni/media/android_media_MediaCodec.c`; Java
  sends `video/*` there. No other backend lists a video type, so nothing reaches them elsewhere.

### Extractor and metadata

- Slot: `media_extractor_open(path)`, track count and format (mime, rate, channels, width, height, duration,
  csd-0 and csd-1, language), `select`, `seek(us, mode)`, `read(buffer) → size, track, pts, flags`,
  `advance`, `close`; `media_metadata_open(path)`, `get(key)`, `picture`, `close`.
- `desktop-linux`: libavformat (in the `ffmpeg` package the build already needs), with the
  `h264_mp4toannexb` and `hevc_mp4toannexb` filters, since Android's samples have start codes. `ios`:
  AVAssetReader with `outputSettings` nil; a seek makes a new reader with a `timeRange`; metadata from
  AVAsset. `none`: open fails, so `setDataSource` throws `IOException`.

### Tests

- Framework suite `T/framework/media/`: MediaPlayer's states, errors, seeks, loops, ducking and app end over
  the test player, on headless and gtk. MediaCodec, MediaExtractor and MediaMetadataRetriever run real files
  through FFmpeg on gtk. On a build whose codec list is empty the same tests assert `none`'s answers, so the two
  expected failures of :=general-todo::ATL-302=: leave the headless expectations.
- Native: new cases in `media-none` and `media-hooks`; new `media-player-service` (over a fake backend),
  `media-desktop-player`, `media-desktop-codec`, `media-desktop-extractor`, as `media-desktop-sound` does it.
- Media APK (`T/interpreter/apks/media/`): `PlayerActivity` and `CodecActivity` with rows in
  `T/interpreter/media.py`: `media:player` and `media:codec` on headless, `-gtk` and `-ios` versions.
  Phone rows play at volume 0, request no focus and open no prompt.

## Rejected

- Object-level state machine in Java (the first idea): AudioTrack's rules live in shared C already, and
  AOSP's Java expects them below its natives.
- A desired state the backend reconciles (diverger 2): AOSP needs one seek-complete per `seekTo` and exact
  error states; each backend would repeat the reconciling.
- Short files through SoundPool's mixer (diverger 3): two engines that must behave the same across a size
  limit.
- A Java engine interface as the test seam (diverger 5): glue, delivery and app end would stay ungraded.
- A worker thread and queues per codec in shared C (diverger 4): the decoders are synchronous and Java has the
  queues. Its synchronous decoder is kept.
- GtkMediaFile moved as it is: it can't prepare synchronously, and it bypasses the test sink and gain.
- One decoder-to-`media_out` player for iOS too: AVPlayer brings HLS, buffering and the network.
- FFmpeg on iOS: answer 2's ticket.

## Facts (checked 2026-12-24 by reading, unless a command is named)

- Slot and service: `S/slots/media.h`; ownership and app end `S/shared/media_service.c` (`media_service_app_end`
  `:913`, `media_service_app_duck` `:568`); `atl_app_end` `S/shared/app.c:143`.
- A new media kind touches: `media.h`; `S/shared/upcall.h` (media block, `:111`); `media_hooks.{h,c}`
  (prototypes and the `#else` inlines); `J/android/atl/ATLTestHooks.java:228-282` and
  `S/shared/android_atl_ATLTestHooks.c`; `dine-atl/meson.build`: shared `:171-254`, hooks `:256-264`, backends
  `:390-421`, legacy gtk list `:564-566`, gtk dependencies `:588-600`, native tests `:738-779` and
  `:866-884`; the upcall stubs in `T/media/{none,hooks,service,voices,desktop_sound,desktop_speech}_test.c`;
  `S/jni_calls/jni_calls.list:206-216`; the tracked headers in `S/api-impl-jni/generated_headers/`.
- Patterns: GStreamer to PCM `S/backends/media/desktop-linux/sound.c` (`media_voices_decode`); its native test
  with fake streams `T/media/desktop_sound_test.c`; hold and resume `S/backends/media/ios/speech.m`; the
  session `session.m`, `out.m:355-379`; stb_vorbis `sound.m:11-58,152`; delivery to a Handler
  `S/shared/android_location_LocationManager.c`; copy of a descriptor `SoundPool._load`.
- Working today on every build, by reading: `Resources.openRawResourceFd`, `AssetManager.openFd`,
  `ContentResolver.openAssetFileDescriptor` for `file:`, `content:` and `android.resource:` (a `file:` one
  has length -1).
- Absent classes: MediaExtractor, MediaDataSource, MediaTimestamp, PlaybackParams, SyncParams, TimedText,
  VideoView. `new SurfaceView` throws `UnsatisfiedLinkError` on headless and iOS.
- Reach: 0 of the 7 APKs in `third_party/apks` name MediaPlayer, MediaCodec, MediaExtractor,
  MediaMetadataRetriever, Ringtone or VideoView, or hold an audio or video file.
- iOS SDK 27.0, Dine's minimum 17.4. `AVURLAssetOverrideMIMETypeKey` iOS 17 (`AVAsset.h:558`),
  `AVURLAssetHTTPCookiesKey` iOS 8 (`:577`), `AVURLAssetHTTPUserAgentKey` iOS 16 (`:614`), no public key for
  other headers. AVPlayer's KVO comes on the main queue by default (`AVPlayer.h:48-50`); since iOS 16 its calls
  take any thread. `AudioConverterFillComplexBuffer`; `kAudioFormatProperty_FormatList` for HE-AAC's formats;
  format ids for AAC, HE, HE v2, MP3, Opus, FLAC; no Vorbis, no Ogg file type.
- `apps/Dine/Sources/CArtBridge/module.modulemap` links AudioToolbox and AVFAudio, not AVFoundation or CoreMedia.
  `apps/Dine/Resources/Info.plist` has no `NSAppTransportSecurity`.
- This PC: `ffmpeg` 9.1 (libavformat 63.16, libavcodec 63.24), GStreamer 1.28.9 with `uridecodebin3`,
  `hlsdemux2`, `scaletempo`, `souphttpsrc`, `mpg123audiodec`; `gst-libav` is not installed (pacman `extra`,
  1.28.9-3). The `ffmpeg` command has the encoders `aac`, `libmp3lame`, `libopus`, `libx264`.
- Test files, made by :=M7e::T3=: into `T/interpreter/apks/media/res/raw/`, 1 s of a 440 Hz tone:
  `ffmpeg -f lavfi -i "sine=frequency=440:sample_rate=44100:duration=1" -ac 2 -c:a aac -b:a 96k -metadata title="Dine tone" tone_m4a.m4a`;
  the same input with `-c:a libmp3lame -b:a 96k tone_mp3.mp3`; `blip_ogg.ogg` and `blip_wav.wav` are there.
  :=M7e::T7=: adds the codec packets: a script `T/interpreter/apks/media/make_packets.py`, committed, which takes the
  packets and codec data of these files with `ffprobe -show_packets -show_data -show_streams` and writes one
  file per type into `res/raw` (`packets_<type>.bin`: rate, channels, csd, then length-prefixed packets). Its
  sources, not committed: the m4a and mp3 above; `-ar 48000 -c:a libopus tone.opus`; `-c:a flac -frame_size
  16384 tone.flac` (blocks over 64 KiB of PCM); HE-AAC from a wav of the same input with
  `fdkaac -p 5 -b 48k -o tone_he.m4a tone.wav`. :=M7e::T8=: makes its own video clip, as `clip_mp4.mp4` comes later:
  `ffmpeg -f lavfi -i testsrc=size=160x120:rate=10:duration=1 -c:v libx264 -pix_fmt yuv420p -bsf:v h264_mp4toannexb clip.h264`.
- Streams for the by-hand checks, from memory, :=M7e::T6=: checks them with `curl`: http
  `http://ice1.somafm.com/groovesalad-128-mp3`, HLS
  `https://devstreaming-cdn.apple.com/videos/streaming/examples/bipbop_4x3/bipbop_4x3_variant.m3u8`. One that
  is gone is replaced by any other of its kind.
- The legacy video decoder is opened by FFmpeg's names: `h264`, `vp8`, `vp9` (`notes/GPL-purge/rewrite/C5.md`), so
  `MediaCodecList` keeps those names for the video types on gtk.
  :=M7e::T10=: adds `clip_mp4.mp4`:
  `ffmpeg -f lavfi -i testsrc=size=160x120:rate=10:duration=1 -f lavfi -i "sine=frequency=440:sample_rate=44100:duration=1" -c:v libx264 -pix_fmt yuv420p -c:a aac -ac 2 clip_mp4.mp4`.
- The purge that follows (`notes/GPL-purge/parallel-run.md`) has the media files in lane L3 and recuts its lanes
  after this stage. Files below that a writer mustn't open still hold upstream GPL lines.

## Unverified (the task that meets one checks it and records the answer)

- That AVPlayer doesn't activate the audio session by itself while preparing or paused (:=M7e::T6=:, first step).
- Which files AVPlayer opens without an extension, and whether `AVURLAssetOverrideMIMETypeKey` settles it (:=M7e::T6=:).
- What `NSAllowsArbitraryLoadsForMedia` covers: AVPlayer with a remote host and with 127.0.0.1 (:=M7e::T6=:, :=M7e::T13=:).
- Whether AVPlayer's position moves at volume 0 only while it renders (:=M7e::T6=:'s mutation run).
- Which magic cookie AudioConverter wants for AAC, HE-AAC and FLAC from Android's csd-0 (:=M7e::T9=:).
- That AVAssetReader gives compressed samples for mp3 and m4a, one packet per sample or several (:=M7e::T11=:).
- That `uridecodebin3` into an `appsink` loops without a gap, takes every seek mode, and plays HLS through
  `hlsdemux2` (:=M7e::T3=:); that `gst-libav` adds AAC (:=M7e::T1=:).
- How large AVPlayerLooper's gap is (:=M7e::T6=:: position against the clock over ten loops; by ear in :=M7e::T13=:).
- That a session deactivates right after an AVPlayer's pause: `apply()` in `session.m` does so on a change of focus (:=M7e::T6=:).

## Rules every task follows

- `/static/projects/mine/dine/CLAUDE.md` in full. In particular: never build the two Linux ATL builds at once
  (`tools/dine linux build atl`, then `atl-headless`); `tools/dine ios build-atl` needs the Linux build first;
  phone and Linux-build debugging only through `dine-peek` and `dine-debugger`; `tools/dine ios run` before phone
  rows.
- **GPL wall.** Nobody who writes a replacement opens the old file, its git history or its generated
  header, or a diff that shows its lines. The old files: `J/android/media/MediaPlayer.java`,
  `MediaCodecInfo.java`, `MediaCodecList.java`, `MediaMetadataRetriever.java`, and
  `S/api-impl-jni/media/android_media_MediaPlayer.c`, `android_media_MediaCodec.c`. A task deletes the ones it
  replaces unread (`rm`), then writes from AOSP, the SDK and this plan. Subagents get the same rule in their
  brief; a reviewer may read the diff but quotes none of the deleted lines. Only :=M7e::T8=: opens
  `android_media_MediaCodec.c`, and its session writes no other codec code.
- AOSP text comes from the newest release that builds and runs on our ART and libcore: try
  `android-16.0.0_r4`, else an older tag. Behaviour apps see stays that of SDK 29. Fetch with
  `curl -s "https://android.googlesource.com/platform/frameworks/base/+/refs/tags/<tag>/<path>?format=TEXT" | base64 -d`
  (`frameworks/av` for `mediaplayer.cpp`). Each ported file gets its row in `dine-atl/doc/AOSP.md`, and declares
  no native that no build implements.
- Backends hold no JNI. C calls Java only through `jc_*` wrappers (`S/jni_calls/jni_calls.list`). A slot
  function lands with an implementation in every backend; a backend whose own task comes later answers as
  `none`, named in the result file.
- UIKit's thread never waits for an Android thread. iOS entry points on Android threads use
  `@autoreleasepool`. The session changes only on `media_ios_queue()`.
- Phone rows are silent, request no focus and open no prompt.
- A test counts only after a run where it fails without its change; name that run in the result file.
- After adding or fixing tests: `--update-expectations`, with a reason per changed entry.
- No commits by task sessions; the orchestrator commits per task.
- An answer that breaks a decision above, or an Info.plist key other than answer 3's: stop and ask the
  orchestrator.
- "Audible" checks never block a task: they go on :=M7e::T13=:'s list.

## Tasks

Order: :=M7e::T1=: to :=M7e::T15=:, one at a time: they share `meson.build`, `media.h`, `upcall.h`, `ATLTestHooks` and the media
APK. Every task but :=M7e::T0=: holds the Linux build slot. :=M7e::T1=:, :=M7e::T6=:, :=M7e::T9=:, :=M7e::T11=:, :=M7e::T12=:, :=M7e::T13=: and :=M7e::T14=: also hold the phone. Each
task rereads the result files before it, and ends with both Linux builds green, its checks run and, when it
touched anything the iOS build compiles, `tools/dine ios build-atl` green.

### T0 (main session, before the run): this file becomes `notes/M7e.md`

Copy this plan to `notes/M7e.md`. Point the M7e line of `notes/steps.md` and the M7e row and bullet of
`notes/atl-port.md` at it; add `M7e` to the namespace table of `notes/README.md` (active file `notes/M7e.md`).
Nothing committed. The user starts the run with `/orchestrate notes/M7e.md`.

### T1: Baseline, package, AOSP sources, tickets

Repos: superproject (notes, `docs/first-run.md`). Holds the Linux build slot and the phone.
1. Baseline with counts in the result file: `tools/dine test runtime`, `framework` (+`--gtk`, `--one-vm`),
   `interpreter` (+`--gtk`), `native` (+`--gtk`), `apps` (+`--gtk`), `package`, `unit`; on the phone
   `interpreter --ios`, `apps --ios`, `runtime --ios`, `smoke`. Name failures that are already there.
2. Install `gst-libav` and `fdkaac` (`paru -S --noconfirm gst-libav fdkaac`); rows in `docs/first-run.md`. Check: `gst-inspect-1.0 avdec_aac` finds it, and
   `gst-launch-1.0` decodes an m4a to `fakesink`.
3. Fetch into `out/handoff/m7e/aosp/`: `MediaPlayer.java`, `PlaybackParams.java`, `SyncParams.java`,
   `MediaTimestamp.java`, `MediaDataSource.java`, `MediaExtractor.java`, `MediaCodec.java`, `MediaCodecInfo.java`,
   `MediaCodecList.java`, `MediaMetadataRetriever.java`, `Ringtone.java`; `frameworks/av`'s `mediaplayer.cpp`,
   `mediaplayer.h` and `MediaPlayerInterface.h`. Record the tag of each.
4. Tickets in `notes/general-todo.md`, from the next free number (384 is the last today):
   - more formats and codecs, on iOS and gtk (answers 2 and 5): Opus, webm, mkv and network Ogg in
     MediaPlayer on iOS; Vorbis, AMR and G.711 decoders; encoders; Ogg in the extractor on iOS. It points at
     :=general-todo::ATL-381=:;
   - VideoView with `widget/MediaController`'s UI; MediaRecorder; NDK media (default 15);
   - http(s) sources in the extractor and retriever (8), other http headers (9), MediaDataSource read on
     demand (10), speeds and pitches no backend plays (17).
   In `notes/atl-port.md` :=atl-port::M9=:: VideoToolbox, video tracks in iOS's extractor, and a picture in
   MediaPlayer. :=general-todo::ATL-301=: gets M9 as Owner.
5. Correct items :=platform-features::8=: and :=platform-features::9=:: `prepare()` against `prepareAsync()`; the unknown codec
   already throws, and what still ends the process is :=bug-tracker::ATL-303=:; the scope of answers 1 to 6.
Done when: counts, the package, the sources and the ticket codes are in the result file.

### T2: The player in the slot, its service and the test player (C only)

Repos: dine-atl.
1. `media.h`'s player block; `upcall.h`; `none`; `desktop-linux` and `ios` answer as `none` until :=M7e::T3=: and :=M7e::T6=:.
2. `media_player_service.{c,h}` with `mediaplayer.cpp`'s states and errors, per-app lists, holds and drops as
   `media_track`'s, gain times the duck factor, the wait of `prepare()` (ended by a reset, a release or the
   app's end), the event queue, the next player's start at COMPLETED, app end.
3. The test player in `media_hooks`, stepped and real-time.
4. Native tests: `media-none` and `media-hooks` cases; `media-player-service` over a fake backend: every
   call in every state against the table in `mediaplayer.cpp`; a failed prepare in both forms; the next player; a late event
   after a release; app end during a blocked `prepare()`.
Done when: the native suite is green on both builds, with mutation runs (a wrong state allowed; the app end not waking
the wait).

### T3: The player on `desktop-linux`

Repos: dine-atl. The legacy MediaPlayer natives keep serving gtk until :=M7e::T4=:.
1. `S/backends/media/desktop-linux/player.c` as in the Approach: files, http(s), HLS, seek modes, loops without a
   gap, speed and pitch, buffering percent, errors from the bus as `MEDIA_ERROR_*`.
2. `tone_m4a.m4a` and `tone_mp3.mp3` (Facts).
3. Native test `media-desktop-player` on fake output streams: m4a, mp3, ogg and wav play to their last frame;
   the position after a seek; a loop; a missing and a broken file; close while preparing; http and HLS (made with `ffmpeg -f hls`) from a server the test starts on
   127.0.0.1; a server that breaks off.
Done when: green with a mutation run per assertion group.

### T4: MediaPlayer in Java

Repos: dine-atl. GPL wall: `MediaPlayer.java` and its C file are deleted unread.
1. `ATLMediaSource`, `MediaDataSource`, `PlaybackParams`, `SyncParams`, `MediaTimestamp`.
2. `MediaPlayer.java` from AOSP: every `create` and `setDataSource`, all listeners, `seekTo` with modes,
   `setNextMediaPlayer`, `setPlaybackParams`, `getTimestamp`, `getTrackInfo` (default 16), `setVolume`,
   `setLooping`, audio attributes and session ids. DRM, subtitles and routing are left out and named in `doc/AOSP.md`.
3. The glue and delivery; the legacy C leaves `meson.build` and its unused `jni_calls.list` entry goes.
   `MediaMetadataRetriever.java` uses the old player: delete it unread and write AOSP's API over MediaPlayer's
   duration only; :=M7e::T12=: completes it.
4. Tests: framework `MediaPlayerTest` on the stepped player: states and their exceptions, prepare in both
   forms, completion, loop, seek-complete per seek, a main thread blocked while events go to another Looper,
   each kind of source (one closed right after `setDataSource`), the leftover file sweep.
Done when: framework `media` is green on both builds with mutation runs; `tools/dine test unit` is green.

### T5: MediaPlayer with focus, app end and the APK rows

Repos: dine-atl.
1. Duck, the speech check, `isMusicActive`, `media_java_app_end` (Approach, "Duck, app end").
2. Framework tests: a ducked app's player gets quieter and comes back; a speaking one hears `CAN_DUCK`;
   `isMusicActive`; one of two playing apps ends and its player with it.
3. `PlayerActivity` with rows `media:player` (headless:
   `prepare` throws, `prepareAsync` reaches `onError`) and `media:player-gtk` (real-time test player).
Done when: framework `media` and the rows are green on both builds with mutation runs.

### T6: The player on the phone

Repos: dine-atl; superproject (`module.modulemap`: AVFoundation, CoreMedia; `Info.plist`; `AtlView.swift`
tiles). Holds the phone.
1. First, the Unverified items on AVPlayer and the session. If AVPlayer activates the session on its own
   while Dine holds it, find a way to keep it from doing so, or stop and ask.
2. `player.m` as in the Approach: hold and resume, seek modes to tolerances, loops (default 18), speed,
   buffering, `NSError` to `MEDIA_ERROR_*`, the mime from the first bytes; Ogg Vorbis through stb_vorbis.
3. `NSAppTransportSecurity` with `NSAllowsArbitraryLoadsForMedia` only.
4. Row `media:player-ios`: m4a, mp3 and ogg from `res/raw` and one m4a over `http://127.0.0.1` from a server
   inside the APK (with range requests): prepared, the position advances at volume 0, seek, completion; a
   webm header reaches `onError`. `ByHandActivity` buttons: play m4a, mp3, ogg; an http and an HLS stream; a
   focus-taking player.
Done when: the row is green, and red in three mutation runs: `play` never called; the ogg branch off; hold and resume
swapped out for nothing. The last is read by `dine-debugger` for an m4a and an Ogg player, with Dine sent Home and
back: the position stands still while away. `dine-debugger` also reads that a focus change during playback
deactivates and activates the session without an error; with another app's sound it is :=M7e::T13=:'s.

### T7: Audio decoding: the slot, Java, `desktop-linux`

Repos: dine-atl. GPL wall: this session never opens `android_media_MediaCodec.c`; `MediaCodecList.java` and
`MediaCodecInfo.java` are deleted unread. `MediaCodec.java` is ours and may be read.
1. The slot's codec block; `none`; `desktop-linux/codec.c` (libavcodec, libswresample); `ios` answers as `none`
   until :=M7e::T9=:.
2. The audio natives are a class of their own, `android.atl.ATLMediaCodec`, with `S/shared/android_atl_ATLMediaCodec.c`:
   MediaCodec's generated header holds the legacy natives and stays closed to this session. Codecs belong to the
   app and close at its end.
3. `MediaCodec.java` as in the Approach; `video/*` keeps calling the legacy natives. `MediaCodecList` (both
   kinds, `findDecoderForFormat`) and `MediaCodecInfo` from AOSP.
4. `make_packets.py` and its files (Facts). Tests: native `media-desktop-codec`; framework `MediaCodecTest`: AAC, MP3, Opus and FLAC packets to PCM with the
   expected frame count and the 440 Hz tone found in it; timeouts; the format change; a FLAC block larger than one output buffer; HE-AAC's doubled
   rate; end of stream; flush; the callback mode; `none`'s answers where the list is empty.
Done when: green on both builds with mutation runs; :=general-todo::ATL-302=:'s two expected failures are gone.

### T8: The legacy video codec file

Repos: dine-atl. The one task that opens `S/api-impl-jni/media/android_media_MediaCodec.c`.
1. Remove its audio part, unused since :=M7e::T7=:.
2. :=bug-tracker::ATL-303=:: every `exit` becomes an exception in Java or a dropped frame. The two on the
   hardware path run only with VAAPI frames, which this PC may not have: then they are checked by reading, and
   the result file says so.
   :=bug-tracker::ATL-368=:: the join of csd-0 and csd-1 becomes a small C function of its own file that copies each
   buffer's own size.
3. The codec and every frame it scheduled each hold a reference to the SurfaceView widget, and every one is
   dropped on GTK's main context, as `release()` also runs from `finalize`: the codec's part of
   :=bug-tracker::ATL-367=:.
4. Checks: a native test of the join, built with `-fsanitize=address`, with csd-0 of 100 bytes and csd-1 of 10; a gtk
   framework test that decodes `clip.h264` (Facts) into a SurfaceView, releases the codec with frames still
   scheduled, and sees no fault. `ByHandActivity` gets a button that shows the clip, for :=M7e::T13=:'s list.
Done when: the join's test is red with the old sizes and green after; the gtk test is green.

### T9: Audio decoding on the phone

Repos: dine-atl. Holds the phone. GPL wall as :=M7e::T7=:.
1. `S/backends/media/ios/codec.m`: AudioConverter for AAC, HE-AAC, MP3, Opus, FLAC; types listed only when
   `kAudioFormatProperty_DecodeFormatIDs` has them; the cookies from the Unverified list.
2. `CodecActivity`: :=M7e::T7=:'s packet files decoded, with frame count, rate and the tone's frequency logged. Rows `media:codec`, `-gtk`, `-ios`.
Done when: `media:codec-ios` finds the 440 Hz tone for every type, and fails with the cookie left out where one is
needed.

### T10: MediaExtractor: the slot, Java, `desktop-linux`

Repos: dine-atl (`meson.build`: `libavformat`).
1. The slot's extractor block; `none`; `desktop-linux/extractor.c`; `ios` answers as `none` until :=M7e::T11=:.
2. `MediaExtractor.java` from AOSP over `ATLMediaSource` (default 8); DRM and casting left out.
3. `clip_mp4.mp4` (Facts). Tests: native `media-desktop-extractor`; framework `MediaExtractorTest`: track formats,
   samples in order with times and flags, start codes and csd in H.264, every seek mode, two selected tracks, a
   broken file; extractor into codec gives the tone for m4a, mp3 and mp4.
Done when: green on both builds with mutation runs.

### T11: MediaExtractor on the phone

Repos: dine-atl. Holds the phone.
1. `S/backends/media/ios/extractor.m`: audio tracks through AVAssetReader (default 7), single packets as samples,
   csd-0 as Android gives it, seeks by a new reader. A file iOS can't open fails.
2. `CodecActivity` also runs extractor into codec for m4a, mp3 and mp4, in the three rows.
Done when: `media:codec-ios` finds the tone from all three files; the mp4 lists one track; red with the seek ignored.

### T12: MediaMetadataRetriever and Ringtone

Repos: dine-atl. Holds the phone. GPL wall: write the retriever from AOSP and :=M7e::T4=:'s version.
1. The slot's metadata block in three backends; `extractMetadata` for duration, title, artist, album, album
   artist, genre, year, track number, mime, bitrate, has-audio, has-video, width, height, rotation;
   `getEmbeddedPicture`. `getFrameAtTime` answers null: :=atl-port::M9=:'s.
2. `Ringtone` over MediaPlayer: `play`, `stop`, `isPlaying`, looping, volume, attributes.
   :=general-todo::ATL-337=: keeps what is left (default 14).
3. Tests: framework `MediaMetadataRetrieverTest` and `RingtoneTest`; the title and duration of `tone_m4a.m4a` in the
   codec rows, phone included.
Done when: green with mutation runs.

### T13: By-hand checks

Holds the phone. `tools/dine ios run` first. One list to the user through the orchestrator, in this order. A
fix a check needs is made here, with its rows rerun:
1. Phone: m4a, mp3 and ogg are heard; the loop's gap, if any (default 18); speed 1.5 keeps the pitch.
2. An http radio stream and an HLS stream play. With the Info.plist key taken out, the http one fails (records what
   the key does).
3. The ringer switch mutes a player without focus and not one with it; Music in another app mixes, stops and
   comes back, as :=atl-port::M7d=: decided.
4. Siri during playback, then Home and back: playback goes on from its place, and Music isn't stopped by a paused
   player.
5. gtk: m4a, mp3 and ogg are heard; H.264 in a SurfaceView shows its picture (:=M7e::T8=:).
Done when: each answer is recorded.

### T14: Release build and whole-stage runs

Repos: dine-atl (expectations), superproject. Holds the phone.
1. Every suite of :=M7e::T1=:'s baseline, Linux and phone, with `--update-expectations`.
2. `DINE_RELEASE=1 tools/dine ios build-atl`, then `ios run`: the bundle check is green and the Info.plist has
   the ATS key; then the dev build again.
3. `nm` of the headless `.so` and the iOS `.a`: every native of MediaPlayer, the audio codec, the
   extractor and the retriever is defined. `git grep` finds no GtkMediaFile in dine-atl's code.
Done when: no regression against :=M7e::T1=:; every number is in the result file.

### T15: Docs as built

Repos: superproject notes, dine-atl `doc/`.
Items :=platform-features::8=: and :=platform-features::9=: "as built" to `notes/done/platform-features.md`; the opening
paragraph of `notes/platform-features.md`; the :=atl-port::M7e=: status; `notes/decisions.md`; `doc/AOSP.md`,
`doc/Architecture.md`, `tests/README.md`, `docs/first-run.md:97-101` (GtkMediaFile); closed:
:=general-todo::ATL-302=:, :=bug-tracker::ATL-303=:, :=bug-tracker::ATL-368=:; narrowed: :=general-todo::ATL-337=:,
:=bug-tracker::ATL-367=:, :=general-todo::ATL-301=:. Checks nobody ran get a code. The new and deleted files go into
the "Facts" of `notes/GPL-purge/parallel-run.md` for :=GPL-parallel::P2=:. `notes/steps.md`: M7e done,
:=GPL-parallel::P2=: next. This file moves to `notes/done/M7e.md` with its row in `notes/README.md`.
Done when: the Unverified list is reread against the result files and nothing in it is without an answer or a code.

## Checks for the whole stage

- `tools/dine linux build atl`, then `atl-headless`; `tools/dine ios build-atl`, dev and `DINE_RELEASE=1`.
- No regression against :=M7e::T1=:'s baseline in any suite.
- `media-player-service` and `MediaPlayerTest` catch a wrong state or a lost event; `media-desktop-player` a player that
  drops frames; `media:player-ios` one that never renders; `media:codec-ios` a decoder or extractor whose sound isn't
  the tone. Each with its mutation run.
- Implied inputs, each in the task that owns the code: `release()` during `prepareAsync()` (:=M7e::T2=:); a resource
  inside the APK at an offset (:=M7e::T4=:); a call during playback (:=M7e::T6=:'s hold, :=M7e::T13=:); a stream that breaks off (:=M7e::T3=:); two apps
  playing at once, one ending (:=M7e::T5=:).

## Review focus

- No AVPlayer plays while the session is held, interrupted or away; no session change off its queue.
- No upcall waits, least of all on UIKit's thread; no event reaches a released player or an ended app.
- The temporary files' lifetime: the player's, not the call's.
- The GPL wall: which session opened which old file.
- MediaCodec: no busy decode loop, no output lost at a flush or the end of the stream.

## State

- Frame HEADs, all trees clean, so no snapshot: dine `6abbd7f` (branch `main`), dine-atl `3341b7f6` (branch `dine`),
  dine-art `225eb1ae`.
- Plan file: `/home/liava/.claude/plans/robust-squishing-corbato-of-14df8b4f-7b6d-4c16-a4a7-85c1a8ab84f7.md`; becomes
  `notes/M7e.md` in :=M7e::T0=:.

## Review notes

Reviewer round 1 (verdict: fix first; 6 major, 8 minor, a pre-mortem): all applied.
- Ogg players on iOS join the hold; `began()` is a third call site; AVPlayerLooper named, with its gap (18).
- Test data: `fdkaac`, the packet script in the task that first needs it, a video clip and a testable csd join.
- Frames already scheduled hold their own widget reference, dropped on GTK's main context.
- The audio codec's natives in a class of their own, so the GPL wall holds.
- When a descriptor is dupped and copied; pitch; oversized frames; the next player; stream addresses; codec names.
- From the pre-mortem: the MediaPlayer task split in two; a focus change during playback checked on the phone.
- Left: the test player reads a file as raw PCM, so real gtk decoding is graded only by
  `media-desktop-player` and by ear. The by-hand task waits for the user and holds up the two after it.

### T16: Fixes from the final review (added during the run)

Two reviewers read the whole stage's change after :=M7e::T12=: and found 12 minor faults and one older one. This
task fixed them before :=M7e::T14=:, and added the phone row `media:away-ios` with the harness verb `away`.
