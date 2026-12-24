# ATL port: backends, milestones, tests

The plan for turning dine-atl (our ATL fork) into a framework that runs on any toolkit and OS
through pluggable backends. iOS (inside Dine) is the first new target. It defers to
`notes/meta.md` for the why and the iOS constraints, to `notes/art-findings.md` for the runtime,
and to `tests/README.md` for the map of test suites. Defects found outside a stage's own work
are coded in `notes/bug-tracker.md`, other work no stage owns in `notes/general-todo.md`; a stage
cites them by ID (`notes/README.md`).

## Stages

Every stage in order, with its state. A stage's section holds what was built (its Status block);
its row here changes when that block does. A done stage's section is in `notes/done/atl-port.md`.

| Stage | Scope | State |
|---|---|---|
| :=atl-port::M0=: | slots on Linux, headless `demo_app.apk` | done |
| :=atl-port::M1=: | headless on the iPhone | done |
| :=atl-port::M2=: | a dialog, Back and Home | done |
| :=atl-port::M3=: | `demo_app.apk` on screen | done |
| :=atl-port::Pre-M4=: batch | natives that layouts reach before input | done |
| :=atl-port::M4a=: | touch, scrolling and keys | done |
| :=atl-port::M4b=: | controls | done |
| :=atl-port::M4c=: | text input | done |
| :=atl-port::M5a=: | renderer choice, display list | done |
| :=atl-port::M5b=: | drawing on the phone | done |
| :=atl-port::M5c=: | text | done |
| :=atl-port::M5d=: | paths, nine-patch, layers; Gravity Defied | done |
| :=atl-port::M6a=: | triage and fixes | done |
| :=atl-port::M6b1=: | breadth: content | done |
| :=atl-port::M6b2=: | breadth: windows | done |
| :=atl-port::M6b3=: | breadth: windows, continued | done |
| :=atl-port::M6b3a=: | dialogs on the phone | done |
| :=atl-port::M6b3b=: | window state and popups | done |
| :=atl-port::M6b3c=: | keyboard, screen edges, config | done |
| :=atl-port::M6c=: | search ahead of :=atl-port::M7=: | done |
| :=atl-port::M7=: | platform features in `notes/platform-features.md`, except :=atl-port::M8f=:'s | :=atl-port::M7a=:, :=atl-port::M7b=:, :=atl-port::M7c=:, :=atl-port::M7d=: done |
| :=atl-port::M7a=: | `device` slot, sensors, vibrator, connectivity: `notes/done/M7a.md` | done |
| :=atl-port::M7b=: | `shell` slot: open links and files, share, file picker, MIME lookup; `system` slot: clipboard: `notes/done/M7b.md` | done |
| :=atl-port::M7c=: | `system`: keystore, wallpaper and push stubs; `device`: location with runtime permissions, the motion sensors and the Info.plist merge: `notes/done/M7c.md` | done |
| :=atl-port::M7d=: | `media` slot: audio output, microphone: `notes/done/M7d.md` | done |
| :=atl-port::M7e=: | `media`: media playback, media codecs: `notes/M7e.md` | planned |
| :=atl-port::M8a=: | APK import and launch | planned |
| :=atl-port::M8b=: | iOS lifecycle | planned |
| :=atl-port::M8c=: | navigation settings store | planned |
| :=atl-port::M8d=: | background probes | planned |
| :=atl-port::M8e=: | several apps | replaced by the multi-app stages |
| :=atl-port::M8f=: | platform features that need :=atl-port::M8=:: notifications, media session, downloads, jobs | planned |
| :=atl-port::M9=: | Compose, GL, WebView | planned |

## Decisions

- api-impl stays the one Java implementation of `android.*`, shared by every build.
- Everything that touches a UI toolkit, a platform feature or a native-code loader sits behind a
  backend slot. Code outside the backends, Java and C alike, depends only on JNI, ART/libcore,
  androidfw, sqlite, graphene and libc: no GTK, no glib. graphene is built without GObject (a
  meson wrap) everywhere but the desktop build, which links the system one gtk4 uses.
- Slots are designed for any number of implementations. Each slot has at least three planned:
  today's Linux desktop one, a headless one, and the iOS one.
- The iOS build contains no glib.
- The main-thread loop sits behind the loop slot; only its `glib` backend uses glib.
- The Linux GTK build keeps building and passing at every step (`tools/dine linux build`,
  `tools/dine test apps --gtk -f '^gd$'`, `tools/dine test runtime`).
