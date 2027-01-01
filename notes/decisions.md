<!-- SPDX-License-Identifier: MIT -->
# Decisions

Short entries that steer porting upstream changes into our forks. Newest first within a section.

## dine-atl

- Our delta: `git diff upstream/master...dine`. Local `master` lags upstream.
- Upstream isn't merged: read its commits since the last merge and reimplement the wanted ones
  by hand.
- Last merge: upstream d658957d (2026-10-20). The clean-room run below covers upstream up to 2db81583; hand
  ports start there.
- The upstream ATL commits of the range that `notes/GPL-purge/future-dirty-ATL-upstream-spec.md` names
  are covered by the clean-room run `notes/done/ATL-clean-18-12-26.md`, which built their behaviour
  from that spec: don't merge or port them. Not taken: the generated upcall layer (we have `jc_*`) and
  the `CookieManager` changes (:=general-todo::ATL-358=:).
- The files that run rewrote (`notes/GPL-purge/rewrite/areas.md` lists them) were written without
  their old text, as AOSP's code or ours. Upstream edits to them don't apply; build the behaviour from a description.
- View, ViewGroup and ViewConfiguration are AOSP 10's, with the toolkit node's calls where AOSP has
  RenderNode and ViewRootImpl. A node holds its view weakly, so a view no Java code holds is collected
  with its node, except on gtk a SurfaceView, and a view that a SeekBar's or Spinner's listener, a
  Spinner's adapter or the last InputConnection reaches: natives hold those strongly
  (:=bug-tracker::ATL-367=:).
  `ViewGroup.LayoutParams` and `ui.h`'s params have no gravity or weight; AOSP's subclasses keep them. A
  node's own content is drawn from `View.onDraw`. SDK members ATL doesn't use are left out
  (`licensing/AOSP.md`).
- `process_mode`: each `host` declares in `meson.build` whether it runs one app per process, several in one, or
  either; gtk is per-process today (:=general-todo::ATL-479=: adds one-process). A build with `jni_calls_dir` compiles no Java, cross or native (headless-one).
- SQLite: `LOCALIZED` and `UNICODE` compare with ICU. `android_metadata` stores the locale and the collators' versions;
  a writable open that finds another value rebuilds the indexes of both. The default cursor window takes one row of any
  size. `android_id` is the file `android_id` in the prefix.
- `Settings` answers a set-up phone's defaults; an app can't write (`put*` throws, or returns false for a target below 23
  that declares `WRITE_SETTINGS`). `MediaStore` never asks a provider by itself: only an app's own query opens the picker.
- GL on gtk: an app's window surface is a real host surface nobody sees; a swap copies it into a texture GTK imports.
- gtk's light or dark look follows the shown activity's theme (dark for a bright `textColorPrimary`), the app's night mode
  the desktop. GTK has one scheme for all windows, so a dialog with another theme gets its activity's.
- Activities and fragments: `android.app`'s fragment stack and loaders are AOSP 10's, `Activity` is
  AOSP's method bodies around `src/shared/activity.c`. State is saved at every stop, before `onStop` for
  a target below 28, and only `recreate()` gives it back; `recreate()` keeps fragments, loaders and
  retained instances. The missing-super check covers app classes only, since ATL's own classes don't
  all call through.
- `android.preference` is AOSP 10's, `SeekBarVolumizer` from `android-8.1.0_r81`. Its layouts moved 41
  private layout ids of `com.android.internal.R`: code compiled against that class has to be rebuilt;
  no public id moved.
- Accounts are ours below AOSP's API: `AccountManager` per app over the tables of `ATLAccountStore` in
  `registry.sqlite`. Passwords and tokens are plain text in it (:=general-todo::ATL-343=:), and
  no authenticator runs (:=general-todo::ATL-341=:).
- Audio output and recording are in the `media` slot: AOSP 10's `AudioTrack`, `AudioRecord`,
  `SoundPool` and focus rules (`ATLAudioFocus`, one stack for every app of the VM) over
  `src/shared/media_service.c`. Upstream's natives (`api-impl-jni/audio/`) are gone: port its ALSA
  edits to `src/backends/media/desktop-linux/` (`out.c`, `in.c`, `volume.c`); its Java edits don't
  apply. As built: :=platform-features::6=:, :=platform-features::7=:.
- SoundPool's voices are mixed by us into one stream on gtk and iOS (`src/shared/media_voices.c`); a
  backend only decodes (GStreamer; ExtAudioFile and stb_vorbis). Upstream's GtkMediaFile per sound isn't
  taken: a stream per beep crackles, and it has no rate or separate left and right gain.
- An app's volume call does nothing on iOS (:=general-todo::ATL-379=:).
- Media playback is in the `media` slot: AOSP's `MediaPlayer` over `src/shared/media_player_service.c` (mediaplayer.cpp's
  states). Upstream's GtkMediaFile native (`android_media_MediaPlayer.c`) is gone and its edits don't apply; the
  desktop player is `src/backends/media/desktop-linux/player.c`. As built: :=platform-features::8=:.
- gtk's player opens local files with GStreamer's `uridecodebin` and URLs with `uridecodebin3` (HLS needs it): with
  GStreamer 1.28.9 on an overloaded CPU `uridecodebin3` lost 13 of 960 local opens, with no frame, error or end,
  and 0 of 1440 over http; `uridecodebin` lost 0 of 1920.
- iOS loops a MediaPlayer on AVQueuePlayer with fresh items of the asset behind the playing one, not with
  AVPlayerLooper, which replaces the playing item when `setLooping` comes during playback.
- `MediaPlayer.createVolumeShaper` and AudioTrack's are left out: no backend ramps a gain (:=general-todo::ATL-393=:).
- MediaCodec's audio, MediaExtractor and MediaMetadataRetriever are ours over the slot (`codec`, `extractor` and, on
  iOS, `metadata` in each media backend). Upstream edits to `MediaCodec`'s audio natives, `MediaCodecList`,
  `MediaCodecInfo` and `MediaMetadataRetriever` don't apply; its video edits still go to
  `api-impl-jni/media/android_media_MediaCodec.c`, until the GPL purge replaces that file. As built:
  :=platform-features::9=:.
- Speech is in the `media` slot: AOSP's `TextToSpeech` over `src/shared/speech_service.c`, one queue per
  app. A flush or `stop()` drops the calling object's utterances only, as AOSP keeps a queue per
  caller. Only the desktop build links libspeechd. As built: :=platform-features::22=:.
- `Parcel` keeps ATL's stored layout, which `PackageCodec` writes into the registry; a read past the end
  answers 0 or null, as AOSP's.
- A file whose header says `From <AOSP path> at <tag>, unmodified.` is AOSP's text at that tag as
  it stands (`licensing/AOSP.md`). An upstream edit to one is not ported, and a change the
  fork needs goes to its callers, so the file stays AOSP's.
- Keystore: AOSP's provider layout (`AndroidKeyStoreProvider`, `AndroidKeyStoreBCWorkaroundProvider`,
  the SPIs) over `ATLKeystore` and the `system` slot; upstream's `AndroidKeyStore.java` and
  `KeyGenerator.java` are gone. Its libsecret native (`android_security_keystore_AndroidKeyStore.c`)
  is `src/backends/system/desktop-linux/keystore.c`, with the same schema (the package) and blob
  layout, so keys it stored stay readable. Port its libsecret edits there; its Java edits don't
  apply.
- Wallpaper and push: upstream's `android_app_WallpaperManager.c` is
  `src/backends/system/desktop-linux/wallpaper.c`; its UnifiedPush code in `android_content_Context.c`
  is `src/backends/system/desktop-linux/push.c`, with the two XMLs beside it, exported from
  `ATLPush` and delivered through `src/shared/push_service.c`. Port its portal and D-Bus edits there.
- Location: AOSP's `Location`, `Criteria`, `LocationProvider`, `LocationRequest` and a
  `LocationManager` per app with LocationManagerService's client rules, over the shared location
  service (`src/shared/location_service.c`); upstream's libportal native
  (`android_location_LocationManager.c`) is `src/backends/device/desktop-linux/location.c`, with
  `gps` and `network` in place of `"xdgportal"`. Port its portal edits there; its Java edits don't
  apply.
- Runtime permissions (ours): `ATLPermissions` asks AOSP's question for location, activity
  recognition and the microphone and keeps the answers in the registry; `checkPermission` reads it
  for those, and upstream's `ATL_UGLY_ENABLE_LOCATION` grant is now the gtk host's access for
  location, and `ATL_UGLY_ENABLE_MICROPHONE` the one for the microphone. Upstream edits to
  `Activity.requestPermissions` don't apply.