- No pristine copy of ATL in the tree. `git diff upstream/master...dine` shows our delta (the local
  `master` branch lags upstream).
- The first visible results come step by step: headless boot, then a dialog, then a real APK on
  screen.

**Consequence:** extracting a subsystem rewrites upstream files, and the fork has drifted too far
to merge. Upstream isn't merged any more: its commits are read and the wanted ones reimplemented
by hand.

## ATL before the port

The tree the port started from (2026-10), upstream's. [Backend slots](#backend-slots) and each
stage's Status say what replaced it. Its C sources (99 files, 17.9k lines), by the worst dependency
in each file:

| Kind | Files | Lines |
|---|---|---|
| portable: JNI, sqlite, libc | 19 | 3,757 |
| glib only | 10 | 1,495 |
| GTK, GDK, GSK, Pango | 45 | 6,508 |
| Linux desktop: Wayland, D-Bus portals, ALSA, udev, libsecret, webkitgtk, EGL | 21 | 4,372 |
| bionic linker and the app's own `.so` files | 4 | 1,779 |

- **Backend layer:** none. `util.h` included `gtk/gtk.h`, and 60 C files included
  `util.h`. `native_window.h` pulled in EGL, X11 and GTK.
- **Views:** every View has a GTK widget pair. GTK drives measure and allocation and calls into
  Java for `measure` and layout; leaf widgets (TextView is a GtkLabel, Button a GtkButton,
  EditText a GtkText, ScrollView a GtkScrolledWindow; 16 widget files) are measured by
  GTK itself. Whether a View draws through Canvas is decided per class, by reflection: only
  classes that override `onDraw`, `draw` or `dispatchDraw` get a Canvas. Layout containers are
  AOSP's Java. Upstream supports widgets written fully in Java and suggests copying AOSP's.
- **Graphics:** Canvas operations go to GtkSnapshot, Path to GskPath, Matrix to graphene, Bitmap
  to GdkTexture, image decoding to GdkPixbuf, text to Pango. Fidelity gaps are in the shared
  Java: `Paint.measureText` is a width estimate (0.6 × text size per char), shaders are stored but
  never drawn, `saveLayer` is a plain `save`, Typeface is a stub.
- **Dialogs:** `Dialog` is a toolkit window holding a Java decor view. `AlertDialog` creates
  three Java `Button`s and hands them, with a label and a list, to the toolkit window.
  `Builder.setView` does nothing.
- **Main loop:** the Android main Looper runs from a GSource on the default glib context; worker
  threads use the NDK's ALooper (libutils' epoll Looper). glib idle, timeout and frame-clock
  callbacks schedule work in 11 files.
- **Resources:** parsed by dine-art's androidfw through a C wrapper. Already toolkit-free.
- **Startup:** the GTK executable creates the VM with `api-impl.jar` and `framework-res.apk` on
  the classpath, loads `libtranslation_layer_main` by name (it has no `JNI_OnLoad`), builds a
  window holding a stack of activities, then runs the Application and Activity lifecycle.
- **What `demo_app.apk` needed:** a Linux run with `-verbose:jni` reached `onResume` through 50
  ATL natives: 26 for resources (AssetManager, XmlBlock), 3 for the loop and clock, 2 for log and
  data dir, 1 for display config, and 18 for UI (View 7, ViewGroup 1, Window 3, TextView 4,
  Drawable 1, Paint 2).