- Cache dir: `Context.getCacheDir` is AOSP's `<data dir>/cache`, made on every call; upstream's
  `/tmp/atl_cache/<pkg>` (the iOS sandbox can't create it) and its edits there don't apply.
- Shell: upstream's `nativeOpenURI`, `nativeOpenFile`, `nativeShareFile` (the share dialog),
  `nativeFileChooser` and `ATLMediaContentProvider`'s `native_open_media_folder` are the `shell`
  slot's `src/backends/shell/desktop-linux/` (`open.c`, `share.c`, `pick.c`); port upstream's GTK and
  portal edits there. Starts go through `ContextImpl.atlStartActivity` with AOSP's resolution and
  the host's entries (`ATLShell`): upstream's routing edits in `ContextImpl.startActivity` and
  `Activity.startActivityForResult` don't apply. Picks hand apps `content://atl.picked` URIs, never
  `file://` paths.
- MIME: `MimeTypeMap` is AOSP's on libcore's `MimeUtils`, and a `file://` query answers null, as
  AOSP; upstream's table edits and its `native_query_file_info` (GIO) don't apply. GIO's content
  type is `src/backends/shell/desktop-linux/mime.c`; a picked file it has no type for gets `MimeTypeMap`'s, then
  `application/octet-stream`, as AOSP's `FileSystemProvider`.
- Clipboard: AOSP's `ClipData`, `ClipDescription` and both `ClipboardManager`s, a manager per app
  over `ATLClipboard` and the `system` slot; upstream's GdkClipboard native is
  `src/backends/system/desktop-linux/clipboard.c`. Port its GTK edits there; its Java edits don't
  apply.
- D-Bus intents: upstream's `intent_serialize`, `intent_deserialize` and
  `intent_actionname_from_type` (`gtk_util.c`) and the GVariant parcel natives are the gtk host
  backend's (`src/backends/host/gtk/intents.c` and the parcel files); `nativeStartExternalService`
  is the host calls `host_starts_external_services` and `host_start_external_service`. Port
  upstream's edits there.
- Connectivity: AOSP's `ConnectivityManager` and `android.net` value classes, a manager per app
  over the shared connectivity service (`src/shared/connectivity_service.c`); upstream's
  GNetworkMonitor native is `src/backends/device/desktop-linux/connectivity.c`, which runs its own
  monitor on its own thread. Port upstream's monitor edits there; its Java edits don't apply.
- Vibrator: AOSP's `Vibrator`, `SystemVibrator` and `VibrationEffect` over the shared vibrator
  service (`src/shared/vibrator_service.c`, after AOSP's VibratorService); upstream's gudev natives
  are the `device` slot's `src/backends/device/desktop-linux/vibrator.c`. Port upstream's evdev
  edits there; its Java edits don't apply.
- Permissions: `PackageManager.checkPermission` grants AOSP's normal permissions to a package
  that requests them (`PlatformPermissions`, generated); upstream's grants for storage and c2dm
  stay (location's and the microphone's went to `ATLPermissions`, above).
- Intent filters: AOSP's `IntentFilter` and `PatternMatcher`, `Intent.resolveType`, and
  `parseIntent`'s `<data>` and priority (the filter keeps it; `IntentInfo` has no `priority`).
  PackageManager and broadcasts match with the type a content URI's provider gives. Upstream's
  edits to the two classes don't apply; port its `parseIntent` edits onto AOSP's.
- Sensors: AOSP's `android.hardware` sensor classes, a `SystemSensorManager` per app over the
  shared sensor service (`src/shared/sensor_service.c`); upstream's IIO native is the `device`
  slot's `src/backends/device/desktop-linux/sensors.c`. Port upstream's IIO edits there; its
  `SensorManager` Java edits don't apply, and its TYPE_ORIENTATION from the location bearing has no
  counterpart (a machine without IIO lists no sensors).
- The NDK's sensors, configuration and trace (`src/libandroid/{sensor,configuration,trace}.c`, gtk
  builds only) are C ports of AOSP 10's: sensors over the same service, `AConfiguration` over
  libandroidfw's `ResTable_config`. Upstream's edits to its stubs don't apply.
- The cli host's `-c` (ours): `back`, `minimize`, `restore` and the input lines, read with read(2),
  since stdio's stdin lock held by `getline` hung an app that exited between lines
  (:=bug-tracker::ATL-188=:); `tap <text>` skips a node whose middle an ancestor's bounds cut
  off and says `tap: off screen` (:=bug-tracker::ATL-186=:); with test hooks,
  `ATL_DBG_ATTACH` lets a sibling lldb attach (`PR_SET_PTRACER_ANY`). Its `dump` waits until no Java
  message is due (`atl_upcall_looper_message_due`, test hooks; :=bug-tracker::ATL-189=:).
- `Window.atlSoftInputState` (ours) posts the window's soft-input state; it skips its hide when the
  IMM got a show request after the post (:=bug-tracker::ATL-190=:).
- Touch input follows AOSP's input stack where upstream's toolkit-driven input doesn't. A gesture
  goes to the window its DOWN went to (records: `ui_window.touched`, an activity's root or a window
  over it); a window that is removed or hidden (`ui_window_remove_activity`,
  `ui_window_show_activity` with another root, `ui_window_set_roots`) gets a CANCEL, posted, and the
  rest of the gesture goes nowhere: `InputDispatcher::setInputWindows` ("touched window was
  removed") for a window `InputMonitor.accept` leaves out because `cantReceiveTouchInput` holds
  (`hiddenRequested`). The posted CANCEL is dropped when the root's decor is detached by then.
  gtk's `input_root_gone` does the same. Pointer ids are
  the lowest free one, as `InputReader`'s (first finger 0), kept in `src/shared/pointers.c`, which
  gtk and uikit share; a touch event goes to Java as a copy taken after the tracker updated, so an
  app that ends the gesture inside its own UP leaves nothing stale. A canceled key press is an UP
  with `FLAG_CANCELED` (`struct atl_key.canceled`).
- A scroll node's toolkit pan follows `ScrollView`'s and `HorizontalScrollView`'s interception: a
  `requestDisallowInterceptTouchEvent(true)` from a view under it reaches the node
  (`ui_scroll_disallow_intercept`) and keeps the gesture until its end, a vertical node with
  nothing to scroll takes no drag, a horizontal one does. headless carries all three; gtk's scrolled
  window never sees a gesture Java took; uikit's `alwaysBounceVertical` is off and the refusal is
  not carried (:=bug-tracker::ATL-142=:).
- The main Looper yields to the platform loop: after each message `nativePollOnce(0)` asks
  `loop_main_yield`, and with posts queued (layout, frames, input; on glib any waiting source)
  `Looper.loop()` returns, the posts run and the dispatch comes again. A dispatch's first poll
  never yields, so loop work that queues itself again can't hold the messages up. Upstream returns
  false for a zero timeout; port MessageQueue edits onto this (`android_os_MessageQueue.c`).
- Loop backends keep a wake apart from the scheduled deadline: a `loop_main_schedule` after a wake
  of the same dispatch doesn't undo it (poll's `woken`, glib's `woken` under `wake_lock`,
  cfrunloop's `dispatch_pending`). Upstream's two `g_source_set_ready_time` calls race.
- Activity lifecycle state is native code's: `Activity.lifecycle` (created, started, resumed,
  stopped) replaces upstream's `paused` and `stopped`; `activity_step_down` pauses and stops
  whatever the activity reached, so a `finish()` inside onStart or onResume still pairs its calls,
  and one inside onCreate goes on to onDestroy in `activity_start`.
- Activity results follow AOSP: `setResult` only stores; a finish hands the result to the
  caller's record (`atlFinishing`), and the caller gets it at its next start, ahead of onRestart
  (`atlDeliverResults`). `startActivityForResult` posts its start as `Context.startActivity` does.
  Upstream calls `onActivityResult` from inside `setResult`.
- An app ends when its stack is still empty after the messages queued at the finish ran: the
  check is a message of its own (`nativeEndIfEmpty`), and the close a loop post. An instrumented
  app (`ATLLoadedApp.instrumented`) ends only with its instrumentation.
- `onWindowFocusChanged(true)` has one sender: `activity_window_ready` for the activity that is
  current at the window's first layout, `activity_focus` from then on. The gtk host reports the
  window ready under an instrumentation too.
- `Instrumentation.waitForIdleSync` is AOSP's (an IdleHandler on the app's main queue); upstream
  left its body commented out.
- Shared graphics follow Skia where the toolkits differ: gradient stops go through `shader_ramp`
  (a pair of stops with different alpha is cut into pieces, so the blend follows Android's
  premultiplied one), strokes get miter limit 4, fill-and-stroke covers the union once
  (`draw_shape`, `draw_path`, gsk's `paint_draw` for a plain color; :=bug-tracker::ATL-123=:), `Path.arcTo` takes its sweep mod 360,
  a round rect's radii follow SkRRect on every backend (`path_fit_round_rect_radii`), a new Paint's
  stroke width is 0, `drawCircle` of a radius of 0 or less draws nothing, `drawOval` sorts its rect.
- `Paint.FILTER_BITMAP_FLAG` is the gfx paint's `filter_bitmap` (`gfx_paint_set_filter_bitmap`),
  set on a new or reset Paint as Android's `HIDDEN_DEFAULT_PAINT_FLAGS` have it: a scaled bitmap is
  sampled bilinearly with it and at the nearest texel without it (gsk `GSK_SCALING_FILTER_*`, cairo
  `CAIRO_FILTER_*`, CoreGraphics `kCGInterpolationLow` and `kCGInterpolationNone`; bitmap shaders
  and a BitmapDrawable's paint flag, from `setFilterBitmap`, `getPaint`, `android:filter` and a copy of
  its constant state, follow it too). A draw with no Paint is Skia's default
  one, so nearest, as AOSP's `SkiaCanvas::drawBitmap` with a null paint at matching densities
  (:=bug-tracker::ATL-24=: for the density cases; `ATLCanvas`'s own default paint);
  `Bitmap.createScaledBitmap`'s filter argument
  sets the flag. Upstream's `setFilterBitmap` is empty: port its Paint flag code onto this.
  `ATLCanvas.drawBitmap` takes a float destination (`native_drawBitmap`:
  float rects, `has_src`), and a source or destination with no area draws nothing, decided once in
  that native.
- `Paint.getFlags` reports AOSP's hidden defaults (`DEV_KERN_TEXT_FLAG`, `EMBEDDED_BITMAP_TEXT_FLAG`,
  `FILTER_BITMAP_FLAG`; the constructor and `reset` set them) and the bits `setFlags` was given
  (`isAntiAlias` reads its flag, which no backend honours: :=bug-tracker::ATL-137=:);
  `getLetterSpacing` is what was set, 0 by default (upstream's answers 1 and so does TextPaint's).
  `Canvas.drawPoint` draws what Skia's `SkDraw::drawPoints` does (a device pixel for a hairline, a
  square of the stroke width, a circle with a round cap), `drawARGB` is `drawColor`, and
  `Bitmap.createBitmap(..., matrix, filter)` takes the transformed bounds as AOSP's.