- **GTK in the Java code:** most of it is opaque `long` handles, which any backend can fill. The
  rest carries GTK meaning and must become neutral (see [Java](#java)).

## Backend slots

A slot is a subsystem boundary with a C interface. A backend is one implementation of a slot.
A build selects one backend per slot with a meson option.

| Slot | Owns | Backends |
|---|---|---|
| `host` | process entry, VM creation, classpath, data dirs, launching an app and an activity, the container that holds activity windows (an app handle in every call and event; several apps per VM on cli and embedded; a container per task, :=multi-app::MA6=:) | `gtk` (today's executable), `cli` (plain C entry, no glib), `embedded` (a library API Dine calls) |
| `loop` | the Android main thread's integration with the platform loop, worker-thread loops, delayed and cross-thread posts to the main thread | `glib`, `cfrunloop`, `poll` |
| `ui` | windows (Activity, Dialog, PopupWindow, WindowManager views), view nodes (children, frame, visibility, background, padding), toolkit widgets, focus, IME, touch and key input | `gtk`, `uikit`, `headless` |
| `gfx` | Canvas, Paint, Path, Bitmap, image decoding, text measurement and layout, fonts, NinePatch, RenderNode | `gsk` (GSK, Pango, GdkPixbuf), `coregraphics` (CoreGraphics, CoreText, ImageIO), `record` (a display list), later possibly `skia` |
| `device` | the machine itself: what it senses, what it actuates, its links, its power; the same for every app: sensors, vibrator and haptics, connectivity, location, the host's access to location and motion (asked once per kind, for runtime permissions); later battery. Built in :=atl-port::M7a=:; location and the host's access in :=atl-port::M7c=: | `desktop-linux`, `ios`, `none` |
| `media` | sound and video pipelines sharing one audio session: audio output, microphone, media playback, media codecs, media session; speech. Built in :=atl-port::M7d=: with audio output and the microphone; speech in :=ATL-clean-18-12-26::C12=: | `desktop-linux`, `ios`, `none` |
| `system` | what the OS keeps or runs on an app's behalf: clipboard, keystore, notifications, wallpaper; jobs, alarms, foreground services, downloads, push. Built in :=atl-port::M7b=: with the clipboard; keystore, wallpaper and push in :=atl-port::M7c=: | `desktop-linux`, `ios`, `none` |
| `shell` | the host's other apps and its file-type registry: open links and files, share, file picker, MIME lookup. Built in :=atl-port::M7b=: | `desktop-linux`, `ios`, `none` |
| `native` | loading the app's own `.so` files: bionic linker, libandroid (NDK), EGL and Vulkan surface shims | `bionic`, `none` |

| Build | host | loop | ui | gfx | device | media | system | shell | native |
|---|---|---|---|---|---|---|---|---|---|
| Linux desktop | `gtk` | `glib` | `gtk` | `gsk` | `desktop-linux` | `desktop-linux` | `desktop-linux` | `desktop-linux` | `bionic` |
| Linux headless (tests) | `cli` | `poll` | `headless` | `record` | `none` | `none` | `none` | `none` | `none` |
| iOS | `embedded` | `cfrunloop` | `uikit` | `coregraphics` | `ios` | `ios` | `ios` | `ios` | `none` |

`device`, `media`, `system` and `shell` are the platform-feature slots
(`notes/platform-features.md`).

A gfx backend draws into what the ui backend hands it: `gsk` goes with `gtk` and `coregraphics`
with `uikit`, which provides the CGContext; `record` goes with `headless`. meson rejects other
combinations.

### Interface rules

- **Downcalls:** shared code calls slot functions with C types only (rects, colors, paint
  state, opaque handles). Backends contain no JNI, with two exceptions: host backends own the VM
  and call JNI; the gtk ui backend uses the legacy WrapperWidget (`legacy_srcs`, `jni.h`), whose
  `jobj` holds the view's `atl_ref` (`wrapper_widget_ref`), until :=atl-port::M7=: takes it out.
- **Upcalls:** backends report back through one shared C API implemented once with JNI: measure
  and layout requests, draw requests, touch and key events, dialog results, loop dispatch.
- **Handles:** each slot defines its opaque types (view node, window, canvas, path, bitmap);
  Java stores them as `long`.
- **Shared JNI glue:** each native has one implementation in shared code that converts Java
  arguments and calls the slot. Backends never see `JNIEnv`.
- **No toolkit object assumed per View:** `gtk` and `uikit` create one per view node; `headless`
  and a future single-surface backend keep records and request pixels through the draw upcall.
- **Threads:** ui and gfx calls happen on the app's Android main thread, but gfx's text calls take any
  thread (gsk gives every thread a Pango context of its own, with GTK's text settings); uikit's layers replay
  coregraphics' finished display lists on UIKit's side, and list and bitmap refs drop on any thread.
  A `cfrunloop` instance binds to the run loop of the thread that prepares it. On iOS that is an 8 MiB pthread per app
  with its own run loop, not UIKit's main thread (1008 KiB stack with RLIMIT_STACK fixed at that, so
  ATL's Linux setrlimit and 6 MiB pregrow can't grow it, and whether iOS honours LC_MAIN
  `-stack_size` is unverified; secondary threads get 524 KiB; VM creation and `-Xint` Java would
  stall Dine's UI). `uikit` queues UIKit changes on it and sends them to UIKit's thread in one batch
  per layout or draw pass; a TextView's measurement waits for UIKit's thread (`dispatch_sync`), so
  UIKit's thread never waits for the Android one, while Paint measures with CoreText on the calling
  thread. Nothing on the Android thread drains an autorelease pool, so each uikit entry point that
  makes ObjC objects there wraps itself in `@autoreleasepool`. Bitmap canvases work on any thread.
- **Generic logic moves to shared code** when its slot is extracted: the per-class draw-mode
  decision, MotionEvent and KeyEvent construction, touch dispatch and intercept order,
  LayoutParams interpretation, dialog content.
- **Binding is at link time:** one backend per slot per build, no runtime dispatch table. No
  build needs two backends of one slot in one process.

### How the interface grows

A slot function exists only when a milestone extracts it, and it lands with an implementation in
every backend the current builds select: `gtk` and `headless` from :=atl-port::M0=:, `uikit` and
`coregraphics` in the milestone that needs them. Natives not yet extracted stay in their GTK
files as gtk-backend code in legacy form, built only with `ui=gtk`. In other builds a call to one
throws `UnsatisfiedLinkError`, and that is how the next extraction list is found.

Shared code builds as its own meson static library whose dependencies exclude GTK, and glib outside
the desktop build (whose system graphene pulls glib's include dirs in): a stray GTK include fails
every build, a stray glib one `linux build atl-headless` and the iOS build, not `linux build atl`
alone.

### Loop slot

Shared MessageQueue natives call the loop slot: the calling thread's main loop if it is an app's
Android main thread, schedule that loop's next dispatch (now, after a timeout, or never), wake it
from any thread, and the same three operations on a worker thread's loop. Each app's main thread
has its own main loop instance; the glib backend has one per process (gtk runs one app).

A dispatch is one `Looper.loop()` call, which returns when no message is due, and also after a
message when the loop has other work waiting (`loop_main_yield`): layout passes, frames and input
reach the main thread as posts, and they run between dispatches. `tests/loop/loop_test.c` checks
the slot's rules on the poll and glib backends alone (`tools/dine test native`, `--gtk`).

- `glib`: the GSource for the main thread; workers keep ALooper, because app native code under
  `native=bionic` can attach file descriptors to a Java thread's ALooper.
- `cfrunloop`: a run-loop source on the app's main thread runs the posts and, when a dispatch is
  pending, `Looper.loop()`; a run-loop timer carries the timeout, and a wake signals the source and
  wakes the loop. Worker threads run their own CFRunLoop with a timeout.
- `poll`: a mutex and condition variable per loop, for headless builds.

glib idle and timeout callbacks outside the gtk backend become loop-slot posts to the main
thread.

### Shared C without glib

- `util.h` and `util.c` split: JNI helpers, logging and NIO buffer helpers stay shared; the
  `atl_safe_gtk_*` helpers go to the gtk backend; intent serialization to GVariant and the
  GVariant parcel natives sit in the gtk host backend (`src/backends/host/gtk/`: they exist for
  D-Bus and desktop notifications, and only a host backend holds JNI).
- `native_window.h` moves to the `native` slot, which isn't built (:=general-todo::ATL-175=:).
- AssetManager: its few glib string helpers become libc.
- MemoryFile: GHashTable becomes a small map; `memfd_create` becomes a platform helper.
- SystemClock: `elapsedRealtime` runs on `CLOCK_BOOTTIME` on Linux and `CLOCK_MONOTONIC` on Darwin
  (both count sleep); `atl_elapsed_ns` gives shared C that clock (the `device` events' stamps).
- ContentResolver's `file://` query answers null, as AOSP's; the content-type lookup is the
  `shell` slot's MIME lookup, which Dine's provider for picked files answers with.
  ConnectivityManager's network monitor is the `device` slot's `desktop-linux` backend.
- The GInputStream wrapper (`AssetInputStream.c`) serves only the gtk WebView native and stays with
  it until :=atl-port::M9=:'s WebView work.
- Matrix uses graphene (`src/shared/android_graphics_Matrix.c`; decided 2026-10-21); it
  cross-builds for iOS with NEON and no glib.

### Java

Opaque `long` handles stay. Names and values with GTK meaning become neutral when their subsystem
is extracted:

| GTK-ism in api-impl | Neutral form | When |
|---|---|---|
| `GskCanvas` as the Canvas implementation class | `android.atl.ATLCanvas` over a `struct gfx_canvas` (done) | :=atl-port::M5a=: |
| `Window.remove_gtk_background` | `Window.clear_background`, calling `ui_window_clear_background` (done) | :=atl-port::M1=: |
| `GDK_MEMORY_*` pixel formats in Bitmap | Android `Bitmap.Config` values; the backend maps them (done) | :=atl-port::M5b=: |
| `RenderNode.getGskNode` and its GskRenderNode natives | a node over a gfx display list | :=atl-port::M9=: |
| CSS class names set from TextView (bold, italic) | typeface style passed to the ui slot (done) | :=atl-port::M3=: |
| CSS classes for `setAllCaps`, `setTextAlignment`, Button's `ATL-no-border` | all caps in Java (AOSP's transformation), `ui_text_set_alignment`, the border from the view's background (done) | :=atl-port::M4b=: |
| `Paint.measureText` width estimate | text measurement from the gfx slot (done) | :=atl-port::M5c=: |
| AlertDialog's three toolkit-bound Buttons | dialog content as data (see :=atl-port::M2=:) | :=atl-port::M2=: |
| `GTK_FILE_CHOOSER_ACTION_*` ints in Activity | the `shell` slot's pick kinds OPEN and CREATE (done); OPEN_DOCUMENT_TREE answers `RESULT_CANCELED` until :=general-todo::ATL-103=: | :=atl-port::M7b=: (file picker) |
| Toast sent as a desktop notification | a ui-slot toast (done) | :=atl-port::M6b3b=: |
| `"xdgportal"` location provider name | `gps` and `network` named by the `device` slot's backend; `passive` added in Java (done) | :=atl-port::M7c=: |
| external intents sent over D-Bus from ContextImpl | links and files: the `shell` slot's open calls; another app's service: the host calls `host_starts_external_services` and `host_start_external_service` (gtk: D-Bus) (done) | :=atl-port::M7b=: (open links and files) |

## Build

- dine-atl stays a meson project, with one option per slot. The iOS build uses a meson cross file
  with the same clang, SDK and linker flags as `tools/cmake/ios.toolchain.cmake`.
- The Java artifacts (`api-impl.jar`, `framework-res.apk`, the gstub and ghax jars) come from the
  Linux build and go into the app bundle.
- iOS output: static archives in `out/ios/lib`, Java artifacts in `out/ios/share/atl`, built by a
  `tools/dine ios build-atl` step (like `ios build-art`). The test hooks (`ATL_DIALOG_ANSWERS`,
  `ATL_DUMP_VIEWTREE`, `ATL_DUMP_DISPLAYLIST`: `src/shared/test_hooks.c`, the ui backends' `dump.c`) build with meson
  `test_hooks`, default on; `DINE_RELEASE=1 tools/dine ios build-atl` turns it off, and the test
  APKs go to `out/tests/apks`, which only dev builds of Dine bundle.
- Dine `-force_load`s the archives, and the dev link's `-rdynamic` keeps their `Java_*` symbols
  through dead stripping; the release link has no `-rdynamic` (:=atl-port::M8a=:).
  The embedded host provides `JNI_OnLoad_translation_layer_main` so ART accepts the statically
  linked library.
- dine-art builds androidfw for iOS with its dependencies: libutils, libcutils, incfs-utils.
  libutils' epoll Looper is not needed on iOS (`native=none`) and is left out there.

## Milestones

Every milestone also requires: the gtk build passes Gravity Defied's row of the apps suite
(`tools/dine test apps --gtk -f '^gd$'`), and the runtime suite shows no regressions.

From :=atl-port::M5=: on, a stage has one target graded on headless, plus a check on the phone where the target
shows there. A milestone too big for that splits into lettered stages (:=atl-port::M4a=:, :=atl-port::M5a=:) before its work
starts; a bare number means the whole milestone. :=atl-port::M7=:'s stages, :=atl-port::M7a=: to :=atl-port::M7e=:, group the numbered
items of `notes/platform-features.md`; :=atl-port::M8f=:'s stages are its items.

A triage stage (:=atl-port::M6a=:, :=atl-port::M6c=:) is graded by its table, a design choice (:=atl-port::M5a=:'s renderer, multi-app's design)
by the decision and its reason written into its section. The Dine-only stages :=atl-port::M8b=: to :=atl-port::M8d=: have no
headless target yet: how they are graded is settled when the first one starts, and their sections
list the checks known so far.

### M7: platform features

Four slots by kind, `device`, `media`, `system` and `shell`, and one item per platform feature, each
with `desktop-linux`, `none` and `ios` backends and a section in a test APK:
`notes/platform-features.md`. Its notifications, media session, downloads and jobs items need parts
of :=atl-port::M8=:: they are stage :=atl-port::M8f=:.

The other items form five stages, grouped by reach and by the iOS work they share. A stage's target is its
items' test APK sections on headless and their phone checks.
- **:=atl-port::M7a=::** the `device` slot, sensors, vibrator, connectivity: what the triage APKs reach. Done
  (`notes/done/atl-port.md`).
- **:=atl-port::M7b=::** the `shell` slot (open links and files, share, file picker, MIME lookup) and the
  `system` slot with the clipboard: the pasteboard, types, and the sheets and pickers shown from
  UIKit's thread; with them AOSP's intent-filter matching
  (:=bug-tracker::ATL-34=:), one resolution answer for `resolveActivity` and
  `startActivity`, and the D-Bus intent helpers in the gtk host backend. Done
  (`notes/done/atl-port.md`).
- **:=atl-port::M7c=::** keystore (`system`), location with runtime permissions, the motion sensors behind iOS's
  Motion prompt (pressure, step counter, step detector) and the Info.plist merge (`device`; with it
  Save Image in the share sheet, :=general-todo::ATL-218=:, and the bundle's languages,
  :=bug-tracker::DINE-17=:), and the wallpaper and push stubs (`system`). A temporary
  "Reset app permissions" item in Dine's launcher clears every app's kept permission answers until
  a per-app permissions screen in the launcher's app info replaces it. Plan:
  `notes/done/M7c.md`. Done (`notes/done/atl-port.md`).
- **:=atl-port::M7d=::** the `media` slot: AudioTrack, SoundPool, AudioManager's
  volume and audio focus across Dine's apps, and AudioRecord behind the MICROPHONE runtime
  permission; on iOS AVAudioEngine, AVAudioSession's category from focus, stb_vorbis for Ogg
  Vorbis and AVAudioApplication's microphone prompt. Plan:
  `notes/done/M7d.md`. Done (`notes/done/atl-port.md`).
- **:=atl-port::M7e=::** `media`: MediaPlayer, MediaCodec's audio decoders, MediaExtractor and
  MediaMetadataRetriever; on iOS AVPlayer, AudioToolbox and AVAssetReader. The picture and
  VideoToolbox are :=atl-port::M9=:'s. Plan: `notes/M7e.md`.

### M8: inside Dine

The launcher installs and starts APKs; iOS foreground and background drive the Activity
lifecycle (what runs once Dine is backgrounded: `notes/background-tasks.md`); Back, Home and
the running apps list are in `notes/nav-gestures.md`; what is left of them is in the stages
below. The Dine-only stages :=atl-port::M8b=: to :=atl-port::M8d=: are left for later ([Milestones](#milestones)).

#### M8a: APK import and launch

Runs after :=multi-app::MA1=: and :=multi-app::MA3=: and builds on :=multi-app::MA1=:'s registry: an import installs the package (its registry
row, its APK in `apps/<pkg>/`), and the launcher reads the registry's rows (`notes/multi-app-support/design.md` "Registry",
`notes/filesystem/proposal.md` "Layout").

- Import from Files, with document types through Dine's Info.plist fragment
  (`apps/Dine/Resources/Info.plist`, merged since :=atl-port::M7c=:).
  From the PC an APK reaches Files by a Safari download over the LAN (untried), or `pymobiledevice3
  apps push --documents` puts it in Dine's Documents (needs `UIFileSharingEnabled`; unverified for a
  development-signed app on iOS 27).
- The APK goes to `apps/<pkg>/` and the app's data to `data/<pkg>/`, both in the prefix
  `Application Support/dine` that :=multi-app::MA1=:'s dev-screen runs already use (`dine_atl_run`'s
  `prefix_dir`).
- The launcher reads the registry's rows (package, label, icon, launcher activity) in place of
  `AppLibrary`'s `apps` table, which stores `id` and `name`. The registry has no label or icon
  column yet: this stage adds them (a schema version 2), its launcher being their only reader.
- Install parses the APK and writes its row in one transaction (`ATLInstaller`, :=multi-app::MA1=:). On iOS the
  VM starts to install, so a VM-free reader is needed only if the rows can't hold labels and icons
  (`notes/multi-app-support/design.md` "Further points"). Such a reader would be shared C in
  dine-atl over androidfw's C API (already linked into Dine), so the package suite grades on
  headless the code Dine runs; the API has no `AssetManager_delete` or `ApkAssets_delete`: each
  parse leaks until they exist. Adaptive icons resolve to XML: that reader can't draw one and falls
  back to a PNG, the VM draws them (AdaptiveIconDrawable, :=atl-port::M6b1=:).
- An APK without a launcher activity installs (an extension) and gets no tile; import warns about
  native libraries (`lib/*/*.so`), which iOS won't load.
- At start `dine_atl_run` passes no activity and Java picks the launcher one
  (`Activity.createMainActivity`). With none it calls `System.exit(1)`, which ends only that app
  (:=multi-app::MA3=:).
- The running apps list (`RunningApps`) and the run states that `notes/nav-gestures.md` Behaviour
  specifies, on the launcher's tiles. Several apps' list (an entry per task, each app's state, a
  close action) is :=multi-app::MA8=:.
- Release builds (`DINE_RELEASE=1`, `-c release`) start no app yet: only the dev atl screen calls
  `dine_atl_run`, and such a build keeps no `Java_*` symbol (`llvm-nm` count 0). ART finds those
  with dlsym, so once the launcher starts APKs, a release build must keep them: check the count,
  and if they are stripped, link with `-export_dynamic` or an exported-symbols list. Trap: the
  release link must never reach a dev archive: `DINE_RELEASE=1 tools/dine ios run` removes them and
  fails on a dev part in the bundle it built (`release_problems`, `tools/py/dine/ios.py`), and
  `-export_dynamic` would keep every symbol of one that got in.
- The package suite (`dine-atl/tests/package`, from :=multi-app::MA1=:) grades the label and icon columns.

**Done when:** the package suite passes on headless (the label and icon columns of the test APKs,
launcher resolution through the cli host without `-l`); on the phone a dev
screen imports from the dev payload through the same code (`test smoke`), and a release build
imports `demo_app.apk` and shows both strings (by hand).

#### M8b: iOS lifecycle

- Dine leaving the front calls `atl_nav_home` and coming back calls `atl_nav_front` (for every
  running app with several apps: :=multi-app::MA8=:): onPause and onStop, then onRestart, onStart and
  onResume, the paths the `nav` scenarios grade on headless. The
  container stays presented, a background task (`beginBackgroundTask`) keeps Dine running until
  the Android thread has run them, and Dine remembers whether the app was in front.
- The Dialogs and Home race: :=bug-tracker::DINE-1=:.
- A pause without a stop (`willResignActive`: Control Center, the app switcher) would be new task
  state in `src/shared/activity.c`, with a cli `-c` command and a `nav` scenario step: decided here.
- Phone check known so far: the nav APK's lifecycle lines around an iOS background and foreground.
  pymobiledevice3 has `developer core-device hid button home` and `dvt launch --no-kill-existing`,
  neither tried on the phone; otherwise by hand.

#### M8c: navigation settings store

- `notes/nav-gestures.md` Settings: the `navigation` store, the observable `NavigationSettings`
  model, agent `ui defaults`, `nav:main-ios`'s `defaults` steps (a verb the ios target lacks
  today), and the Dine setting that hides the home indicator for every app over :=atl-port::M6b3=:'s immersive
  mode.
- Phone check known so far: the settings steps of `nav:main-ios` (`notes/nav-gestures.md` Tests).

#### M8d: background probes

A dev screen answers the open questions in `notes/background-tasks.md` on the phone. Question 3 and
question 2's "exists and submits" take one log line each, question 5 one tap on the prompt; question
1 needs days of runs, question 4 the user's hands (another app playing audio); questions 6 to 8 are
code reads or the user's decisions. The task identifiers and background modes come through Dine's
Info.plist fragment (`apps/Dine/Resources/Info.plist`, since :=atl-port::M7c=:). Whether an app's
sound goes on in the background is this stage's too: since :=atl-port::M7d=: the iOS `media` backend
stops its engine and gives up the audio session as Dine leaves the front (:=platform-features::6=:).
The answers go into `notes/background-tasks.md` and set the iOS design of :=atl-port::M8f=:'s items.

#### M8e: several apps

Several apps at once on every backend: the roadmap is `notes/multi-app-support/todo.md`, its
design (approved 2026-11-02) and findings sit next to it, and `notes/steps.md` orders its stages
against this file's. Its stages replace this one; :=atl-port::M8a=:'s import builds on its registry (stage
:=multi-app::MA1=:).

#### M8f: background platform features

The notifications, media session, downloads and jobs items of `notes/platform-features.md`, one
stage each under that file's rules. Each needs parts of :=atl-port::M8a=:, :=atl-port::M8b=: or :=atl-port::M8d=: (its item says which), so
they run after :=atl-port::M8d=:, whose answers set their iOS design. Background location is :=atl-port::M8f=:'s too:
:=general-todo::ATL-239=:.

### M9: heavy

Compose (`compose_demo_app.apk`), SurfaceView and GLES, GL apps, and WebView: a `ViewGroup` backed
by a webkitgtk widget (`android_webkit_WebView.c`, gtk-only), a ui node kind on WKWebView for iOS.
RenderNode on the records backends: its natives build GskRenderNodes and are gtk-only;
a node would record into a display list that an op of its parent's list draws, with its
transform, alpha and clip ([Java](#java)). Layout's spans, line spacing and `StaticLayout.Builder`
setters, which Compose's text needs: :=bug-tracker::ATL-17=:. The cli host (headless)
doesn't unpack an APK's `lib/<arch>/`; only the gtk host does, so a native-library app's headless
stop is that gap.

Video, left by :=atl-port::M7e=:, once SurfaceView draws: a picture in MediaPlayer (`setSurface`,
`setDisplay`, the video size) and `MediaMetadataRetriever.getFrameAtTime` on every backend; on iOS
VideoToolbox decoders in MediaCodec and its codec list, and video tracks in MediaExtractor.
MediaCodec into any Surface: :=general-todo::ATL-301=:.

## Tests

| Suite | Home | Builds | Oracle | From |
|---|---|---|---|---|
| runtime | `dine-art/tests/runtime` | Linux; on the phone `corpus.toml`'s `[ios]` list, seven authored tests, each in a fresh Dine (`test runtime --ios`) | expected output and per-platform expectations | now |
| framework | `dine-atl/tests/framework` | headless, gtk; not on iOS: Dine's embedded ATL host has no instrumentation (:=general-todo::TOOL-31=:) | JUnit through `--instrument` and `test_runner.jar`; later CTS subsets at Android 10 (graphics, text, content, view) | :=atl-port::M2=: |
| package | `dine-atl/tests/package` | headless; not on iOS: its CLI rows check host-side files and Dine has no install path before :=atl-port::M8a=: (the interpreter suite's `installer:app-context` runs an in-app install on the phone) | expected parse results | :=multi-app::MA1=: |
| apps | `tests/android-compat/apps` | headless, gtk; on the phone all five, each in a fresh Dine (`test apps --ios`) | reaches `onResume`, no crash, log markers | :=atl-port::M5d=: |

- **Expectations per build:** `linux-x86_64-gtk`, `linux-x86_64-headless`, and `ios-arm64-uikit`
  for the interpreter and apps suites; the runtime suite's are per platform (`linux-x86_64`,
  `ios-arm64`), the toolchain suite's `ios-arm64`. A test that passes on one build and fails on
  another points at a backend.
- **Headless as the deterministic oracle:** fixed text metrics make view-tree dumps exact, and
  the `record` display list shows what the Java code drew independent of any rasterizer.
  Rasterizers get their own golden images with a tolerance (anti-aliasing differs between GSK,
  CoreGraphics and Skia).
- **Test-APK tool:** builds authored APKs from a manifest, resources and Java with `aapt2`,
  `javac` and `d8`, in the harness. Its first users are `looper.apk` (:=atl-port::M1=:) and :=atl-port::M2=:'s dialog APK.
- **Ground truth:** an Android 10 x86_64 emulator on `/dev/kvm` (present in WSL; the emulator is
  not installed) for screenshots and view bounds of the same APKs.
- **Phone runner for the AOSP run-tests** (:=general-todo::TOOL-14=:), shaped by one VM
  per process, an ART FATAL killing Dine, and no fork. The phone suites above start one fresh Dine
  per test through its dev control and run no AOSP run-test. The runner:
  - a test mode in Dine, selected with `dvt launch --env`; the free account's 3-app limit rules
    out a separate test app;
  - tests pushed with `pymobiledevice3 apps push`, run in batches in one VM, results written to a
    file and pulled with `apps pull` (`apps push`, `pull` and `rm` work on the development-signed
    Dine on iOS 27.2, measured 2026-11-29: :=general-todo::TOOL-14=:); syslog markers only for progress and crash
    detection;
  - after a crash the harness relaunches Dine and resumes at the next test; Dine also restarts
    every N tests, because tests change VM-wide state;
  - a smoke tier for each change and a full tier run by hand.