- gsk's Paint text takes `\n`, `\r`, U+2028 and U+2029 as zero-width spaces (`to_utf8`), so
  `measureText` and `drawText` stay on one line as record's do; Pango would break the layout there.
  `android.text.Layout` splits its paragraphs before asking.
- The Java jars are built by our own clean-room `build-aux/java_jar.py`
  (`GPL-purge/java-jar-spec.md`): one full javac over every source in the target's folder on
  each Java edit, no source list, no ant. It writes into `src/api-impl-jni/generated_headers` only
  the headers whose text changed, because our two Linux build dirs share them, and deletes a header
  whose class lost its natives. Upstream's `build.xml` files and Java source lists aren't taken; a
  changed javac flag is ported onto the script.
- The keyboard is the host's IME inset (`atl_window_insets.ime`). adjustResize lays a window out
  above it (`windows_area`). Not implemented yet: `getRootWindowInsets()` with the keyboard in it, as on
  Android (:=bug-tracker::ATL-532=:); the insets end at the smaller window. adjustPan moves its root by a per-window
  offset in `windows.c`, which `View.getLocationInWindow` subtracts (AOSP's `mCurScrollY`);
  unspecified resizes while a scroll container shows. Upstream IME or `softInputMode` code is ported
  onto `Window`'s `sendSoftInput`/`updatePan`.
- Bar flags reach the host in `struct ui_frame`: fullscreen, `cover_top` (the activity window runs
  under the status bar: layout-fullscreen flags, or a cutout mode that takes the notch), hide
  navigation, immersive; `InsetsController` maps onto the same flags. A hidden bar's visible inset
  is 0, its maximum kept.
- Night is per app (`atl_nav_set_night`, each host for each app): the app's configuration and every
  Resources it made (a weak list in `ATLLoadedApp`) take it, then Application and the activities
  whose manifest's `configChanges` covers uiMode hear it; others keep theirs (recreation:
  :=multi-app::MA5=:). The Resources caches get Java change bits, as AOSP's, and drop a drawable on any change,
  since ATL's drawables keep no changing configurations (`CONFIG_NATIVE_BITS` is empty).
- Bitmaps are ours: `struct gfx_bitmap` (`src/shared/bitmap.c`) holds premultiplied ARGB words
  that never move, stored per config as Android 10's Skia does (lowp rounding; ARGB_4444 made as
  ARGB_8888 except by `copy`). A Canvas(Bitmap) draws into them at once through its own context
  (`gfx_canvas_new_bitmap`): record and gsk with cairo (`src/backends/gfx/cairo/`, gsk's content as
  GSK nodes), CoreGraphics a CGBitmapContext with its own layers and per-pixel blends. Display
  images are copies per change; nothing locks the pixels, as on Android. Row bytes are Skia's (width
  x bytes per pixel), `Config.nativeInt` AOSP's; every Bitmap native is shared. Picture records
  Canvas calls in Java. Upstream's GdkTexture bitmaps and `getTexture()` are gone: port Bitmap fixes
  onto the shared words.
- Blend modes are SkBlendMode's numbers everywhere (`enum gfx_blend`; `PorterDuff.Mode.nativeInt` as
  AOSP's), and every draw, layer, ComposeShader and color filter takes them; `src/shared/blend.h`
  holds Skia's formulas for the CPU paths. A view's blend mode reaches only the view's own drawing
  (on gsk its children's too), a layer by default: gsk pushes an isolation for each Java-drawn view
  (`WrapperWidget`; unverified: no run shows its effect, :=general-todo::ATL-127=:), CoreGraphics draws each view in its own layer. Android without a layer reaches
  the window (the draw app's CLEAR rect shows black on a device). gsk's PLUS and MODULATE are GSK's
  arithmetic node, which GTK makes only through its node parser (`parse_arithmetic`). Gaps: :=bug-tracker::ATL-52=:
  (phone views).
- Several apps per VM: the loop slot has an instance per Android main thread (`struct loop_main`,
  `app->loop`; glib keeps one, gtk runs one app); the cli host runs each `-l`/`--instrument` group
  on its own thread, artbridge each `dine_atl_run`, and artbridge makes the VM on a thread of no app when Dine opens
  (`dine_atl_open`), so nothing in the VM's setup may count on an app. An app ends through `host_app_end`
  (`Instrumentation.finish` ends its app, not the VM); every Instrumentation line carries
  `[<package>] `.
  `AsyncTask`'s executors are the calling app's. Upstream loop, host or Instrumentation edits are
  ported onto the instance, the per-app thread and the end hook.
- A package runs again in the same process: `ATLInstaller.prepareApp` claims it first, waits for the end of its last run and collects what that
  had open (`multi-app-support/design.md` "A package's next run"). New code that keeps something by package has to forget it there or key it by run.
- No primary app: every app is a record (`ATLLoadedApp` plus the C `struct atl_app`, the hosts'
  handle); code reaches it through its Context or object, Android's static APIs through the calling
  thread's record (`ATLLoadedApp.ofCurrentThread`). Upstream code that reads a process-wide app,
  window or `Context` static is ported onto the record; `nav.h`, `host.h` and the embedded
  listener take the handle.
- Packages are ours: the registry (`ATLRegistry`, SQLite in the prefix `DINE_PREFIX`, default
  `~/.dine`) is PackageManager's only source, and `ATLInstaller` the only writer of its package rows
  (accounts: `ATLAccountStore`); upstream's
  `_installed_apks_`, `--install`'s copy, `ANDROID_APP_DATA_DIR` and the GMS name list are gone. A
  run by APK path installs the APK; the app's dirs are set after VM start (`prepareApp`). Every
  install, a path run included, refuses a provider authority another package holds. Port
  upstream PackageManager and PackageParser fixes onto the registry's reads.
- Region is ours: y-bands of x-spans in `src/shared/region.c` on every build, `setPath` by pixel
  centres as Skia's non-antialiased fill; upstream's cairo natives are gone. Port upstream Region
  fixes into the shared code.
- Hung apps are found in one-process builds only, by a native thread that never attaches to the VM
  (`src/shared/watchdog.c`); the listener in `nav.h` hears of them. It counts per app on screen, from the last answer
  to an input, where Android counts from each input. A closed hung app fails with A07 or A08. The limits: 10 s for an
  input, twice Android's since app code is interpreted, 30 s for a start and for a VM that doesn't answer. Measured on the phone
  (2026-12-28): 0.1 s for the longest input of eight real apps, 0.9 s for the longest start; the watch costs 4.7 µs an input.
  Present limit: an app that answers each input just under 10 s is never asked about, however long its queue of inputs takes
  (:=bug-tracker::ATL-502=:).
  Upstream code that posts a person's input to the main loop is ported onto `atl_input_post`.
- An app exception that reaches C where Android's main loop would see it goes to
  `exit_on_exception` (`src/shared/app_end.c`), the thread's uncaught handler. The ones Android logs
  (a SQL function, text-to-speech) and those of ATL's own code go through `clear_app_exception`, whose `atl: app exception
  cleared:` line fails an app-code run and a run on the phone (`test app-ui --ios`, `test apps
  --ios`, `test dine-ui`). In ported upstream code that describes an exception and goes on, call
  `exit_on_exception` instead.
- Rotations from degrees go through `matrix_init_rotate` (`src/shared/matrix.h`), Skia's snap of a
  sin or cos near 0; upstream's graphene rotate calls in Matrix and the record canvas are gone.
- Path is ours: a `struct gfx_path` of verbs and points (`src/shared/path.c`, arcs and round
  rects as cubics) behind `android.graphics.Path`'s one handle; upstream's GskPath natives and
  `getGskPath()` are gone (gsk builds a GskPath per draw, `gsk_path_from_gfx`). Port upstream Path
  fixes into the shared code.
- Shaders are ours: Linear, Radial and SweepGradient keep their fields and make a
  `struct gfx_shader` (`src/shared/shader.c`) on first use; `Shader.TileMode` is AOSP's order.
- Nine-patches load as AOSP's: BitmapFactory reads `npTc` into `Bitmap.getNinePatchChunk`
  (`src/shared/ninepatch.c`) and Drawable makes the NinePatchDrawable from the chunk; upstream's
  file-path NinePatchDrawable and `Drawable.native_paintable_from_path` are gone.
- Ours, no upstream counterpart: the gtk agent (`src/backends/ui/gtk/agent.c`, test hooks,
  `ATL_DBG_AGENT`, started from `main.c`'s window-ready poll) and `input_tap` in gtk `input.c`. Its
  `dump` prints `ui_window_dump` from a DEFAULT_IDLE idle reposted while
  `g_main_context_pending`, at most 1 s: the app-ui suite's barrier on gtk.
- Upstream's `android.atl.GskCanvas` is `android.atl.ATLCanvas`; its `snapshot` field is `handle`,
  a `struct gfx_canvas` (gsk: the GtkSnapshot). Save, restore, the transforms, rect, round rect and
  lines, `drawBitmap` and `clipRect` are shared natives behind `gfx_canvas_*`
  (`src/shared/android_atl_ATLCanvas.c`; gsk's bodies in `src/backends/gfx/gsk/canvas.c`, which
  counts each save level's pushes instead of Java's `push_history`), and so are `drawText`,
  `drawPath`, `clipPath`, `drawArc` and `saveLayer`; RenderNode stays in upstream's file, renamed
  `android_atl_ATLCanvas.c` (gtk). Port upstream GskCanvas edits there.
- Text is shared over `gfx_text_*`, in UTF-16 units: Paint's text natives
  (`src/shared/android_graphics_Paint.c`) and `android.text.Layout`, a C line array whose lines the
  backend breaks (`src/shared/android_text_Layout.c`); gsk's Pango is `src/backends/gfx/gsk/text.c`.
  Upstream's Pango Layout natives and Paint text natives are gone: port upstream text fixes there.
  Key listeners are AOSP's (`text/method/`), TextView's line limits AOSP's modes over
  `ui_text_set_lines`.
- View's and ViewGroup's draw natives (`native_drawBackground`, `native_drawContent`,
  `native_drawChildren`, `native_drawChild`) and `ATLCanvas.native_drawDrawable` are shared behind
  `ui_view_draw_*` and `gfx_canvas_draw_drawable`; gtk's bodies are in
  `src/backends/ui/gtk/view.c` and `src/backends/gfx/gsk/canvas.c`. `native_drawBackground` and
  `native_drawContent` return whether the toolkit drew: on records Java draws the background
  (AOSP's `drawBackground`) and ImageView its drawable (AOSP's `configureBounds`).
- Drawables follow AOSP's constant states: the base `getConstantState` is null, a container's copy
  makes its own children from theirs, ColorDrawable, BitmapDrawable and DrawableWrapper have states,
  and stubs copy through `StubState`. Port upstream drawable code onto that; `LayerState` shares a
  child without a state.
- A bitmap or nine-patch drawable's color filter and tint live on its native drawable
  (`PaintableFilter`, `gfx_drawable_set_color_filter`); gsk's bitmap drawable is a paintable over
  the texture that keeps the filter. A color filter is a `struct gfx_color_filter` (blend mode and
  color, or a 4x5 matrix) from `ColorFilter.atlMode/atlColor/atlMatrix`, on paints and drawables.
- The `coregraphics` gfx backend (iOS) is record's display list (`src/backends/gfx/record/`) plus a
  CoreGraphics replay and ImageIO bitmaps; uikit replays each view's list in a layer and paces
  draw passes with a CADisplayLink.
- The records ui backends run a draw pass upstream has no counterpart for (`records/ui.c`): a
  drawing view's `draw()` records into its display list through `View.atlDraw`.
- EditText's text is Java's Editable (AOSP's TextView setText, ChangeWatcher and listener list, in
  `TextView.java`); the toolkit field reports each edit to `EditText.atlEdited` and takes Java's
  snapshots (`ui_edit_*`, `src/shared/android_widget_EditText.c`). The gtk GtkText is
  `src/backends/ui/gtk/edit.c`; the legacy EditText natives are gone: port upstream EditText fixes
  into the Java or that file. InputMethodManager's keyboard state is Java; only a view with its
  own InputConnection reaches the gtk IM context (`nativeInit`, lazily; its natives are gtk-only,
  :=bug-tracker::ATL-96=:).
- A tap the toolkit takes on a field follows Android's rule, which `ui_edit_config` carries as
  `tap_focus`, `tap_keyboard` and `editable` (`EditText.atlSendConfig`, sent again when an input
  changes): no focus without `tap_focus`, no keyboard without `tap_keyboard` (uikit: an empty
  `inputView` until Java's `showSoftInput`), no toolkit edits without `editable`. `hidden` (the
  transformation method alone) is apart from `secure` (the input type or the transformation: what
  the keyboard learns). The focus-in upcall carries the keyboard it gave. uikit marks every
  first-responder change Java commands with one flag (`java_moves_responder`), which `editor_began`
  and `editor_ended` read: port upstream focus code behind it.
- `EditText.atlEdited` sets the caret before `Editable.replace`, as `BaseInputConnection.replaceText`
  does, and leaves the selection to the Editable's spans and the watchers. A toolkit caret strictly
  inside the inserted run is put back there after the replace when no watcher or filter moved the
  selection: that step is ours (AOSP's IME does it with a second `setSelection`). InputMethodManager serves
  every focused EditText; the keyboard moves only while a request stands.
- TextView has AOSP's `onTextChanged` and `onSelectionChanged` hooks, the `ellipsize` mode
  (`ui_text_set_ellipsize`; marquee is none), colors per drawable state and, without text, its hint
  in the hint color; `setTextSize`, `setTypeface` and `setAllCaps` request a layout. ImageView's
  `setImageDrawable` requests one for a drawable of another size. The toolkit keeps its own text
  color until a `textColor` or `setTextColor` sets one (`text_color_set`); when a hint hides on a
  view with none, the toolkit gets the theme's `textColorPrimary` (`defaultTextColor()`, opaque
  black when the theme has none), as the slot can't restore its own.
- Input is AOSP's Java: View/ViewGroup touch dispatch and `onTouchEvent`, focus, FocusFinder, the
  Activity/Dialog key chain. Backends call `atl_upcall_touch`/`atl_upcall_key`
  (`src/shared/input.c`) for a window's root view, which reach `android.view.ATLInput`
  (ViewRootImpl's part: touch mode, focus navigation; ESC falls back to BACK there, ATL's own
  choice). `onTouchEventInternal`,
  `ViewGroup.native_dispatchTouchEvent`, the listener and focus natives and GTK's per-widget input
  controllers are gone: drop upstream edits to them, port upstream input fixes into the Java.
- gtk input: one capture-phase touch controller and key controllers per GtkWindow
  (`src/backends/ui/gtk/input.c`). A legacy constructor of a widget that takes its own presses
  calls `input_take_native`; upstream's new GTK widgets of that kind need it. The Button family's
  widgets take no presses: drop upstream's click and toggle signal handlers for them.
- MotionEvent's pointer methods are Java over `ids`/`coords` (`split`, `getPointerIdBits`,
  `findPointerIndex`, `offsetLocation`, `transform`); the hosts' constructor takes the down time;
  single-pointer `obtain` uses pointer id 0.
- Scroll is the toolkit's: `ui_scroll_new`, `ui_view_scroll_to`, `View.atlScrolled` mirrors the
  offset and drops echoes. Port upstream ScrollView edits into this ScrollView, not its AOSP
  ScrollView branch.
- DrawableContainer's natives are shared behind `gfx_container_*`; ContainerPaintable is gsk's
  (`src/backends/gfx/gsk/container.c`).
- `ViewGroup.shouldDelayChildPressedState` is AOSP's true; FrameLayout, LinearLayout, RelativeLayout
  and AbsoluteLayout say false. ViewConfiguration's scaled values are dp.
- `atl_nav_back` is BACK down and up through `ATLInput.key`: a shown dialog takes it.
- Code ported from AOSP keeps its notice and goes in `licensing/AOSP.md`; `licensing/LICENSE-APACHE-2.0.txt` holds
  the license.
- The host's window (`struct atl_window_config`: px size, density, night) goes to `atl_vm_init`,
  which sets `Display.window_*` and `Display.density_dpi`; `DisplayMetrics.getDeviceDensity`
  reads it, `atl_display_apply` writes dp. Port upstream density code there.
- TextView sizes go through one private px method, `setRawTextSize`; `setTextSize(float)`
  is sp. Port upstream `setTextSize` overrides onto `setRawTextSize`.
- `setTypeface(tf, style)` calls `native_setTextStyle` (`ui_text_set_style`); gtk's `ATL-font-*`
  CSS classes are in `src/backends/ui/gtk/text.c`. `setAllCaps` upper-cases the shown text in
  TextView's Java, `setTextAlignment` calls `ui_text_set_alignment`, and the gtk button backend sets
  `ATL-no-border` from the view's background; `native_addClass` and its siblings are gone: drop
  upstream edits to them.
- Button family: `Button.native_new(kind)` (`src/shared/android_widget_Button.c`) makes a
  `ui_button_new` text node; CompoundButton is AOSP's (Java checked state, toggle on
  `performClick`, RadioGroup's widget listener). Their legacy gtk natives are gone: port upstream
  widget fixes into the Java or `src/backends/ui/gtk/widgets.c`.
- `src/backends/ui/records/` serves headless and uikit through the hooks in `records.h`;
  headless metrics are in `gfx/record/text.c`, UIKit views in `uikit/view.m`.
- `ViewGroup.native_removeView` and `View.native_destructor` are in `src/shared/` behind
  `ui_view_remove_child` and `ui_view_free`; gtk's bodies are in `src/backends/ui/gtk/view.c`, and
  its remove skips a child held by another parent. The destructor posts the free to the main loop,
  so gtk's unref runs on the GTK thread.
- `atl_display_apply` writes `UI_MODE_TYPE_NORMAL` into `uiMode`, and night only when known.
- `Drawable.native_ref`/`native_unref` are in `src/shared/` behind `gfx_drawable_ref`/`_unref`
  (gsk: `g_object_ref`/`unref` in `gfx/gsk/paint.c`); unref posts to the main loop.
- Paintable ownership: a native that makes one hands over its ref; Java takes it with
  `adoptPaintable` (NinePatchDrawable, `Drawable(long)`), `setPaintable` refs a borrowed one
  (BitmapDrawable). DrawableContainer has no constructor: `Drawable()` calls its
  `native_constructor`. ContainerPaintable refs its child; gsk's NinePatchPaintable
  (`src/backends/gfx/gsk/ninepatch.c`) frees its texture and nine-patch. Port upstream drawable
  constructors that way.
- C code that a post, a GTK callback or host startup runs is in the Android thread's base JNI
  frame, which never pops: `task_move`, `activity_close_all`, `atl_upcall_display_changed` and
  WrapperWidget's `get_property` push a local frame, other spots delete their refs.
- C calls Java through wrappers generated by our own `build-aux/jni_calls.py` from
  `src/jni_calls/jni_calls.list` and the built class files (`doc/QuickHelp.md`). `handle_cache.{c,h}`
  and the lookup macros of `defines.h` are gone; upstream's generator and its annotations aren't
  taken (GPL-3.0-only). Port an upstream lookup or upcall as a list entry and its `jc_*` call.
  - A member resolves on first use, on the listed class, never the object's: looking one up
    initializes its class, and `Display.density_dpi` is set before `DisplayMetrics` initializes.
  - `atl_vm_init` reads `Context.sys_config` and `Uri.EMPTY` so that both classes initialize before
    an app's threads run: Context's installs the keystore provider, and Uri's makes a subclass of Uri,
    on which two threads could wait for each other forever.
  - Its author's session opened no file of dine or ATL (its transcript was checked). Two messages of
    another session about work in dine-atl reached it by mistake, the first before it wrote the
    generator and the runtime. They name files of ours (`handle_cache`, `defines.h`, build files),
    hold no code and don't say how the old layer works. The user accepted the result as clean room
    (2026-12-17).
- `XmlBlock.java` and `StringBlock.java` are AOSP 10's, unmodified, over natives ported from AOSP
  (2026-12-17). `TypedArray.setXml` reads an array's XML strings when it gets them: AOSP frees a
  document's string pool at its parser's end. Upstream's `XmlBlock` edits don't apply.
- Natives found by their exported `Java_...` name may be `@FastNative` (`XmlBlock`'s are): a release
  `libart` calls them directly, and ART's own tests call the pair unsupported.
- SQLite gets no process-wide settings (AOSP's `SQLiteGlobal` sets a thread mode, a log callback and
  a heap limit): on iOS Dine opens a database before any VM runs, and SQLite refuses them after that.
- `Process.getThreadPriority` answers 0 on iOS, where no call reads another thread's priority.
- The gtk build stays (decided 2026-12-17).
- `Dialog.finalize` → `nativeDestroy` → `ui_dialog_free`, posted to the main loop. gtk's
  `ui_window_set_java` frees the old ref (data destroy notify), and `WrapperWidget`'s root-change
  callback skips collected views.
- meson `test_hooks` (default on): `ATL_DIALOG_ANSWERS` and the view-tree dump live in
  `src/shared/test_hooks.c` and `src/backends/ui/{records,gtk}/dump.c`; callers see inline no-ops
  from `test_hooks.h` without it. Dine's iOS release build turns it off; `android.atl.ATLTestHooks`
  stays in the jar, which every build shares, and throws UnsatisfiedLinkError there. With
  `ATL_DUMP_VIEWTREE`, records backends also print `viewfreed:`, `dialogfreed:` and
  `drawablefreed: record` lines; gsk's paintables print `drawablefreed: <GType name>`. With
  `ATL_DUMP_DISPLAYLIST`, records backends print each draw's `displaylist:` lines.
- `jstring_to_utf8` (`util.c`) gives ui slots valid UTF-8 (U+FFFD for U+0000 and lone
  surrogates); the `src/shared/` text natives use it. `attribute_set_get_string` returns its
  result, so callers `free()` it (gtk `Button.c` too). Upstream's gtk-only text natives keep
  `GetStringUTFChars`.
- Windows over activities are ours: a Dialog's Window joins its app's registry
  (`src/shared/windows.c`, `Window.nativeAddSubwindow`) with its activity as the token, or as an
  application overlay. The registry shows a window while the task is in front and, for a token
  window, its activity is the shown one; it places windows as WindowManager would, gives the ui slot the
  shown roots (`ui_window_set_roots`) and answers BadTokenException and "not attached to window
  manager". Results count only while the dialog is drawn. Port upstream Dialog show and dismiss
  edits onto the registry. An AlertDialog's window is its decor plus its ui-slot alert: plain
  (title, message, buttons, `setItems`) the backend shows by itself, else a panel the backend draws
  around the decor (`setView`, choice lists, `setAdapter`, ProgressDialog), decided at `show`; the
  panel sets the width (`ui_dialog_chrome`), the theme's window background and least width don't
  apply. Upstream's AlertController layouts aren't used.
- `WindowManager.addView` windows are registry entries too (`Window.atlAddView`): the added view is
  the root, with a `WindowViewParent`. Tokens are per Window (`Window.Token`, `View.getWindowToken`);
  a sub-panel (1000-1999) attaches to the token's window, lays out in its frame, layers above it and
  goes with it; toasts and overlays layer above application windows. Upstream's GtkPopover
  `WindowManagerImpl` and `PopupWindow` natives are gone: PopupWindow is AOSP's over the
  registry; gtk draws its roots in the app window's overlay. Port upstream PopupWindow fixes onto
  that copy.
- A window's keep-screen-on, fullscreen, brightness and exclusion rects are stored per window; the
  drawn windows' together reach the host (`windows_state_changed`). Insets reach each drawn window,
  clipped by its frame.
- PopupMenu and text toasts are native per backend (`ui_menu_show`, `ui_toast_show`): GtkPopoverMenu
  and an OSD label on gtk, a UIMenu and a glass capsule in its own window above the alerts on iOS.
  Upstream's GMenu natives are gone; `PopupMenu` keeps its `MenuImpl`. An open PopupMenu takes
  Back (`ATLLoadedApp.open_menu`), as Android's focused popup window would. Each app's toasts queue
  on its main thread (`Toast.Queue`); a toast shows only while its app is in front.
- Natives moved into `src/shared/` or `src/backends/` take upstream edits as ports, not merges:
  e.g. `View.native_constructor` is `src/shared/android_view_View.c` + `ui_view_new`.
- JavaWidget is defined in `src/backends/ui/gtk/view.c`; legacy `View.c` and `ViewGroup.c` only
  declare it. Drop upstream's definition from `View.c`.
- Dialog and AlertDialog are ours: natives in `src/shared/android_app_Dialog.c`, GTK in
  `src/backends/ui/gtk/dialog.c`. Port upstream Dialog fixes there. `getButton` returns
  AlertDialog's own Button views (AOSP's AlertController semantics: their click listener is the
  dialog's listener and dismiss), changed in place through `ui_dialog_set_button`;
  `atlDialogResult` returns whether the dialog is still drawn. `ATLKeyboardDialog` is its own
  layer-shell GtkWindow, with no `ui_dialog_new` state: it overrides `Dialog`'s toolkit hooks
  (`showNative`, `closeNative`, `destroyNative`, `setCanceledOnTouchOutsideNative`).
- `Activity.onBackPressed` moves the task root to the back when the host allows (gtk doesn't);
  `moveTaskToBack` is public and real; `activity.c` keeps task state and an activity's `stopped`.
- `DialogInterface.OnCancelListener.onCancel` added (upstream's is empty).
- Task state, dialogs' task, the window size and night are per app (the app record, `struct
  atl_app`); they become per task with multi-app MA6 (`notes/multi-app-support/design.md`). The
  screen (`atl_screen`: density, the first window) stays the VM's.
- `SDK_INT` is a device level set by hand: `ro.build.version.sdk` in `SystemProperties.java` (29),
  read by `Build.VERSION`; `RESOURCES_SDK_INT` = `SDK_INT`; `CODENAME` "REL". Upstream's derivation
  (`EarlyPackageParser`, `-DBuild.VERSION.SDK_INT`, `--sdk-int` and `create_vm`'s `sdk_int` in
  `main.c`, now `startup.c`) is gone; a minSdk above it logs and runs (`PackageParser`). Drop
  upstream SDK_INT edits there. bionic_translation's native `ro.build.version.sdk` (`libc.c`, Linux
  only) still says 21: a plain clone, so matching ours needs a local patch
  (:=bug-tracker::ATL-44=:). 29 is the level apps see today, not our target:
  new behaviour and ports follow the newest AOSP release that works, older apps get the old behaviour
  by their targetSdk (`CLAUDE.md`). Implicit broadcasts reach running apps
  only. An app that guards a newer call by the level doesn't make it, so ATL
  can't wait for that call (:=M8a::T20=:'s silent updates). What these notes say AOSP does was read at the
  tag in its header or row, `android-security-10.0.0_r75` when none is named (`licensing/AOSP.md`).
- `Window` keeps the system bar state (`styleBars`, `updateFrame`, real `addFlags`/`setFlags`);
  `activity_focus` and the `set_frame` native send the shown activity's frame to
  `ui_window_set_frame` (gtk: header bar CSS). `View.setSystemUiVisibility` tells a decor view's
  Window the light flag, and the Window of the view's root the flags (`setViewSystemUi`; the last
  view to set them wins). A changed set moves the frame and posts `onSystemUiVisibilityChange` to
  the root's views. Port upstream
  Window/system-bar edits there.
- Matrix natives are in `src/shared/android_graphics_Matrix.c` (graphene; the wrap
  `subprojects/graphene.wrap` outside the desktop build). Port upstream Matrix fixes there.
- Paint state natives are shared behind `gfx_paint_*`; gsk's bodies are in
  `src/backends/gfx/gsk/paint.c`. Text measure, widths, bounds and font metrics are shared too, over
  `gfx_text_*` (`android_graphics_Paint.c`): port upstream Paint text edits there.
  `Paint(Paint)` and `set` copy the Java-side state too (xfermode, shader, align, color filter);
  the default align is LEFT, as Android's.
- `getLocationInWindow/OnScreen`, `getGlobalVisibleRect`, `offset*RectInto*` and the observer's
  window are Java (no natives): drop upstream edits to those natives.
- Attach state is Java (`dispatchAttachedToWindow`/`dispatchDetachedFromWindow`, `isAttachedToWindow`
  a field); gtk's `notify::root` callback and `currently_unmapping` are gone. Port upstream attach
  fixes into View/ViewGroup Java.
- Visibility, background drawable, invalidate, text runs, multi-window, ImageView, ProgressBar and
  ViewTreeObserver natives are shared behind ui slot calls; gtk's bodies are in
  `src/backends/ui/gtk/{view,widgets,window,text}.c`. A translation has no call: `setTranslationX/Y`
  send the view's own frame (`native_layout`, which adds it).
- Fullscreen and keep-screen-on are Window state sent for the shown activity (`set_frame`,
  `set_keep_screen_on`); `View.nativeSetFullscreen` and `native_keep_screen_on` are gone.
  `FLAG_KEEP_SCREEN_ON` is Android's 0x80.
- `View.layout` keeps AOSP's layout-required flag: `ui_view_layout` gets `relayout`, and records
  lay out a node's children only then; a view's first `layout()` relays out too (`laidOut`; upstream's
  `layouted` is the per-pass flag `layoutInternal` clears for its walk).
  `offsetTopAndBottom`/`offsetLeftAndRight` move and invalidate without a layout. Port upstream
  layout edits onto the flag. Records cache text
  measures (`records/ui.c`, keyed on every input, runs included) for every app in the VM.
- The records ui backends' passes are AOSP's `performTraversals` (`records/ui.c` `traverse`): a
  layout requested while a pass runs is done at once in one more round; one still requested then,
  one requested after the layout (from `onDraw` or an observer) and a frame an OnPreDrawListener
  cancelled (`atl_upcall_pre_draw` returns it; draw-only passes dispatch pre-draw too) go to the
  app's Choreographer (`atl_upcall_frame_request`, `Window.atlPostFrame` as a `CALLBACK_TRAVERSAL`,
  `ui_window_frame`), so a layout that is asked for forever comes at the frame rate (about 100 a
  second: no vsync). `ViewTreeObserver.atlDispatchOnPreDraw` returns the cancel. gtk keeps its frame
  clock, and a cancel there cannot stop its frame. As in AOSP, `invalidate` brings a pass for a view that draws nothing
  too (`ui_view_invalidate`), none for a hidden view (`skipInvalidate`) and none while a pass lays out
  (`will_draw`, `mWillDrawSoon`). Port upstream `ViewTreeObserver` and pass edits onto these.
- Styled text is ours: `Html` is AOSP's with its TagSoup parser (`licensing/AOSP.md`), and TextView sends
  its CharacterStyles as runs (`ui_text_set_styled`: gtk Pango attributes, records' runs, uikit
  attributed strings). Upstream's markup path (`Html.fromHtml` keeping tags, `ui_text_set_markup`)
  is gone; port upstream span edits onto the runs.
- `src/shared/activity.c` runs an activity's lifecycle through `Activity.atlPerformCreate` and the
  other `atlPerform*` methods, which call the API 29 pre and post lifecycle callbacks around the
  app's methods; port upstream lifecycle edits behind them. `getActionBar()` is `ATLActionBar`,
  Android's API drawing nothing (:=general-todo::ATL-42=:).
- The cli host has `--instrument`; `test_runner.jar` builds in the headless build dir.
- The C targets depend on hax.jar (order-only), so javac rewrites the JNI headers first.
- Insets are ours: `WindowInsets` stores per type; View/ViewGroup `dispatchApplyWindowInsets` is the
  pre-API-30 dispatch; `fitsSystemWindows` is real (default false). The host's insets come through
  `atl_nav_set_insets` and `Window.dispatchInsets`; exclusion rects through the Window's tracker and
  `src/shared/insets.c`. Port upstream insets edits there. A host's insets and window size wait in
  `atl_app.host_*` until the posted dispatch takes them over, so no main-thread pass sees one before
  the app does (:=bug-tracker::ATL-187=:).
- Windows follow AOSP's window manager more closely (overhaul A7). `windows_place` takes each
  window's container and display frame from `DisplayPolicy.layoutWindowLw`: a window with no parent and
  no `FLAG_LAYOUT_IN_SCREEN` lies in the content frame (the app's window inside the bars the host shows;
  a toast keeps clear of them always), a sub-panel in its parent's, and `Gravity.applyDisplay` moves
  each inside its display frame unless `FLAG_LAYOUT_NO_LIMITS`. `Window.styleBars` sets
  `FLAG_LAYOUT_IN_SCREEN | FLAG_LAYOUT_INSET_DECOR` on every non-floating window as `generateLayout`
  does. The content frame is cut at the keyboard's top whatever the adjust mode
  (`offsetInputMethodWindowLw`): a floating dialog is centred in the room above the keyboard, and pans
  only if its field is still covered there. As in AOSP the display frame it is then moved into is not
  cut by the keyboard unless adjustResize, and a WRAP_CONTENT window is measured against the screen
  less the bars (`screenHeightDp`; the room above the keyboard for adjustResize, where `windows_area`
  cuts the window's area), so a dialog taller than the room is shifted, not shrunk. The window's owner is `Window.creator`, the Activity or
  Dialog that made it, which `setCallback` doesn't change (AppCompat's delegate replaces the callback).
  `Dialog.dismiss()`, `hide()` and `show()` run on the app's main looper; `hide()` makes the decor GONE
  and a show after a hide keeps the window's place (only a new add goes to the top of its layer);
  `cancel()` dismisses first and posts the cancel listener, so it hears a dialog that is gone;
  `show()` calls `onStart()` after `onCreate()` and `dismiss()` calls `onStop()`.
- An AlertDialog's views of AOSP's layout (`android.R.id.message`, `alertTitle`, `button1` to `button3`)
  are undrawn stand-ins outside any window, as the buttons are; their `setText` is `setMessage` or
  `setTitle`. `AlertDialog.findViewById` finds them after `onCreate`, the decor's views first;
  `getWindow().findViewById` doesn't see them. An alert with no field to type into sets
  `FLAG_ALT_FOCUSABLE_IM`, as AlertController does.
- The soft input state is applied as `InputMethodManagerService` does when a window gains the focus
  (`Window.atlSoftInputState`): at an activity's first window focus after its resume (forward: opened,
  or its task brought to the front, not uncovered by a finished activity) and at a Dialog's show. The
  keyboard shows for a focused text editor only (AOSP shows one without an editor below target SDK 28);
  without a requested state it opens on a large screen (`SCREENLAYOUT_SIZE_LARGE`) in every adjust mode, as in AOSP. AOSP runs the switch again when an
  activity's window regains the focus after a dialog closes; ours doesn't.
- A night change reaches the roots of every added window of the app, a hidden dialog's too, whose owner
  handles uiMode or that has none (`windows_dispatch_configuration`, `Window.atlConfigurationChanged`).
- uikit's text toast is placed by `atl_gravity_place` (`src/shared/gravity.h`, windows.c's
  `Gravity.apply` and `applyDisplay`) in the safe area, so FILL stretches it and an offset past the area's
  edge stays inside it; gtk keeps GTK's alignment, with margins that move a centred
  label by the offset. uikit's plain alerts stack in the registry's order: UIKit's dismiss on a controller
  that presents another takes the child down too, so an alert goes with the ones above it first and they
  present again after it (`take_down` and the lift in `present`, `dialog.m`).
- gtk maps a key to Android's code from its hardware keycode's keyval without modifiers in the first
  layout: Shift+1 is KEYCODE_1 (with META_SHIFT_ON and '!'), Shift is SHIFT_LEFT, the keypad's keys are
  NUMPAD_* in both NumLock states, any other key KEYCODE_UNKNOWN; a first layout that isn't Latin gives
  its letters no code (:=bug-tracker::ATL-168=:). The codes and metas of both toolkits'
  maps are `src/shared/keys.h`.
- `enabled` stops a view's own toolkit input, not its children's, and alpha stops none, as Android's
  dispatch: gtk keeps a disabled scroll node sensitive and leaves alpha out of the sensitivity; uikit
  keeps every view whose touches go to Java interactive and hit-tests ATLView and ATLScrollView without
  UIKit's alpha rule. A toolkit focus Java refuses (blocksDescendants) goes back to the view Java holds
  focused (`EditText.atlToolkitFocusRefused`, posted after the toolkit's focus handler).
- An AlertDialog with a message at its first `onCreate` shows no list (setItems, the choice lists,
  setAdapter), as AlertController's `setupContent`, which runs once: a later `setMessage` neither
  removes the list nor shows beside it. A panel alert's title takes at most two lines; the message, or the rows, scrolls in what
  the title and the progress leave of the header's room (`atl_alert_header_cap`, half of it beside
  Android content), and the progress sits below them. The shown alert's model (copy, buttons, progress, row checks) is
  `src/shared/alert.h`, which headless, gtk and uikit keep; gtk's scripted answers read it.
- Packages follow AOSP where ATL's answers differed. A PackageInstaller session is its creating
  app's: `getMySessions` lists only those, `openSession` and `abandonSession` of another app's or a
  missing id throw SecurityException (`getAllSessions` lists all), and the install names that app as
  installer, which `getInstallerPackageName` reads from the row (null for the CLI's and the generated
  rows; IllegalArgumentException for a missing package). A session's files are stored and synced as
  `base.apk` and `split<i>.apk`, whatever the installer named them. Query results are ordered by
  ComponentResolver's sorter (priority, CATEGORY_DEFAULT, match, package name), ATL's browser beside
  the installed apps for an http or https VIEW intent; `Intent.resolveActivity` asks PackageManager.
  `getPackageArchiveInfo` reads certificates for GET_SIGNING_CERTIFICATES alone too (AOSP 10 only for
  GET_SIGNATURES; Android 11 for either). `getDir(name)` is `app_<name>` in the data dir. Shared user
  ids aren't built: each package keeps its own uid and `sharedUserId` only reports the manifest
  (:=general-todo::ATL-170=:).
- An uninstall that fails, or is killed before its commit, keeps the package: its dirs come back from
  the trash in the call, or at the next registry open, whose sweep puts back a trash dir that holds
  its row's files.
- Home and front asked for before an app runs are kept (`atl_app.front_wanted`, under `insets_lock`
  as insets and night are) and `atl_app_create` applies them: the first activity of an app sent Home
  is only created until the front. `atl_nav_home` and `atl_nav_front` return nothing.
- `Instrumentation.startActivitySync` throws as AOSP's does and never returns null: an intent that
  resolves to nothing, a component of a package that is neither the test APK's nor its instrumentation
  target's ("resolved to different process", a package standing for the process), and a creation that
  fails (with the cause). An implicit intent resolves through the package manager. Its resolution is
  looser than AOSP's (:=bug-tracker::ATL-181=:). Upstream's swallows the exception and
  returns null.
- The test hooks' Java class (`android.atl.ATLTestHooks`) is in every `api-impl.jar`, release
  builds' too: the Linux build compiles the one jar that dev and release bundles share. Its natives
  are behind `test_hooks`, so in a release build each throws `UnsatisfiedLinkError`.

## dine-art

- Our delta: `git diff upstream/d8...dine` (the branch dine-art started from; it also holds the few
  upstream master commits merged since).
- Upstream isn't merged: read its commits since the last merge and reimplement the relevant ones
  by hand. Keeping our diff small or merge-friendly is not a goal: refactor freely.
- Last merge: `upstream/master` `7ead96be` (merge `2d03190c`, 2026-11-09) and `upstream/d8`
  `6cca99b3` (merge `8d50ac90`, 2026-10-16); hand ports start there.
- `build/tools/droiddoc/`, `external/libunwind/aux/` and `art/dt_fd_forward/` but `export/` are
  deleted: no build uses them, and they hold GPL or LGPL code. Upstream edits to them are not
  ported.
- ART releases pages through `ZeroAndReleasePages` (`libartbase/base/mem_map.cc`), never with a
  `madvise(MADV_DONTNEED)` of its own: that zeroes only on Linux, and on Apple the pages would still
  count as Dine's memory, so there one `mmap` puts fresh pages in their place. Use it for every new
  release that upstream's edits bring, also in the large object space's `FreeListSpace::Free`, whose
  `Alloc` hands the chunk out as it is. Exceptions: pages of a mapped file have to keep the file's
  content (`image_space.cc`, libdexfile's `dex_file_layout.cc`), and `Thread::InstallImplicitProtection`
  runs only with implicit stack checks, which our builds don't have. `dine-0062` tests RosAlloc's
  release and the large object space's.
- `ServerSocket.accept` on Darwin: there is no `SO_DOMAIN`, so `BlockGuardOs.isInetSocket` asks `getsockname`; it asks
  about the listener, since an accepted socket the peer reset has no name there. An accepted socket inherits
  the listener's `O_NONBLOCK`, which `Linux_accept` clears (`libcore_io_Linux.cpp`). Keep both when porting
  upstream edits to those files; `dine-0011-accept` tests them on the phone.
- `OatFileAssistant::GetBestOatFile` returns null, like the dex open path: no oat file, no
  dex2oat. Don't port upstream's dex2oat block there (`79ab0c15`, `d58f96f9`).
- The heap's place and the implicit null and stack checks follow the JIT (`Runtime::Init`, `Heap::Heap`'s
  `absolute_references`): with it the heap is below 4 GB and the heap base 0, as in AOSP; without it
  the heap is anywhere and the checks are off (`notes/art-findings.md`, Decided).
- `CompilerOptions::kDefaultGenerateDebugInfo` is AOSP's false again, not upstream's true (`e2219f85`): true writes
  `/tmp/perf-<pid>.map` at every start with the JIT and turns the collection of JIT code off.
  `-X -Xcompiler-option -X --generate-debug-info` turns it on for a run.
- `InstallImplicitProtection` touches the main stack in 4 KB steps, not `kPageSize` (16 KB): the
  kernel's pages can be smaller. AOSP 15 steps by the kernel's page size.
- The "not in a known location" boot class path warning prints only on Android targets
  (android12's gate in `hidden_api.cc`).
- Cleanup per app: libcore's `java.lang.ref.CleanupDomain` (one cleanup thread per app group,
  `ThreadGroup.cleanupDomain`, a class loader may be its `Owner`) takes the finalizers and
  `sun.misc.Cleaner`s of an app's objects off ART's daemons (`FinalizerReference.add`,
  `Cleaner`'s queue, `ReferenceQueue.enqueueLocked`); `Daemons.finalizeReference` is shared. Port
  upstream edits to those files onto them.
- Native libraries are keyed by (path, class loader) in `java_vm_ext.cc`'s `Libraries`; the
  "already opened by ClassLoader" refusal is gone. `art_register_jni_symbols` lists limit a
  library's `Java_*` lookup (on Apple a library without one resolves none).
- Thread tags for embedders: libcore's `ThreadGroup.embedderTag` (subgroups inherit it) and
  `Thread.joinThreadGroup`; ART copies the tag into a `Thread` member at start and attach and
  exports `art_embedder.h` (`art_thread_embedder_tag`, `art_join_thread_group`,
  `art_set_default_attach_group`). Port upstream edits to those files onto them.
- `-Xone-process` is our VM option for several apps in one VM (`Runtime::IsOneProcess`, `CleanupDomain.ONE_PROCESS`). Without
  it a bare `dalvikvm` and the per-process builds have AOSP's paths and pay at most one test for each. It turns on:
  - the stop of one run's threads (`art_stop_app`, `app_stop.cc`): `Thread::ObserveAsyncException` decides at every poll of the
    interpreter whether an app frame is popped, and there are polls that AOSP lacks, at a backward `if-*` or `switch` and on
    entry to an app's method. Keep them when porting interpreter edits;
  - an owner and a limit for global and weak JNI references (`java_vm_ext.cc`), and tables of 1,048,576 entries;
  - a value per run for marked statics (`@AppStatic`, `PerApp`; `notes/art-findings.md`). A new static in shared code that an
    app can set needs one of them.
- Exits and uncaught exceptions leave the VM through `java.lang.AppEnd` and the embedder's `art_set_app_hooks`, in both modes.
  The built-in handler ends with `halt`, not with upstream's `System.exit(10)`: a crash runs no exit hooks. Wrong JNI use and too many
  references go to `art_set_failure_hook`, which exists with `-Xone-process` only.
- A thread that can't be suspended in time gives an error to the caller of `SuspendThreadByPeer`, where AOSP aborts the VM.
- With `-Xone-process` each thread keeps 192 KB of its stack for the initializers of shared classes (`kStackReserve` in
  `app_stop.h`): ordinary code overflows before it, so an overflow can't leave a shared class erroneous for every app. Java
  threads are made that much larger. A thread that attaches with less than 384 KB left has none (:=bug-tracker::ART-91=:).
- `art_app_threads` counts a thread of a run from just before `Thread.start` makes it (`Thread::StartAppBirth`)
  until it is in the thread list or can't be made (`EndThreadBirth`), under `runtime_shutdown_lock_`, which is taken before
  `thread_list_lock_`. `Thread.start` in a run that has ended throws `IllegalThreadStateException`.
- Each run has its own cache of resource bundles (`ResourceBundle`), of enum constants (`Enum`), of annotation members
  (`AnnotationFactory`) and of generic interfaces (`Class`); they go with the run: an entry holds its class, and with it all of
  the app. A port keeps them in `PerApp`, what is about a class by that class (`PerApp.get(Class)`), since a thread of no app
  may ask. Rare statics that can still hold an ended app: :=bug-tracker::ATL-503=:. A failed `ForkJoinTask` holds its
  exception itself, with no table for all tasks. `DateTimeTextProvider` caches no field of an app's class. Caches of soft
  references need none of this: mark-sweep clears those at each full collection.
- `AssetManager` frees its native manager with a Cleaner, through `AssetManager_delete` in androidfw's C API.
  Present limits: one that libandroid gave to native code stays for good, since a thread of the app may use it after the app's
  end, `close()` frees nothing at once, and `ApkAssets` are never freed (:=bug-tracker::ATL-82=:).
- `CloseGuard` is off from the VM's start with ATL, as in Android's app processes: an open guard keeps the stack of its
  opener, and with it the opener's app.
- `DexFile` closes its files with a Cleaner, when nothing can reach the object any more; AOSP's finalizer also closed them for an object
  that another finalizer used afterwards. When a class still lives, since the app changed its loader's `DexPathList`, the next
  collection tries again. A closed `DexFile` throws an `IllegalStateException` where AOSP aborts the VM (`dine-0063`).
  Open: :=bug-tracker::ART-94=:.
- `ForkJoinPool` has edits that a port of a newer one keeps or shows to be needless (`dine-0036`, `dine-0037`): a common pool per
  run (`COMMON`, `closeCommon`); idle workers of an ended run leave (`awaitWork`, `preDeregister`), and so do its joins and
  quiescence waits (`leaveIfEnded`, `helpQuiescePool`); the counts stay right when a worker can't be made or a join's wait throws
  (`tryCompensate`, `awaitJoin`); `scan` runs the task it took even when the call for another worker throws.
- `ServerSocketChannelImpl` has a finalizer and a `CloseGuard`, as `SocketChannelImpl` has: a dropped one kept its port (`dine-0065`).
- `CleanupWorker.awaitCleaned` waits until what the last collection found of a run has been cleaned; `CleanupDomain.worker()` gives the run's worker.
- A channel holds its file locks strongly (`SharedFileLockTable.held`). OpenJDK's table forgets a lock once the program has dropped
  the `FileLock`, though the file is still locked, and a second app in the process would then get it.
- `art_wait_for_gc` (`Heap::WaitForRunningGc`) waits for one collection, where `WaitForGcToComplete` waits until none
  runs; ATL's watch asks with it whether the VM lets threads go on.
- `install-ios` puts ART's junit boot jars in `share/art-junit`, apart from the runtime jars:
  Dine's release builds leave them off the boot class path.
- Park's platform calls live in `ParkWait`/`ParkWake` (`art/runtime/thread.cc`): futex on Linux,
  os_sync on Apple. Port upstream edits to `Thread::Park/Unpark` there.
- Apple `parkUntil` becomes a timeout at entry: no wall-clock tracking, device sleep delays it
  (:=bug-tracker::ART-18=:).
- Apple keeps pthread mutexes, condvars and RW locks; only park uses os_sync.
- `System.nanoTime` (`ojluni/.../System.c`) reads `CLOCK_UPTIME_RAW` on Apple: it is the clock of ATL's
  `SystemClock.uptimeMillis` (`android_os_SystemClock.c`), as on Android, where both are
  `CLOCK_MONOTONIC`. Darwin's `CLOCK_MONOTONIC` counts sleep, which stalled ATL's Choreographer
  (it schedules from nanoTime against uptimeMillis). `art::NanoTime` in libartbase is a different
  function (:=bug-tracker::ART-29=:). Port upstream edits to that file onto it.
- TLS is Conscrypt over BoringSSL (versions: `external/conscrypt/README.dine.md`). A new
  Conscrypt comes with the BoringSSL commit its CI uses. Keep these edits, each for several apps in one VM, when
  importing one (`dine-0013-tls` tests them):
  - a session resumes only for the trust manager that accepted it, and under `HTTPS` identification only when the host
    was checked too;
  - `TrustManagerImpl` parses foreign certificate objects anew, takes its path validator from a fixed provider, and
    lets nobody replace the host name check;
  - the default trust manager is made directly, not through the provider list;
  - a policy that demands certificate transparency rejects: we ship no list of logs.
- okhttp's `Address.equals` compares the socket factory and the verifier as objects: an app's `equals` could hand its
  pooled connection to another app. Its `OkHostnameVerifier` is AOSP 17's: no common name, ASCII only.
- TLS 1.0 and 1.1 are off for every app (:=bug-tracker::ART-46=:). The post-quantum key share and signatures are off by
  default, as AOSP has them for apps that don't target 17: some servers reset on the larger first message.
- iOS checks the host in SecTrust only under endpoint identification `HTTPS`, as `TrustManagerImpl` does. Roots of
  installed profiles count there (:=bug-tracker::ART-47=:).
- The defaults of TLS (`SSLContext`, the socket factories, `HttpsURLConnection`'s) and `NetworkSecurityPolicy` are each
  run's own, and so are the caches behind them. A run starts with the platform's; a thread of no app always gets the
  platform's, whatever such a thread has set.
- The provider list and the security properties are each run's own. A run starts with the VM's as they stood when the
  first app started; threads of no app share the VM's, and what one of them sets counts there.
- The check of a signed jar uses fixed providers, copied anew for each verification, fixed algorithm names, and the platform's
  constraints with the app's added (`sun.security.jca.Providers`, `sun.security.util.JarConstraints`): an app that
  installs a package runs that check.
- A package can be signed with an RSA key, an EC key on a curve that Conscrypt has (P-224, P-256, P-384, P-521) or a DSA key.
  Any other counts as unsigned, and the log names the key: BouncyCastle has more curves, but its curve code goes by
  objects that an app can reach, so the check takes only DSA from it.
- `Conscrypt.newProviderBuilder().isTlsV1Enabled(true)` throws, in every process mode: no app gets TLS 1.0 or 1.1.
- A name or alias that ICU knows always gives ICU's `Charset`, in every process mode. A `CharsetProvider`'s charset is found
  by the name the provider was asked for, not by its aliases, and is that run's own. On Android the first lookup of an
  app's charset also puts it under each of its aliases, `UTF-8` too if it has that one. A thread of no app asks the
  provider each time, so an app's native thread without the app's context class loader doesn't find it.
- A present limit of several apps in one process: an app that writes private fields by reflection or runs native code can
  still reach another app's TLS and provider state.
- Provider order: Conscrypt's two, Bouncy Castle, `CertPathProvider`. Harmony's `Crypto` provider is gone, as in
  Android 9.
- ICU4J's time zone data is newer than ICU4J itself: version, source and the steps for an update are in
  `external/icu/README.dine.md`.
- `java.util`'s zones hold ICU4J's rules (`libcore.util.ZoneInfo`), so `java.util`, `java.time` and `android.icu` agree; no
  tzdata file is read. Gone with it: `ZoneInfoDB`, `TimeZoneFinder`, `MemoryMappedFile`, `BufferIterator`, `libcore/tzdata`.
  - The default zone comes from `HostTimeZone`: a `TimezoneGetter` (nothing sets one), `persist.sys.timezone` (artbridge passes the
    phone's zone), `TZ`, `/etc/localtime`, `/etc/timezone`. A name that ICU doesn't know gives the host's present offset, not GMT.
  - Zones that Android serialized are read, with today's rules (streams of 8.1's class tested, 11's and 15's by reading
    AOSP). Android can't read ours, and Android 4.4's (no `serialVersionUID`) are refused.
  - `Date` in a skipped hour and `hasSameRules` answer as on Android, not as OpenJDK does.
- `SIGPIPE` is ignored on Apple, where a write to a closed socket can deliver it to a thread that isn't ART's
  (`runtime_linux.cc`). `AsynchronousCloseMonitor` uses `SIGIO` there: Darwin has no realtime signals.

## dine

- Dine's own Info.plist keys live in `apps/Dine/Resources/Info.plist`, merged into accord's partial
  plist by `tools/dine ios run` (`merge_info_plist`); a key in both stops the build. A stage adds its
  keys there.
- `NSAllowsArbitraryLoadsForMedia` is in Info.plist for MediaPlayer's plain http, by the user's answer. On iOS 27.2
  AVPlayer plays an http radio stream without it too (its media daemon loads the stream); it stays for the
  older iOS versions we support, where nobody tried.
- Temporary (:=general-todo::DINE-18=:): the launcher's "Reset app permissions" (the
  bottom bar's "…": a second top-bar item folds "Add App" into iOS's overflow) leaves a marker ATL
  takes; it goes with its four layers when a per-app permissions screen replaces it.
- The launcher's path changes only when no presentation runs: Home pops after the container's
  dismissal (`Navigator.dismissToRoot`). UIKit drops an earlier change, and the path desyncs.
- An app's surface owns its one width and height constraint pair (`AppSurfaceView.setWindowSize`):
  containers come and go, constant size constraints stay with the view.
- A release build (`DINE_RELEASE=1`) removes `native/dev`'s archives before its link (`build_native`)
  and checks the bundle it built (`release_problems` in `tools/py/dine/ios.py`): a new dev-only part
  gets a marker there. A dev `ios run` fails when one of the markers is gone from its bundle.
- A dev `ios run` builds its payload every time (about 18 s of it): six test APKs, the runtime
  suite's cached jar build (its tools, and a network clone the first time) and every package
  fixture, under the Linux builds' shared lock. Refusing a stale payload by file times instead
  would refuse a jar the cached build doesn't rewrite. A release `ios run` takes no lock.
- Min iOS 17.4 (os_sync): `env.sh` for scripts and CMake, `apps/Dine/Package.swift` for Swift.
  Never equal to the SDK version (compatibility mode).
- Linux gate after an upstream port: `tools/dine test app-ui` and `tools/dine test native` (headless, `--gtk`) +
  `tools/dine test runtime` + `tools/dine test app-code` (headless, `--gtk`, `--one-vm`) +
  `tools/dine test apps` (headless, `--gtk`) + `tools/dine test package`; iOS gate:
  `tools/dine test dine-ui`.
