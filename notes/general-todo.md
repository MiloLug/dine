<!-- SPDX-License-Identifier: MIT -->
# General todo

Non-defect work no stage of `notes/atl-port.md` owns: ideas, checks to run, claims nobody has
checked. Defects are in `notes/bug-tracker.md`; work a stage owns stays in that stage. Codes,
numbering and references follow `notes/bug-tracker.md`; the two files share the numbers.

- **A new find:** work no stage owns gets a code here; once a stage takes it, the entry stays here
  with an Owner line, so its ID keeps its definition.
- **Done:** the entry moves to `notes/done/general-todo.md`, keeps its heading, and shrinks to one
  line: title, date, commit.

## ART

### ART-19

**Port mterp, the assembly interpreter, to heap-base references.** dine-art runs the C++ switch
interpreter (`ART_USE_CXX_INTERPRETER`, `dine-art/art/build/Android.common_build.mk`), because
mterp uses references as pointers. The Linux runtime suite takes ~78 s with it, ~52 s with mterp.
Proposal, test order and findings: `notes/mterp/`.

### ART-20

**Trim ICU's data.** `out/ios/lib/libicudata.a` is 33 MB: ICU is built with
`--with-data-packaging=static` and no data filter (`tools/libexec/build-ios-deps.sh`).

### ART-21

**Trim the boot class path.** Release builds boot 7 jars (`kBootJars` in
`native/artbridge/artbridge.cpp`), dev builds 10 (`DevVmArgs` adds the junit jars). Each one is
opened at startup; the gain is unmeasured.

### ART-22

**A prebuilt boot image to win back startup time.** dine-art loads no boot image and no compiled
code: both hold absolute 32-bit references, while its heap references are offsets from one heap
reservation (`notes/art-findings.md` "Runs on the phone"). An image would need its references
relocated to that base (unchecked). Without an image `dine-0001-hello` takes 0.15 to 0.20 s on
Linux, against 0.03 s warm with one (`notes/art-findings.md`).

### ART-25

**Think about a "standard" unwind method for shared objects after a thread crash**: a Java
extension where an object defines a method that undoes a half-done change to its state. When a
thread is parked after a fault while holding that object's monitor, ART would force-release the
lock and run the method, which tells the next user of the object that its state is whole. Without it the
lock is released with the state as the fault left it, or Dine quits. Low priority, after the JDK code is
replaced. Context: `notes/multi-app-support/design.md` "Native faults" (the monitor rule).

### ART-27

**Bring dex2oat back, run once per install, after :=multi-app::MA1=:.** dine-art has no oat or vdex for
app dex, so every start verifies the dex at run time (`notes/art-findings.md` "How ART starts on
Linux") and inflates a deflated dex into anonymous dirty memory. dex2oat's default
`--copy-dex-files=true` copies a compressed dex into the vdex, which ART maps from the file
(unchecked in dine-art), so the stored APK stays the original. Headless build, 10 starts each, the
APK's dex deflated vs stored and 4-byte aligned: dirty memory 15.7 vs 11.3 MiB with a 4.2 MB dex,
21.9 vs 14.5 MiB with a 6.9 MB dex, the difference moving to clean file pages; start time equal
within the spread. Whether iOS leaves clean file pages out of Dine's memory limit: unchecked. Trap
when measuring: an APK on tmpfs, or copied and not yet written back (`sync`), shows its mapped
pages as dirty. iOS can't fork or exec, so dex2oat would run in-process there (unchecked). Compiled code has :=general-todo::ART-22=:'s absolute-reference problem, and iOS
may refuse to execute pages that aren't signed (unchecked for Dine); a verify-only output (vdex,
no machine code) would avoid both (unchecked). `OatFileAssistant::GetBestOatFile` returns no oat
file either (:=bug-tracker::ART-23=:).

### ART-31

**Runtime behaviour no test would see break** (overhaul A2, 2026-11-14):
- jars with a stored, aligned `classes.dex` are mapped, not inflated (`definitions.mk`,
  `d8-jar.sh`): nothing reads the mapping back;
- `OatFileAssistant::GetBestOatFile` answering nothing when an old dalvik cache holds an oat file;
- `ProcessCpuNanoTime` and `Thread::GetCpuMicroTime`'s Apple branch (GC statistics and CheckJNI
  read them); `dine-0008` grades `ThreadCpuNanoTime` only;
- the hidden-API warning gate, the sentinel fault page left out on Apple arm64 and the invoke
  stub's 32-bit frame size: arm64 or log-only, with no output a test compares;
- `dine_atl_open` with a directory it can't use or a thread it can't start, and `dine_atl_run` after the art screen made
  the VM: no dine-ui step reaches them;
- `tests/probes/multi-app/` (`run.sh`: storm, juclock): no `tools/dine` command runs it;
- `parkNanos` and `parkUntil` with MAX_VALUE on Apple: `dine-0004` guards the clamp, and no build
  without it was ever run;
- whether a second class loader works for a JNI library linked into the app (A2-11): untried;
- `dine-0009-no-dex2oat` passes on two absences: no run shows its fake dex2oat's marker appears on a
  runtime that does exec it;
- `dine-0006` gives the idle thread 1 s over its 10 s timer, so a loaded machine can fail it, and
  `dine-0003-https` rests on badssl.com's hosts staying as they are.

## ATL

### ATL-6

**Cut draw cost under `-Xint`, after :=atl-port::M5d=:'s frame-time measurement.** Candidates: Canvas ops batched into one
JNI call per draw, JIT through StikDebug where the phone has it (:=general-todo::DINE-6=:).

### ATL-7

**Apps that are keyboards:** `InputMethodService` over the Wayland input-method protocol, gtk-only.
After :=atl-port::M9=:, if ever.

### ATL-19

**The system serif design on iOS.** Serif text is Times New Roman: CoreText has no public call
for the system font's serif design (New York), which UIKit reaches through
`UIFontDescriptorSystemDesignSerif`. uikit could hand `cg_font` the serif font it builds.

### ATL-20

**Roboto on iOS, for Android's text widths.** SF is wider than Roboto and its lines taller (:=atl-port::M5c=:'s
metric table), so a layout sized in dp around Roboto text can wrap or cut a
word. Roboto (Apache 2.0) as the default sans of TextViews and Paint would match Android, at the
cost of the font files in the app and of iOS's own look.

### ATL-21

**TextKeyListener for text fields.** A text EditText has no key listener: `getKeyListener()` is
null, where AOSP returns a TextKeyListener, so app code that reads it (editability, its
capitalization) finds none. The number, phone and datetime classes have theirs.

### ATL-22

**Check CoreText off UIKit's thread.** gfx measures and lays out text with CoreText on the Android
thread and on workers, on Apple's word that its objects are thread-safe; no run has stressed it
on iOS 27.

### ATL-29

**An optional Linux service for alarms and background work of apps that aren't running**, only
where systemd or D-Bus have no standard mechanism for it. Planned on its own; without it nothing
breaks and those alarms don't fire. Lowest priority. Context: `notes/multi-app-support/design.md`
"Platform mechanisms".

### ATL-30

**Service management:** a slot that lets the user enable, start and stop apps as services (systemd
user units on Linux, an internal manager in Dine on iOS) with a UI for it. A proposal, separate
from multi-app support: `notes/service-management/proposal.md`.

### ATL-31

**Think about an optional alarm connector for AlarmKit**, so an Android alarm clock app
(`AlarmManager.setAlarmClock`, the `AlarmClock.ACTION_SET_ALARM` intent) sets a system alarm on
iOS. Very low priority. The mapping and its open question are in `notes/background-tasks.md`
(question 9). iOS knowledge, untested:
- AlarmKit (iOS 26 and later) lets an app schedule alarms and timers that ring like the Clock
  app's, through the silent switch and Focus, shown on the lock screen, after a one-time permission
  prompt and with a usage string in Info.plist. No paid-only entitlement for it is known.
- Without it, iOS alarm apps use a scheduled local notification (its sound plays at most 30 s; the
  silent switch and Focus mute it) or stay alive in the background playing silent audio (no alarm
  after a force-quit). Critical alerts ring through mute but need an entitlement Apple grants on
  request.
- `AlarmManager` wake-ups that run app code have no iOS equivalent besides a keep-alive; they stay
  in the jobs item of `notes/platform-features.md`.

### ATL-32

**Think about file isolation between apps**: today every app can read the others' files, since all
of them run as one OS user under one prefix on Linux and in one sandbox on iOS
(`notes/multi-app-support/design.md`, the trust point). Much later. On Linux a per-app sandbox
(bubblewrap or similar) is one candidate; iOS gives one sandbox to all of Dine, so there the layer
would have to do it. Nothing checked. Linux mounts and storage permissions are the later stage of
the filesystem slot (`notes/filesystem/proposal.md`). Gravity Defied's file browser goes up from
its data dir to the prefix's `data/` and lists it (:=atl-port::M6c=:, headless).

### ATL-42

**An action bar on screen.** :=atl-port::M6b1=: gives `getActionBar()` Android 10's whole API with nothing
drawn: the title, the Up button, tabs (`NAVIGATION_MODE_TABS`) and the options menu
(`onCreateOptionsMenu`, action items, overflow) reach no build. gtk's header bar comes from the
gtk host, not from ActionBar. A native bar per backend (UINavigationBar and a UIMenu on iOS, the
header bar and a menu on gtk) would show them; no stage owns it.
- Reach (:=atl-port::M6c=:, headless): multitouch's `onCreateOptionsMenu` inflates one always-shown action
  with a submenu of 7 checkable items, and Gravity Defied adds one item per current command and
  calls `invalidateOptionsMenu` on each screen change. Neither menu shows, and the MENU key
  (`key down 82`, `key up 82`) opens nothing. dine-atl calls neither `onCreatePanelMenu` nor
  `onPreparePanel`; whether multitouch's AppCompat delegate would build the menu itself: unchecked.

### ATL-43

**`getOnBackInvokedDispatcher` (API 33).** androidx calls it only when `SDK_INT` is 33 or more,
and :=atl-port::M6b1=: raises the level to 29, so nothing reaches it yet. It comes with the next raise: an
`android.window` dispatcher per window that Back consults before `onBackPressed`. Predictive back
stays out of scope (`notes/nav-gestures.md`).

### ATL-49

**Clickable links in text.** :=atl-port::M6b1=: draws a `ClickableSpan` or `URLSpan` run as a link (underline,
`linkColor`), but no build is known to route a tap on it in a shown view. `LinkMovementMethod` and
`Linkify` are AOSP's since dine-atl 7888acf0, and a tap at the link's place in the `Layout` clicks it (`TextViewTest`); whether the
toolkit's lines agree with the `Layout`'s is unchecked, and a toolkit label reports no character offset under a touch. A tap would
need an offset-at-point call per backend (Pango `xy_to_index`, TextKit's glyph lookup).

### ATL-50

**Nobody has checked that `TextView` draws the spans of a styled resource string** (`<b>`, `<i>`, `<u>`). That it reaches the
app as a `Spanned` has a test since dine-atl 60258d97 (`testAStyledString`).

### ATL-51

**Native scrolling for ListView and RecyclerView (to be decided).** ScrollView and
HorizontalScrollView are native scroll nodes since :=atl-port::M4a=: (`ui_scroll_new`; UIScrollView on uikit),
while ListView and RecyclerView scroll in their own Java code, so on iOS they lack UIKit's fling
and bounce. The approach is open: a scroll node per list, a native list view (UICollectionView),
or UIKit's scroll physics fed into the Java scrolling. RecyclerView ships inside the app (androidx).

### ATL-63

**Spinner's drop-down off gtk.** `Spinner` is a gtk widget (`native_constructor`,
`native_setAdapter`, `Spinner.java:34-35`, legacy natives built only with ui=gtk), so a layout with
a Spinner throws `UnsatisfiedLinkError` on headless and uikit. :=atl-port::M6b3b=:'s PopupWindow and
ListPopupWindow on the window registry are the path AOSP's Spinner takes (`DropdownPopup`); they
work on every backend since :=atl-port::M6b3b=: (2026-11-08). The user left it out of :=atl-port::M6b3=: (2026-11-07).

### ATL-68

**Glass drop-downs on iOS.** ListPopupWindow, AutoCompleteTextView's drop-down and Spinner fall back
to the theme's `popupBackground` when the app sets none; on uikit that default could be a glass
material behind the app's rows, as the dialog panels mirror iOS's alert. A popup whose app set a
background keeps it. Lowest priority (the user, 2026-11-08).
- Where: `dine-atl/src/api-impl/android/widget/PopupWindow.java` (`setBackgroundDrawable`),
  `src/backends/ui/uikit/view.m` (the window containers).

### ATL-69

**Report the display cutout's shape.** Android apps read the notch through
`WindowInsets.getDisplayCutout()` (API 28: safe insets and bounding rects; Developer options
"Simulate a display with a cutout" fakes one). ATL has a `DisplayCutout` stub that is always
`NO_CUTOUT` (`Display.java:72`), and `WindowInsets.getDisplayCutout()` returns null, so a window
that takes the notch (:=atl-port::M6b3c=:'s `cover_top` with `SHORT_EDGES`) can put content under it. The user
(2026-11-08): it must depend on the iPhone model, or better use an iPhone cutout API if one exists.
iOS has no public notch-shape API: `safeAreaInsets` gives only the strip's height. A private
`-[UIScreen _exclusionArea]` is reported to return the notch's rect (unverified on iOS 27); else a
table keyed on the device model (`utsname.machine`). Dine would send it with the insets.
- Found 2026-11-08 (:=atl-port::M6b3c=: planning).
- Where: `dine-atl/src/api-impl/android/view/DisplayCutout.java`, `WindowInsets.java`, `Display.java`;
  Dine's `Navigator.sendInsets`.

### ATL-73

**`Resources.Theme.rebase` isn't called after a configuration change.** It re-applies the styles a theme was built from
against its Resources' current configuration, so that `?attr` colors and drawables follow a night change; it works since
dine-atl 60258d97, and `ATLLoadedApp` still has to call it. After an :=atl-port::M6b3c=: night change, Resources lookups re-resolve
but an existing theme's attributes keep their day values, also in the activities that cover uiMode,
and so may the color behind the window (`Window.backgroundColor`, from the theme's
`colorBackground` when the root has no color drawable; unchecked).
- Found 2026-11-08 (:=atl-port::M6b3c=:).
- Where: the night change in `dine-atl/src/api-impl/android/atl/ATLLoadedApp.java` (`applyNight`).

### ATL-103

**The `fs` slot and the Android path layer.** `notes/filesystem/proposal.md` designs it and says its
stage is "to be added … when the fs todo is written": this entry is that todo, and the stage isn't
planned. Built: the prefix root, the registry, `apps/<pkg>/` and `data/<pkg>/` (:=multi-app::MA1=:). Not
built:
- the slot, with `linux` and `ios` backends and one native for every root, in place of
  `ATLPaths.java`'s copy of the env logic;
- the mapping between Android paths and host paths: `/sdcard`, `/data/data/<pkg>` and the like have
  none, and Java file I/O, the headless build and iOS never see the gtk executable's libc override;
- Context's dirs: `getExternalFilesDir(type)` returns `getFilesDir()` and ignores the type, and
  `getCacheDir()` is AOSP's `<data dir>/cache` on every build, on iOS under the prefix, not in
  Library/Caches (both code-checked);
- shared storage with Android's public dirs, and the hidden `Android/data`, `Android/obb` and
  `Android/media`: `Environment.getExternalStorageDirectory()` returns the app's data dir, so
  Gravity Defied's own file browser (`Mods>`, `Install levels.mrg`) opens there (:=atl-port::M6c=:, headless);
- install-time storage permissions in place of today's grant to every app;
- a `DocumentsProvider`: `createDocument` and `copyDocument` throw, and a folder pick
  (`ACTION_OPEN_DOCUMENT_TREE`) answers `RESULT_CANCELED` on every build until one exists;
- later, platform things: `FileObserver` notifications, a MediaStore scan, iOS backup exclusion.

Linux mounts and isolation between apps are :=general-todo::ATL-32=:. Items not marked code-checked are
from `notes/filesystem/findings.md`, not rechecked.
- Where: `dine-atl/src/api-impl/android/content/Context.java`,
  `src/api-impl/android/atl/ATLPaths.java`; `notes/filesystem/`.

### ATL-104

**A camera bridge.** `notes/meta.md` lists camera among the platform bridges and says it has no item
yet. No stage, `notes/platform-features.md` item or entry covers it: a search of `notes/` for
"camera" finds that one line. What ATL does for `android.hardware.Camera` today: unchecked.

### ATL-105

**SeekBar, DatePicker, TimePicker and MemoryFile exist only as gtk natives.** `dine-atl/meson.build`
lists `android_widget_SeekBar.c`, `android_widget_DatePicker.c`, `android_widget_TimePicker.c` and
`android_os_MemoryFile.c` under `legacy_srcs`, built only with ui=gtk. By the rule in
`notes/atl-port.md` "How the interface grows", a call to one throws `UnsatisfiedLinkError` on
headless and uikit. Seen on the phone (2026-12-28): Replica Island ends with A01 when its settings open, OpenSudoku in a
dialog; Dine and the other apps go on. Spinner is :=general-todo::ATL-63=:. For MemoryFile the plan is a small map
in place of the GHashTable and a platform helper for `memfd_create` (`notes/atl-port.md` "Shared C
without glib").
- Where: `dine-atl/meson.build`, `src/api-impl-jni/widgets/`, `src/api-impl-jni/android_os_MemoryFile.c`.

### ATL-106

**The cli host doesn't unpack an APK's `lib/<arch>/`.** A native-library app's headless stop is that gap
(:=atl-port::M9=:). The gtk host's unpacking threw for an APK with such an entry, because its thread
belongs to no app yet; since :=ATL-clean-18-12-26::C5=: (2026-12-20) `AssetManager.extractFromAPK` finds the
app by the APKs and writes into its data dir.
- State: seen on headless with Vector Pinball (`pinball` in the apps suite), which finds no `libgdx-box2d.so`. gtk: read from the code; osmdroid, which
  showed the throw (2026-12-09, `lib/x86_64/libsqliteX.so`), wasn't started again.
- Where: the cli host's APK loading; `dine-atl/src/main-executable/main.c` (`extract_from_apk`),
  `src/api-impl/android/content/res/AssetManager.java` (`extractFromAPK`).
- Plan: `notes/possible-plans/ATL-106.md`, written before the gtk fix.

### ATL-120

**Named constants for Android's values in native code, then a sweep for unexplained magic
numbers.**
- Configuration constants are written in C as literals with the Java name in a comment:
  - `/*KEYBOARD_QWERTY*/ 2`, `/*UI_MODE_NIGHT_YES*/ 0x20`;
  - left: `dine-atl/src/backends/host/cli/main.c` and `src/api-impl-jni/android_content_res_AssetManager.c`; `Context.c` and gtk's
    `display.c` have names.
- The source: `@java.lang.annotation.Native` constants in `src/api-impl/android/content/res/Configuration.java`, which `javac -h` writes into
  `generated_headers/android_content_res_Configuration.h`.
- ATL's own two-value fields get typed enums: `ui_display.keys` (`UI_DISPLAY_KEYS_SOFT`/`_HARD`
  are `#define`s in `src/slots/ui.h`). `UI_DISPLAY_UNKNOWN` stays the shared "not reported".
- Night stays Android's int: it crosses JNI, `atl_window_config`, `native/artbridge/include/dineart.h`
  and Swift (`apps/Dine/Sources/Dine/Navigation.swift`, a literal `0x20`). A named constant in
  `dineart.h` would serve the Swift side.
- Then sweep dine-atl, artbridge and Dine for other numbers without a name or an explanation
  (flags, masks, sizes, timeouts); name each or say why.

### ATL-121

**Check FILL_AND_STROKE text on gtk: the fill and the outline may sit a subpixel apart.**
`draw_text` fills with GSK's text node (`gtk_snapshot_append_layout`, hinted glyphs) and strokes
the layout's outline (`gsk_path_builder_add_layout`), which may follow unhinted shapes. Unchecked:
draw large FILL_AND_STROKE text into a bitmap and compare where the stroke's middle and the
glyphs' edges fall.
- Where: `dine-atl/src/backends/gfx/gsk/canvas.c` `draw_text`.

### ATL-127

**Graphics behaviour no test would see break** (overhaul A1, 2026-11-14; A4 and A11 added to it):
- `RGBA_F16` conversions (`bitmap_pack`, `bitmap_unpack`);
- the frees of paints, paths, shaders and a display list's refs: only drawables, dialogs and views
  print a line a script greps;
- gsk Paints taking GTK's text settings again after a `GtkSettings` change (`gsk_text_follow_gtk`'s
  notify path): `TextViewTest` checks the first copy only, and nothing sets `gtk-font-name`;
- `BitmapNdkTest` on headless runs the test hook's own lock and unlock code, not
  `src/libandroid/bitmap.c` (`--gtk` runs it);
- gsk's bitmap-shader transform branches (A4's second round): a shader matrix with rotation, skew
  or a mirror, and REPEAT or MIRROR under a scale (`transform_affine_unscaled`, `append_bitmap_shader`);
  only a scale with CLAMP is read;
- gsk's isolation of each Java-drawn view (`WrapperWidget`): a CLEAR rect of a child over a coloured
  parent read from the window would show it; its cost in frames is unmeasured, as is cairo's group per
  fill-and-stroke (M6b1-10, M6b2-6, A3's review);
- `GLUtils.texImage2D`'s packing of bitmap words (M6b1-14): gtk's GL only, with :=atl-port::M9=:'s GL work;
- an ImageButton's themed background in a display list (M5d-11): `controls:main` dumps none; a
  `round_rect` line in the button's block would show it;
- gsk's guard for an empty or non-finite bitmap rect on a view (code-path proof only), and stroked
  text on the phone's view path (A4);
- `BlendModeTest#testShadedTextIsFiltered` and `#testModulateOfAShadersGlyphs` compare two
  bitmaps with no check for ink, so they pass where no text draws (framework-r2-2);
- a gradient's negative periods and the period cap have no pixel test (A1-20).

### ATL-129

**Host and lifecycle behaviour no test would see break** (overhaul A3, 2026-11-14):
- a thread attached without a group takes the host's app on gtk and on a headless run of one app
  (`host/cli/main.c`, `main-executable/main.c`); only ART's half has a test (`dine-0005`);
- the gtk host's brightness path (GNOME's power settings over D-Bus, else `/sys/class/backlight`,
  its save file and restore): the scripts read only the cli host's `host: brightness` lines;
- a throw in an activity's `onStop` or in an insets callback: no row has one;
- the results of activities that `FLAG_ACTIVITY_CLEAR_TOP` closes (`RESULT_CANCELED` at their
  callers);
- the embedded host keeping a night mode set before the app's start (`embedded.c`): iOS only, and
  no run sets one in that window;
- code-path proof only (A3): the local refs the gtk host drops for the activities it starts, and the
  class ref of a popup answer; the cost of glib's `g_main_context_pending` per message is unmeasured.

### ATL-133

**App-supplied fonts draw in the system sans.** `Typeface.createFromAsset`, `createFromFile`,
`Typeface.Builder.build` and `res/font` return DEFAULT (`Typeface.java`), so an app's icon font or
brand font is lost. The gfx slot loads no font file.
- Related: :=bug-tracker::ATL-15=: (a Button's and a field's family), :=general-todo::ATL-19=: (iOS serif), :=general-todo::ATL-20=: (Roboto's widths).
- Where: `dine-atl/src/api-impl/android/graphics/Typeface.java`, `src/slots/gfx.h`.
- Found 2026-11-15 (overhaul A4, stage row M5c-8).

### ATL-135

**On the phone a color filter is computed per pixel on UIKit's thread at each replay of a view's
list.** A bitmap op keeps its filtered image on the op (`bitmap_op_image`), but every redraw of a
view records new ops, so a tinted nine-patch (one op per slice, each filtering and keeping a copy
of the whole bitmap) runs `filtered_image` nine times per redraw; a shader through a color filter
(`draw_filtered_shader`) has no cache at all and filters each device pixel of the clip, up to
1170 x 2532, per replay. Nothing was timed.
- Design: filter where the list is published, on the Android thread (`cg_list_publish`), into a
  cache kept on the bitmap and keyed by filter, alpha and generation, so slices and later
  recordings share one filtered image; render a filtered shader's pixels once per op at publish.
- Where: `dine-atl/src/backends/gfx/coregraphics/draw.c`.
- Found 2026-11-15 (overhaul A4, audit A4-16, stage row M6b1-9).

### ATL-139

**Views redraw whole, and the display link runs on UIKit's main run loop.** A draw replaces a view's
whole display list (`draw_view` in `records/ui.c`): no dirty rects, so a small invalidate records
and replays everything. uikit's `CADisplayLink` is added to the main run loop and posts each
waiting app's pass to its Android thread; one on the Android thread's own run loop would save the
hop (unverified on iOS 27).
- Where: `dine-atl/src/backends/ui/records/ui.c`, `src/backends/ui/uikit/view.m` (`records_draw_wanted`).
- Found 2026-11-20 (overhaul A5a, stage row M5b-6), from :=atl-port::M5b=:'s Open line.

### ATL-141

**gtk prints no `viewfreed:` line.** `ATL_DUMP_VIEWTREE` makes the records backends print a
`viewfreed:` line for each view freed, which `views:main` checks on headless; gtk's `ui_view_free`
prints nothing, so a wrapper that is never unreffed fails no check.
- Where: `dine-atl/src/backends/ui/gtk/view.c`, `dine-atl/tests/app-ui/views/views.py`.
- Found 2026-11-20 (overhaul A5a, audit A5-17's last clause).

### ATL-144

**Hand checks on the phone that no run makes: input, and looks and facts no step reads.** Input:
`test dine-ui` makes finger taps and edge swipes on Dine's own UI, and the ios rows of `app-ui`'s `controls`,
`dialogs`, `input`, `keyboard`, `popups` and `text` put fingers and keys on test apps. Automatable: `dbg ui tap` and `drag` make
real touches and `press` hardware key events (uidrive); the checks are later work. iOS's own system
gestures (the home indicator, Control Center) stay by hand. The last bullets (looks and facts) are
checks the phone's steps and ios rows would need a new line or agent output for.
- A hardware keyboard (:=atl-port::M4a=:): Tab, the arrows, Enter, Esc, a typed letter, and the character an arrow
  key carries (`input.m` takes the first UTF-16 unit of `UIKey.characters` for every key; what
  UIKit returns for arrows and function keys was never observed); a held key cancelled by the
  system (Control Center) clicks nothing (`pressesCancelled` sets `FLAG_CANCELED`; headless
  proves the shared half, `key cancel`).
- Text input (M4c-5, M4c-13): the software keyboard's own typing, a CJK keyboard's marked text,
  the selection handles and edit menu, a selectable TextView's Copy, the return keys and the pads'
  Done bar, password dots, the number keyboard, the keyboard after Home and front; toggling
  `secureTextEntry` or swapping the field while it is first responder (the multi-line change) may
  drop the keyboard or clear the text; on gtk typing, Enter and the selection, the signal order
  inside `gtk_editable_insert_text`, focus leave on window deactivation. A keyboard shown with an
  empty `inputView` (a field with no `tap_keyboard`) was seen on iOS 27 (overhaul A6): no keyboard,
  the caret stays.
- `delaysContentTouches` on the real touch path.
- A press on a selector row on the phone and on gtk (:=atl-port::M5b=:); the redraw `View.invalidateDrawable` asks
  for is graded nowhere (`input:main` reads `getCurrent()`; display lists are dumped by
  `graphics:draw` only).
- The three cases of `ATLOutsideWatch` (:=atl-port::M6b3b=:): a tap on a second field closes an open drop-down, a
  touch-modal window without a dim catches the touches outside it, a NOT_TOUCHABLE one lets them
  through. `dbg ui activate` never passes through UIKit's hit test; `dbg ui tap` does.
- :=atl-port::M6b3c=:'s hand checks on the final build: the home indicator's swipe with `hideNavigation` and not
  `immersive`, the top edge's deferral with the status bar hidden (`Navigation.swift`,
  `prefersHomeIndicatorAutoHidden`; :=general-todo::DINE-7=:). The keyboard's corners show
  the window's background (`frame.background` on the surface; screenshot 2026-11-22).
- :=atl-port::M6b3c=:'s experiment K2: whether UIKit scrolls an `ATLScrollView` to a first-responder field on its
  own (a scroll report with no touch after `insert` into `ResizeActivity`'s field); the stage's
  Status records neither the result nor an Open line, and `view.m` has no suppression.
- `Configuration`'s keyboard fields (late fix `76313409`): no phone scenario reads them
  (`screen:appearance` matches night lines; the `text` rows have no Back or Next step), so they stay
  unverified on iOS; the code is shared with headless, where `KeyboardConfigTest` covers it.
- Looks and facts no phone step reads (overhaul A5b, round 1): `nav: frame` prints neither the
  frame's color nor its light flag (M3-4: `views:real-app-ios` could wait for `1a1b20`,
  `activities:main-ios` for B's `2196f3` light; both seen in screenshots 2026-11-22); a TextView's
  background color and padding on UILabel (M3-7: the agent's `ui ls`
  prints neither); the release of the surface when a window closes (M3-12: no line, no count); a
  field changed in kind while it edits, two changes before a delivery, a field's deferred first
  responder (M4c-11); the in-flight frame skip, a view that stops drawing clearing its layer and
  `replace_native`'s hand-over (M5b-5); the capped field's growth and its last lines on the phone
  (M5c-2: the `text` rows type into `name` and `enter` only); a Button with a background and
  padding keeping no UIKit insets (M6b3a-5: no `framed` step in `controls:tap-ios`); VoiceOver
  staying in the topmost modal window (M6b3a-7: an absence check in `dialogs:content-ios` if the
  agent's walk honours `accessibilityViewIsModal`); the uikit panel's room after a window
  resize (M6b3c-13).
- Code-path proof only on uikit (overhaul A4 to A8): the edit refusal (`editable`; the agent's
  `insertText:` skips the delegate), a refused toolkit focus under FOCUS_BLOCK_DESCENDANTS, touches
  of a disabled or transparent container's children, ATLScrollView's pan under its `hitTest:`
  (a hand scroll of `lists` or `scrolled`), the touch state per app with fingers on two apps, the
  draw layer of a view that `scrollTo`s itself.
- State: open; found 2026-11-20 (overhaul A5b, stage rows PreM4-M4a-1, M5b-4, M6b3b-2, M6b3c-3,
  M6b3c-15, late-5, from the old plans and the audit; round 1: M3-4, M3-7, M3-12, M4c-11, M5b-5,
  M5c-2, M6b3a-5, M6b3a-7, M6b3c-12, M6b3c-13).

### ATL-146

**META+TAB cluster navigation isn't wired.** `ATLInput.performFocusNavigation` has no cluster
branch (`FOCUS_FORWARD` between keyboard navigation clusters); :=atl-port::M4a=:'s plan listed it as a default
taken and it reached neither the stage's section nor an entry.
- Where: `dine-atl/src/api-impl/android/view/ATLInput.java` (`performFocusNavigation`).
- Found 2026-11-20 (overhaul A5b, stage row PreM4-M4a-4).

### ATL-155

**Text and widget behaviour no run fails without.** Claims of the text and widget stages that the
overhaul's area A6 read and left unproven; none shows a defect. Each names the run that would close
it.
- Typeface style: the dump prints no base style, so a `setTypeface(BOLD)` that stopped reaching a
  backend fails nothing (M3-8): a `textstyle:` line in `records/dump.c` and a bold TextView in
  `controls:main`. Likewise the alignment (`ui_text_set_alignment`, M4b-6): a dump word and the
  `centered` TextView.
- `HorizontalScrollView` has no test of its scroll (PreM4-M4a-7; `input:pan` drags one whose content fits):
  a ScrollTest case (clamp, echo).
- Inflated controls and fields (M4b-7, M4c-4, M5c-6, M5c-11): no test APK inflates a ToggleButton
  with `textOn`, a CheckBox with `checked`, an EditText with `inputType`, `maxLength`, `digits`,
  `imeOptions` or `singleLine`, a TextView with `maxLines`, `minLines` or `lines`; `android:height`
  isn't read; `setMinHeight` and `setHeight` have no `LineLimitTest` case.
- Keyboard follow (M4c-8, M4c-9, late-1 to late-4): no test moves focus off every EditText and reads
  the keyboard; a toolkit tap's request following Java's focus to a next field (`text tap`, then a
  `text action` Next); `atlToolkitFocus(false, false)` after a show.
- `setText` makes a different Editable and the old one stops reporting (M4c-10): `assertNotSame`
  across two `setText` calls and a watcher the old Editable's edits don't reach.
- gtk: a non-ASCII run before a styled run, to prove `atl_utf8_offset` in `text.c` against Paint's
  width (M6b1-11); a TextView with no `setTextSize` against its own Paint (bugs-ab-6, M5c-12);
  `getLineHeight` against `getFontMetricsInt` (M5c-12); the CSS providers a view frees when it
  replaces them (M6a-7).
- `getLayout` rebuilds when the typeface changes (bugs-ab-7): `testLayoutFollowsTypeface`.
  `getLayout`'s lines and `getLayout` under `setTextAlignment` come from Paint, not the toolkit's
  label (bugs-ab-3): accepted, as the plan says; no test compares them.
- Phone: :=bug-tracker::ATL-13=:'s uikit EditText and :=bug-tracker::ATL-37=:'s installer tile were never run (bugs-ab-8). On
  headless and uikit a compound drawable takes no space, so `getLineCount` counts for a narrower
  width than the label has (:=bug-tracker::ATL-86=:, bugs-ab-2).
- Code-path proof only (overhaul A6, A8): gtk's ellipsis, alignment, `editable` and
  `focus_on_click` on a GtkText, its report flush in `input_tap`; a theme without a text color on
  gtk and the phone; the text color after uikit's selectable swap; ellipsize in the measure key.
- State: open; found 2026-11-21 (overhaul A6, stage rows M3-8, PreM4-M4a-7, M4b-6, M4b-7, M4c-4,
  M4c-8 to M4c-10, M5c-6, M5c-11, M5c-12, M6a-7, M6b1-11, bugs-ab-2, -3, -6, -7, -8, late-1 to
  late-4).

### ATL-149

**Gaps a Linux run could close, found in the stage claims of the input and view code.** Each is a
claim some stage's notes make that no check would fail without; none shows a defect.
- gtk's view-tree dump (`ATL_DUMP_VIEWTREE`) is read by no gtk run: `views:main` diffs the tree
  on headless only, so a broken gtk dump or a gtk layout that drifts from the headless shape
  fails nothing (M0-4). Compare its shape with the headless golden, as
  `dine.viewtree.shape_problem` does for the phone. The gtk dump also prints an EditText as `GtkText` without its
  text, an ImageView as `GtkPicture`, a ProgressBar as a fixed name, and skips a scroll node's
  subtree (`gtk/dump.c`, overhaul A8-7): a shape compare needs those first.
- `fitsSystemWindows` from the XML attribute and `requestApplyInsets` have no test
  (`WindowInsetsTest` covers the setter), and AppCompat's subdecor padding was never seen in an
  apps-suite APK (nav-9, PreM4-M4a-16): an app-code case that inflates `android:fitsSystemWindows`,
  one that calls `requestApplyInsets`, and a flower_finder marker for the padding.
- `ViewConfiguration`'s scaled values are dp, and every touch test runs at 160 dpi
  (PreM4-M4a-18): an app-code test of `getScaledTouchSlop() == round(8 * density)` run once with
  `-d 480`.
- `View.atlDraw` clears the canvas after the draw so a kept Canvas draws nothing (M5a-4): a
  app-code test that keeps the Canvas, draws on it after the pass and after a second draw, under
  `MALLOC_PERTURB_`.
- The text-measure cache's hit count (`text measures N cached M`) is read by no check, and a key
  that loses a field fails nothing (M6b1-7): `input:lists` requires cached above 0 after the
  scroll; an app-code test of two TextViews that differ only in runs or max lines.
- The release library must hold no test line (M6b3a-14): a release-build step that greps the built
  library for the known test-line prefixes (`DEV_MARKERS` reads three names of the test hooks only).
- The drop-down's registry entry has no gtk run (M6b3b-4): a step that opens the drop-down through
  the agent.
- adjustPan's offset applying to touch (M6b3c-9: the `keyboard` scenarios send `insets` and `dump` only:
  a `touch` at the field's panned y), and `getWindowVisibleDisplayFrame` leaving out the bars
  (M6b3c-10: log the rect after the 20-number `insets`; the `keyboard` scenarios read the keyboard half).
- Two `-l` groups of one headless run, and the refusal of a package that already runs
  (`ATLInstaller`, `already runs in this process`) have no script (MA2-3): `-l A a.apk -l B b.apk`
  waiting for both apps' markers and exit 0 after the last one, and the same APK twice expecting
  exit 1.
- gtk's portal path for night (`settings_changed_cb`, `display.c`) is driven by nothing; the gtk
  app-code run sets night through `ATLTestHooks.setNight` (M6b3c-13).
- A translated frame on gtk is read by nothing (A5a), and GTK's own placement of a popup neither
  (smoke-c-r2-8).
- gtk's hover exit after a delivery (A5b: code-path proof only, no feed makes GTK's pointer motion)
  and GtkScrolledWindow's own pan against a child's refusal (never read or run).
- gtk's keypad Enter reaching Java as 160 (M6a-9): the app-ui suite's `input` rows can feed
  `GDK_KEY_KP_Enter` (`gdkkey`).
- A `touch` line before headless's first shown layout is dropped (A5b): the scripts sync with a
  `dump` first.
- State: open; found 2026-11-21 (overhaul A5b round 1, stage rows M0-4, nav-9, PreM4-M4a-16,
  PreM4-M4a-18, M5a-4, M6b1-7, M6b3a-14, M6b3b-4, M6b3c-9, M6b3c-10, M6b3c-13, MA2-3);
  2026-11-21 (A8): gtk's ACTION_OUTSIDE runs in `input-gtk`; the gtk dump's gaps.

### ATL-164

**Window behaviour no test shows.** Claims of :=atl-port::M2=: to :=atl-port::M6b3c=: whose checks need the phone or two running
apps, or that no suite reads; each is a line to turn into a check when a stage next touches it.
- Phone: the Cancel action of a cancelable list and its absence from an alert that isn't cancelable (the agent
  lists neither; `dialog.m` `build`); light mode of the menu, the toast capsule and the panels, a text toast over a plain alert,
  VoiceOver on the menu and on the toast's announcement, Dynamic Type and a long list (M6b3a-1, M6b3b-6);
  a panel's field panning, popups and drop-downs following their anchor in a panned or resized window,
  a popup's own soft input mode (M6b3a-4, M6b3b-3, M6b3c-1, M6b3c-5, M6b3c-6); non-sticky immersive that
  never clears (M6b3c-4, nav-5); `OnSystemUiVisibilityChangeListener` from the controller paths
  (M6b3c-8); pre-iOS-26 panel look (M6b3a-12).
- gtk: a click outside a plain alert and the alert's close request (M2-6, :=bug-tracker::ATL-162=:), the host refusing the
  move to the back (M2-3), custom-content dialogs driven through the agent (M6b2-3).
- Checks to add: a targetSdk 19 fixture's
  `window: frame none` and the light status bar flag (M3-6), layout XML attributes of the View
  constructor (PreM4-M4a-6), `check` and `switch` control sizes in `controls:main` (M4b-8), flower_finder's
  list scrolled by `dbg ui drag` (M6b1-2),
  a focusable popup closed by an outside tap and a `ListPopupWindow` case (M6b3b-11), the drop-down not
  taking keys (M6b3b-12), `SystemUiTest` cases for `setDecorFitsSystemWindows(false)`,
  `FLAG_LAYOUT_NO_LIMITS`, cutout mode ALWAYS and show after hide (M6b3c-11, nav-8), the AOSP rows of
  `AlertDialog` against its Cursor and `ListAdapter` lists (M6b3a-8), a worker thread's `setProgress`
  (M6b3a-10), a thread in the root ThreadGroup (MA2-4).
- Pending lines with no owner until now: AppCompat and Material dialogs draw Android's own layouts
  (M6b3a-2); `setIcon`, `setIconAttribute` and ProgressDialog's secondary progress and number formats
  are ignored (M6b3a-9); `dbg ui activate` still reaches Android views under an open menu, which a
  finger's touch closes (M6b3b-7).
- Code-path proof only (overhaul A7, A8): a toast's frame on uikit and gtk, uikit's autorelease pools,
  `ATLDialog`'s actions after a free, gtk's panel colours, gtk's one placement per allocation.
- No test of Gravity FILL_HORIZONTAL on a dialog (M6b2-7); nothing compares a ProgressDialog's chrome on
  iOS or reads a panel row's check mark (M6b3a-6).

### ATL-166

**uikit: present only the topmost plain alert.** UIKit stacks `UIAlertController`s in the order they
present, so `dialog.m` puts an alert under another by taking the upper one down and presenting it
again (`uppers_of`, the lift in `present`, `take_down`), which blinks. On the phone (2026-11-21,
dialogs APK `AlertsActivity`): "Show second" shows Second, First flashes on top for a moment, then
goes under it. "Later" (First rebuilt at 1.5 s and dismissed at 6 s, under Second) blinks Second
twice. The order is right in each case. Plan, chosen over drawing every alert ourselves (that would
mean rebuilding UIAlertController's accessibility, Dynamic Type, keys, iPad popover and system look):
- A plain alert with any window above it in the registry, another plain alert included, waits
  dismissed, as `covered` does for windows with a view. It presents again when the windows above
  it go.
- The stacking code goes. A lower alert's rebuild or close changes only the model, and a tap
  presents only the new top.
- Content dialogs and panels are views in the overlay, already in z-order: unchanged. gtk's plain
  alerts (separate windows, :=bug-tracker::ATL-162=:) can take the same rule.
- Against it: on Android the lower alert stays shown under the upper one, as it does here today (`dialogs:stacked-ios`), and hiding it is
  what :=bug-tracker::ATL-531=: calls a fault. The user decides before it is carried out.
- Where: `dine-atl/src/backends/ui/uikit/dialog.m`, `view.m` (`records_roots_changed`).

### ATL-170

**Shared user ids aren't built.** Each package gets its own uid at install (`ATLInstaller.commit`;
the registry's `uid` column is UNIQUE) whatever its `android:sharedUserId`; `PackageInfo.sharedUserId`
reports the manifest's value (upstream's parser), `getPackagesForUid` lists one package and
`getUidForSharedUser` returns 1000. Android gives the packages that share the id, with one signer, one
uid. Recorded in `notes/decisions.md`.
- Where: `dine-atl/src/api-impl/android/atl/ATLInstaller.java`, `ATLRegistry.java` (schema,
  `rowsForUid`), `src/api-impl/android/content/pm/PackageManager.java`.

### ATL-173

**No run drives the gtk-only paths :=multi-app::MA2a=: moved to the app's handle or Context:** D-Bus actions
(`src/main-executable/actions.c`), `intent_deserialize` (`src/backends/host/gtk/intents.c`), UnifiedPush's D-Bus connector
(`src/backends/system/desktop-linux/push.c`, exported from `ATLPush.export`; driven by hand with
`gdbus call` once in :=M7c::T4=:, no row). A check: one D-Bus action on the gtk build, as an app-ui
suite row on gtk (hidden display). Notifications and MPRIS have theirs since
:=ATL-clean-18-12-26::C10=:: `background:notifications`.
- Where: as named; `dine-atl/tests/app-ui/`.

### ATL-175

**The `native` slot.** `notes/atl-port.md` names it in the slot and build tables; `meson_options.txt`
has no option for it and `src/slots/` no header. libandroid and the bionic pieces, `native_window.c`
with them, build only for the desktop build.
- Wanted: the meson option, the `bionic` and `none` backends, the move of `native_window.h` into
  the slot.
- State: open; found 2026-11-14 (overhaul stage claims M0-2). :=general-todo::DINE-12=: covers iOS substitutes for an
  APK's own `.so` files only.

### ATL-176

**Measure typing lag under `-Xint`.** :=atl-port::M4c=: left it unmeasured: each edit of a field runs Java's
filters, watchers and a snapshot back to the toolkit. Wanted: the time on the phone from an inserted
character to the `text after` line and to the field showing Java's text, in a plain and in a
filtered field of the text APK's TextActivity, for one character and for a held key.
- State: open; found 2026-11-22 (overhaul stage row M4c-12). Owner: none.
- Where: `dine-atl/src/backends/ui/uikit/view.m` (the field's edit path),
  `src/api-impl/android/widget/EditText.java`.

### ATL-179

**api-impl's signatures differ from AOSP's where only compiling against it shows it** (overhaul A6
and A7): `View.onDraw` is public (AOSP: protected), so a test activity compiled against `hax.jar`
must override it as public; wanted: a compare of api-impl's public and protected API against
`current-10.txt` for the classes we touched.

### ATL-184

**Wake locks: a platform feature with no `notes/platform-features.md` item.**
`PowerManager.WakeLock` keeps a held flag in Java and calls no OS. Gravity Defied takes one for a
level download (`DownloadFile$AsyncDownloadTask.onPreExecute`, reached from
`LevelMenuElement.handleAction` through `LevelsManager.downloadLevel`; a static chain, not run,
since the download list sits behind the connectivity item's stop). flower_finder's AppCompat calls
`PowerManager.isPowerSaveMode` only in night mode AUTO_BATTERY, which the app doesn't set. What a
wake lock maps to on iOS (the idle timer, background time in `notes/background-tasks.md`) is open,
and with it the slot: the host's idle timer or the `system` slot's background time, not `device`;
the item would join :=atl-port::M7=: or :=atl-port::M8f=:.
- Found 2026-11-26 (:=atl-port::M6c=:). Repro: `dexdump -d org.happysanta.gd_29.apk | grep -n 'PowerManager'`.
- Where: `dine-atl/src/api-impl/android/os/PowerManager.java`.

### ATL-185

**Most `Build` fields read "unknown".** `SystemProperties` sets only `ro.build.version.sdk`,
`ro.build.version.codename`, `ro.product.brand`, `ro.build.tags`, `ro.build.type` and the ABIs, so
`Build.MODEL`, `DEVICE`, `PRODUCT`, `BOARD`, `HARDWARE`, `ID`, `DISPLAY`, `SERIAL` and
`VERSION.INCREMENTAL` get `Build`'s "unknown" default (`VERSION.RELEASE` is derived from `SDK_INT`),
and `MANUFACTURER` is hardcoded "HTC". Which device the layer claims to be, per backend, is
unchosen.
- Found 2026-11-26 (:=atl-port::M6c=:: ATL's startup reads them before any app code, `Grabbing String prop
  ro.product.model, default unknown`; code-checked).
- Where: `dine-atl/src/api-impl/android/os/SystemProperties.java`, `src/api-impl/android/os/Build.java`.

### ATL-193

**iOS's uncalibrated sensors.** `TYPE_ACCELEROMETER_UNCALIBRATED`, `TYPE_GYROSCOPE_UNCALIBRATED`
and `TYPE_MAGNETIC_FIELD_UNCALIBRATED` are absent from the `ios` device backend's list. CoreMotion's
raw streams (`startGyroUpdates`, `startMagnetometerUpdates`, the accelerometer's) need no usage
prompt (:=atl-port::M7a=:'s plan); Android's values 3-5 carry the bias the calibrated sensor removed.
- Found 2026-11-30 (:=M7a::T3=:; the plan left them out of the iPhone set).
- Where: `dine-atl/src/backends/device/ios/sensors.m`.

### ATL-194

**iOS's proximity sensor.** `TYPE_PROXIMITY` is absent on iOS: `UIDevice.proximityMonitoringEnabled`
blanks the screen while something is near, which an Android app reading the sensor doesn't expect.
- Found 2026-11-30 (:=M7a::T3=:).
- Where: `dine-atl/src/backends/device/ios/sensors.m`.

### ATL-195

**No `android.hardware.HardwareBuffer`.** ATL has no `HardwareBuffer` class, so
`SensorManager.createDirectChannel(HardwareBuffer)` is left out of the AOSP port (a device with
no direct channels would throw `UncheckedIOException` from it, as the `MemoryFile` one does).
- Found 2026-11-30 (:=M7a::T3=:).
- Where: `dine-atl/src/api-impl/android/hardware/SensorManager.java`.

### ATL-196

**`Display.getRotation` answers `ROTATION_0`.** No backend reports the display's rotation, so
`LegacySensorManager`, which reads it at each event in place of `IWindowManager.watchRotation`,
never remaps the deprecated `SensorListener`'s values, and apps that turn sensor axes by the
display's rotation (`remapCoordinateSystem` after `getRotation`) keep the natural orientation's.
The deprecated `getOrientation` returns `getRotation`, as AOSP's, so it answers `ROTATION_0` too.
- Found 2026-11-30 (:=M7a::T3=:; code-checked, `dine-atl/src/api-impl/android/view/Display.java`).
- Where: `Display.java`; `dine-atl/src/api-impl/android/hardware/LegacySensorManager.java`.

### ATL-197

**The vibrator's policies ATL has no input for.** AOSP's VibratorService also ignores a
vibration from an app in the background (its process state), mutes all but ringtones, alarms and
accessibility in battery saver, plays a ringtone's only as the ringer mode says
(`shouldVibrateForRingtone`), checks the `OP_VIBRATE` app op, and scales by the user's intensity
settings. ATL's port (`SystemVibrator`, `src/shared/vibrator_service.c`) has none of them: no
process states, battery saver, ringer mode, app ops or intensity settings exist yet.
- Found 2026-11-30 (:=M7a::T4=:; read at android-security-10.0.0_r75).
- Where: `dine-atl/src/api-impl/android/os/SystemVibrator.java`.

### ATL-198

**Signature permissions aren't granted.** AOSP grants a signature permission to a package
signed with the certificate of the package that declares it, the declaring package itself
included (an app's own `C2D_MESSAGE`, for one). `PackageManager.checkPermission` grants AOSP's
normal permissions only; the signature ones it denies but for `DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION`
and c2dm's `SEND`.
- Found 2026-11-30 (:=M7a::T4=: review; code-checked).
- Where: `dine-atl/src/api-impl/android/content/pm/PackageManager.java`.

### ATL-200

**`ConnectivityManager`'s surface beyond callbacks and network info.** :=atl-port::M7a=:'s AOSP port leaves out
`PendingIntent` requests and listens (`requestNetwork`, `registerNetworkCallback`,
`releaseNetworkRequest`, `unregisterNetworkCallback(PendingIntent)`), process binding
(`bindProcessToNetwork`, `getBoundNetworkForProcess`, `setProcessDefaultNetwork`),
`createSocketKeepalive`, the network activity listeners (`isDefaultNetworkActive`,
`addDefaultNetworkActiveListener`), `getMultipathPreference`, `reportNetworkConnectivity`,
`requestBandwidthUpdate`, `getConnectionOwnerUid` and the requests' legacy types
(`inferLegacyTypeForNetworkCapabilities`); `Network`'s sockets, DNS and URL connections
(`bindSocket`, `getSocketFactory`, `getAllByName`, `openConnection`); `LinkProperties`' addresses,
routes and HTTP proxy (`ProxyInfo` is an empty package-private class, `getDefaultProxy` answers
null). No APK in `third_party/` calls them (dexdump).
- Found 2026-11-30 (:=M7a::T5=:).
- Where: `dine-atl/src/api-impl/android/net/`.

### ATL-201

**Connectivity's per-app policy.** AOSP blocks the traffic of an app in the background on a
metered network while data saver is on, unless the user exempts it: `onBlockedStatusChanged`, a
`BLOCKED` `NetworkInfo`, a null `getActiveNetwork`. ATL keeps no process state for networking, so
`blocked` is always false. And ConnectivityService sends `CONNECTIVITY_ACTION` to the manifest
receivers of apps that target API 23 or lower (`setMaxManifestReceiverApiLevel(M)`); ATL sends it
to registered receivers only.
- Found 2026-11-30 (:=M7a::T5=:; read at android-security-10.0.0_r75).
- Where: `dine-atl/src/api-impl/android/net/ConnectivityManager.java`.

### ATL-202

**Android's network takeover.** The device slot reports one network: each new id is the old
network's disconnect, so every callback hears onLost(old), then onAvailable(new), and
`CONNECTIVITY_ACTION` says DISCONNECTED then CONNECTED. AOSP does that only when the old network
disconnects; when a better one takes over while the old stays up (Wi-Fi joining while on
cellular), default requests get onAvailable(new) only and the old network lingers for its listens.
The slot would need a `struct device_network` field saying whether the old network went away, which
the ios backend fills from its path's interfaces.
- Found 2026-11-30 (:=M7a::T5=: review; the user chose the one-network model for :=atl-port::M7a=:).
- Where: `dine-atl/src/slots/device.h`, `dine-atl/src/backends/device/ios/connectivity.m`,
  `ConnectivityManager.java` `rematchRequests`.

### ATL-205

**`none` logs each call once per process, not once per app.** `device: none <feature> <call>` is
printed at the first call in the process; when several apps share one VM (the one-process
mode: iOS, the headless-one build), a later app's first call of the same feature prints
nothing, so a triage of that app doesn't see what it asked for.
- Found 2026-11-30 (:=M7a::T7=:; the base item's rule, :=platform-features::1=:).
- Where: `dine-atl/src/backends/none_log.c` `none_log_once`; its callers in
  `dine-atl/src/backends/device/none/` and `dine-atl/src/backends/system/none/`.

### ATL-207

**Device checks nobody ran.** What :=atl-port::M7a=:'s suites and its phone round left unchecked:
- On the iPhone: the gyroscope's x and y signs (only z was turned); CoreMotion's clock across a
  phone sleep (stamps read on `CLOCK_UPTIME_RAW`, which a sleep stops); Low Data Mode reaching
  `getRestrictBackgroundStatus` as 3 (`RESTRICT_BACKGROUND_STATUS_ENABLED`); Core Haptics' restart
  at the next `on` after its stopped or reset handler (no log showed one) and its longest
  continuous event (the vibrator service plays an `on` of over 30 s in pieces).
- `desktop-linux`, on a machine that has the hardware: an IIO accelerometer (the gtk
  `accelerometer` apps row should then pass), a feedbackd vibra device, a network change, and
  whether NetworkManager's or the portal's `GNetworkMonitor` emits at start.
- Tests: nothing fails when `ConnectivityManager.appEnded` (quits the app's `ConnectivityThread`,
  drops its requests) or `releaseNetworkRequest` does nothing (both seen working with temporary logs, 2026-12-25); no test covers the backends' network
  id rules.
- Found 2026-11-30 (:=M7a::T3=: to :=M7a::T6=:, their result files' unverified lists).
- Where: `dine-atl/src/backends/device/`;
  `dine-atl/src/api-impl/android/net/ConnectivityManager.java`.

### ATL-215

**Picked files' grants across a relaunch.** A `content://atl.picked` grant, persisted or not, lasts
for its app's life; AOSP keeps a persisted one across restarts. On iOS that needs a
security-scoped bookmark per grant, stored with the app's data, and an answer for a stale one.
- Where: `dine-atl/src/api-impl/android/atl/ATLPickedFiles.java`,
  `src/shared/picked_files.c`, `src/backends/shell/ios/pick.m`.

### ATL-216

**Host sheets in AOSP's activity order.** AOSP's DocumentsUI and chooser are activities: the
caller pauses, gets its result, then resumes. ATL's host sheets and pickers leave the caller
resumed and post the result to it, a smaller lifecycle risk; revisit when an app needs the order.
The runtime permission question (:=atl-port::M7c=:) is the same: an AlertDialog over the asking activity, which
stays resumed, where AOSP's GrantPermissionsActivity pauses it.
- Where: `dine-atl/src/api-impl/android/atl/ATLShell.java` (`pick`),
  `src/api-impl/android/atl/ATLPermissions.java` (`request`).

### ATL-222

**One helper for the services' ended apps.** The clipboard service, the sensor service and the
picked files each keep their own list of ended apps, so a grant, a watch or a queue made after an
app's end is dropped at once.
- Where: `dine-atl/src/shared/clipboard_service.c`, `sensor_service.c`, `picked_files.c`.

### ATL-223

**URI grants between apps.** An app that hands a `content://atl.picked` URI to another with
`FLAG_GRANT_READ_URI_PERMISSION` gives it nothing: grants belong to one app, so the other gets
`SecurityException`.
- Owner: multi-app :=multi-app::MA7=: (calls between apps).
- Where: `dine-atl/src/shared/picked_files.c`, `src/api-impl/android/atl/ATLPickedFiles.java`.

### ATL-228

**Shell and system checks nobody ran.** What :=atl-port::M7b=:'s suites and its by-hand rounds left unchecked:
- On the iPhone: the UTF-16 text read of another app's copy; whether `changeCount` on UIKit's
  thread at Dine's return can block while an Android thread waits in a read for the paste prompt;
  a `system: by-hand listener 7` with no copy step before it (after a visit to Settings); the share
  sheet's popover on an iPad and a second share while a sheet is up; the right-edge Back with a
  sheet up (a synthesized drag cancelled at 0 pt; a finger's routing unknown); the
  the re-read of stored package rows (no `parsed <pkg> again for parse version 2` line showed);
  the share sheet's AirDrop, Messages, Mail, Print and New Quick Note, which no one tapped.
- gtk: a clipboard read while Dine's window is unfocused; the repair of another client's HTML to
  valid UTF-8; a composed mail through the Email portal (on this machine the portal starts Firefox
  with no display).
- Tests: nothing fails when `ATLShell.appEnded` (an app ending while a pick waits) does nothing;
  only an instrumentation run's end calls it (:=bug-tracker::ATL-229=:).
- Found 2026-12-06 (:=M7b::T2=: to :=M7b::T9=:, their result files' unverified lists).
- Where: `dine-atl/src/backends/system/`, `src/backends/shell/`,
  `src/api-impl/android/atl/ATLShell.java`.

### ATL-232

**RSA and EC keys, certificate entries and DESede in the keystore.** The `AndroidKeyStore` provider
registers `KeyGenerator` for AES and HmacSHA1..512 only: no `KeyPairGenerator`, `Signature` or RSA
cipher; `setCertificateEntry` throws `KeyStoreException` and `getCertificate` answers null; an
imported key other than AES or HMAC throws (DESede, which AOSP's keystore takes).
- Where: `dine-atl/src/api-impl/android/security/keystore/AndroidKeyStoreProvider.java`,
  `AndroidKeyStoreSpi.java`; the slot stores any bytes (`src/slots/system.h`).

### ATL-233

**`KeyInfo` and `SecretKeyFactory` for keystore keys.** An app can't read a keystore key's
properties (`SecretKeyFactory.getInstance(alg, "AndroidKeyStore").getKeySpec(key, KeyInfo.class)`):
neither class is there.
- Where: `dine-atl/src/api-impl/android/security/keystore/`.

### ATL-234

**A keystore key's spec isn't enforced.** Randomized encryption, purposes, block modes, paddings,
digests and the validity dates of a `KeyGenParameterSpec` or `KeyProtection` are accepted and not
checked at use, and a key object whose alias was deleted keeps working (it holds its bytes). AOSP
10's keystore refuses each.
- Where: `dine-atl/src/api-impl/android/security/keystore/AndroidKeyStoreCipherSpiBase.java`,
  `AndroidKeyStoreHmacSpi.java`.
- Found 2026-12-08 (:=M7c::T3=:).

### ATL-235

**User authentication: whatever the phone offers (Face ID, Touch ID, or the passcode alone).**
Today a keystore spec's user-authentication flags are accepted and not enforced (:=M7c::T3=:), and
there is no BiometricPrompt (API 29's `setDeviceCredentialAllowed` included), no working
FingerprintManager (`isHardwareDetected` answers false) and no KeyguardManager device-credential
confirm (`isDeviceSecure` answers false). The iOS shape: LocalAuthentication's `LAContext` with
`LAPolicyDeviceOwnerAuthentication` (`biometryType` says what the phone has), the Keychain's
`kSecAccessControlUserPresence`, and the `NSFaceIDUsageDescription` Info.plist key (through the
Info.plist fragment, `apps/Dine/Resources/Info.plist`).
- Where: `dine-atl/src/api-impl/android/security/keystore/`,
  `src/api-impl/android/hardware/fingerprint/FingerprintManager.java`,
  `src/api-impl/android/app/KeyguardManager.java`; the `system` slot's keystore.

### ATL-238

**AOSP's LocationFudger for coarse-only apps.** An app with ACCESS_COARSE_LOCATION alone gets
the host's fixes as they come, where AOSP passes them through its `LocationFudger`;
`getLastKnownLocation` gives it the live last fix (AOSP: the last of its coarse interval), and
`fused` can give it a `gps` fix. iOS's Precise switch off already makes every fix coarse.
- Where: `dine-atl/src/api-impl/android/location/LocationManager.java`.
- Found 2026-12-08 (:=atl-port::M7c=: plan decision 9, :=M7c::T8=:).

### ATL-239

**Background location.** `ACCESS_BACKGROUND_LOCATION` is denied and never asked (a dangerous
permission `ATLPermissions` doesn't handle), and AOSP's background throttle of location
requests isn't there.
- Owner: :=atl-port::M8f=: (background work, `notes/platform-features.md`).
- Where: `dine-atl/src/api-impl/android/atl/ATLPermissions.java`, `location/LocationManager.java`.

### ATL-240

**Running apps aren't ended when a permission is revoked.** A revoke in iOS Settings reads DENIED
at the next check and location delivery stops; Android 10 kills the app's process instead. On the
phone iOS restarted Dine when Motion went off, which ends every app with it; Location set to Never
didn't (:=M7c::T10=:).
- Where: `dine-atl/src/api-impl/android/atl/ATLPermissions.java`.

### ATL-241

**PendingIntent location requests and proximity alerts.** `LocationManager` has none of the
`PendingIntent` variants of `requestLocationUpdates`, `requestSingleUpdate` and
`removeUpdates`, nor `addProximityAlert`: an app that calls one gets `NoSuchMethodError`.
- Where: `dine-atl/src/api-impl/android/location/LocationManager.java`.

### ATL-243

**The rest of LocationManager.** `sendExtraCommand` answers true and does nothing; test providers
(`addTestProvider`, `setTestProvider*`), NMEA listeners, geofences and GNSS measurements and
navigation messages are absent.
- Where: `dine-atl/src/api-impl/android/location/LocationManager.java`.

### ATL-248

**Significant motion on the iPhone.** `TYPE_SIGNIFICANT_MOTION` is not in the iPhone's sensor list:
no iOS source was chosen for it (:=atl-port::M7c=: plan decision 18).
- Where: `dine-atl/src/backends/device/ios/sensors.m`.

### ATL-252

**WallpaperManager has `setBitmap(Bitmap)` only.** No `setStream`, `setResource`, `clear`, the
`which` and crop overloads, `getDrawable` or the other getters; an app that calls one gets
`NoSuchMethodError`.
- Where: `dine-atl/src/api-impl/android/app/WallpaperManager.java`.

### ATL-253

**Push for a package with no running app is dropped.** A UnifiedPush endpoint or message for a
package none of whose apps runs is dropped; Android starts the app's process to deliver it. On
iOS there is no distributor (`src/backends/system/ios/push.c`).
- Where: `dine-atl/src/shared/push_service.c`.

### ATL-255

**:=atl-port::M7c=: checks nobody ran.** What :=atl-port::M7c=:'s suites and by-hand rounds left unchecked:
- On the iPhone:
  - that a sensor start (with no "activity recognition" request before it) shows iOS's Motion
    prompt: the by-hand round got the prompt from the CMPedometer query of the host request first;
  - a host wait ended by Dine entering the background under iOS's prompt (the user answered it);
  - the order of `access.m`'s and `location.m`'s authorization callbacks (two managers), so a
    location drain may read the old host access;
  - which alert iOS showed with Location Services off (see
    :=bug-tracker::ATL-245=:); whether the MOTION query can answer with the status
    still undetermined;
  - a real CoreMotion batch of over 40 steps through the fixed queue (the walk's largest was 18; an
    injected one was checked);
  - Keychain items after a reinstall, a re-sign or a reboot; `pymobiledevice3 developer dvt
    simulate-location`;
  - in a release build: the "Reset app permissions" item opened, and a release install after the
    step sensor fixes (only `DINE_RELEASE=1 tools/dine ios build-atl` ran after them);
  - that the iOS location gate's breakpoint check would fail on a broken gate (no positive
    control: a run with the gate removed would have risked a prompt);
  - the step detector's background rule: a walk with Dine in the background, then "detected"
    without a jump (the by-hand walk kept Dine in the foreground);
  - after a host wait ended by the background, that a new request's MOTION query completes on its
    own;
  - the file picker's language since `CFBundleAllowMixedLocalizations` (only the share sheet was
    rechecked).
- gtk:
  - `system_push_register` with a real distributor (KDE's; none installed here); a package's later
    app taking its deliveries after `push_service_app_end`; an app ending while a delivery waits;
  - the wallpaper through the real portal (it would set the machine's wallpaper);
  - the location portal's switch coming back after a NotAllowed: at a start after every provider
    stopped, or at one that changes the session (a start that keeps the session doesn't ask
    again); whether the portal lets a host app (not
    Flatpak) in without a dialog.
- Tests: no test reads the Java `released()` path of a location request at its app's end.
- xtool's precedence for a key in both Info.plists (no overlap: the fragment adds keys xtool
  doesn't write).
- Found 2026-12-09 (:=M7c::T1=: to :=M7c::T10=:, their result files' unverified lists).
- Where: `dine-atl/src/backends/device/`, `src/backends/system/`, `src/shared/`,
  `src/api-impl/android/atl/ATLPermissions.java`.

### ATL-265

**Whether GmsCore declares the `fake-signature` meta-data.** Signature spoofing reads
`FAKE_PACKAGE_SIGNATURE` plus the `<application>` meta-data `fake-signature` (hex), in place of the
GMS package-name list (:=multi-app::MA1=:); whether current GmsCore declares that meta-data is
unchecked.
- Owner: :=multi-app::MA9=: (microG).
- Found 2026-11-02 (:=multi-app::MA1=:).

### ATL-273

**An app's native code never sees the step sensors.** `ASensorManager` leaves out every sensor for which
`sensor_service_permission` names a permission. AOSP leaves it out only for an app without the
permission; here that check lives in Java (`SystemSensorManager`). No machine shows the difference today:
the desktop backend, the only one with libandroid, has no such sensor.
- Found 2026-12-17.
- Where: `dine-atl/src/libandroid/sensor.c`, `src/shared/sensor_service.c`.

### ATL-274

**External storage is the internal one.** `getExternalFilesDir(type)`, `getExternalCacheDir`, their
plural forms and `getExternalMediaDirs` answer the app's own files and cache dirs and ignore the type.
- Found 2026-12-20 (:=ATL-clean-18-12-26::C3=:). Shared storage itself is :=general-todo::ATL-103=:.
- Where: `dine-atl/src/api-impl/android/content/Context.java`.

### ATL-275

**The OBB and no-backup dirs are not at AOSP's paths.** `getObbDir` answers
`<data dir>/Android/obb/<package>`, on external storage in AOSP, and `getNoBackupFilesDir`
`<data dir>/no_backup/<package>`; both answer null when the dir can't be made.
- Found 2026-12-20 (:=ATL-clean-18-12-26::C3=:).
- Where: `dine-atl/src/api-impl/android/content/Context.java`.

### ATL-276

**Context's wallpaper calls know no wallpaper.** `getWallpaper` and `peekWallpaper` answer null, the
desired size is 0 and `clearWallpaper` does nothing. `setWallpaper` goes to `WallpaperManager`.
- Found 2026-12-20 (:=ATL-clean-18-12-26::C3=:).
- Where: `dine-atl/src/api-impl/android/content/Context.java`.

### ATL-277

**`startActivity` ignores its options Bundle, and `startInstrumentation` answers false.** Only the test
runner starts an instrumentation.
- Found 2026-12-20 (:=ATL-clean-18-12-26::C3=:).
- Where: `dine-atl/src/api-impl/android/content/Context.java`,
  `dine-atl/src/api-impl/android/app/ContextImpl.java`.

### ATL-278

**Broadcasts ignore the receiver's permission and its `Handler`.** A receiver runs at once on the
sender's thread, with the sender's context.
- Found 2026-12-20 (:=ATL-clean-18-12-26::C3=:). The thread is :=bug-tracker::ATL-36=:.
- Where: `dine-atl/src/api-impl/android/content/Context.java`,
  `dine-atl/src/api-impl/android/atl/ATLLoadedApp.java` `receiveBroadcast`.

### ATL-279

**`sendOrderedBroadcast` delivers nothing.** `BroadcastReceiver` has the result API now; its methods only log for a broadcast that isn't ordered.
- Found 2026-12-20 (:=ATL-clean-18-12-26::C3=:).
- Where: `dine-atl/src/api-impl/android/content/Context.java`.


### ATL-280

**No broadcast sticks.** `sendStickyBroadcast` sends a plain one, `removeStickyBroadcast` does nothing and
`registerReceiver` answers null. What an app loses by it: :=bug-tracker::ATL-199=:.
- Found 2026-12-20 (:=ATL-clean-18-12-26::C3=:).
- Where: `dine-atl/src/api-impl/android/content/Context.java`.

### ATL-281

**`unbindService` does nothing**: no `onUnbind`, and a service that is only bound is never destroyed.
- `ContextTest#testAnUnbindEndsTheServiceAndLetsTheConnectionGo` is an expected failure: on Android `onUnbind`, then `onDestroy`, both posted.
- Found 2026-12-20 (:=ATL-clean-18-12-26::C3=:).
- Where: `dine-atl/src/api-impl/android/content/Context.java`.
- A service bound only for a job (`JobServiceEngine`, androidx's `JobIntentService`) gets no `onDestroy` after it either (read 2026-12-25).

### ATL-282

**`checkPermission(permission, pid, uid)` answers for the calling package, whatever pid and uid it is
given.**
- Found 2026-12-20 (:=ATL-clean-18-12-26::C3=:).
- Where: `dine-atl/src/api-impl/android/content/Context.java`.

### ATL-283

**No URI grants are kept.** `grantUriPermission` and `revokeUriPermission` have no effect, and
`checkUriPermission` grants only the app's own uid.
- Found 2026-12-20 (:=ATL-clean-18-12-26::C3=:).
- Where: `dine-atl/src/api-impl/android/content/Context.java`.

### ATL-284

**Package contexts differ from AOSP's.** Without `CONTEXT_INCLUDE_CODE` the class loader is null; the
app's own package answers the same context, its flags unused; the `android` package's context has no
application context.
- Found 2026-12-20 (:=ATL-clean-18-12-26::C3=:).
- Where: `dine-atl/src/api-impl/android/app/ContextImpl.java`.

### ATL-285

**`getSystemService` makes a new manager on each call** for every service but the per-app ones and
`window`, `layout_inflater` and `jobscheduler`; AOSP keeps one per context. A service name ATL doesn't
know answers null.
- Found 2026-12-20 (:=ATL-clean-18-12-26::C3=:).
- Where: `dine-atl/src/api-impl/android/app/ContextImpl.java`.

### ATL-286

**`createDisplayContext` ignores the display, and a device-protected context has the same dirs as the
plain one.**
- Found 2026-12-20 (:=ATL-clean-18-12-26::C3=:).
- Where: `dine-atl/src/api-impl/android/app/ContextImpl.java`.

### ATL-287

**`startService` answers null when the host starts the service, and `stopService` runs `onDestroy` on the
caller's thread, even while a client is bound.**
- Found 2026-12-20 (:=ATL-clean-18-12-26::C3=:).
- Where: `dine-atl/src/api-impl/android/app/ContextImpl.java`,
  `dine-atl/src/api-impl/android/atl/ATLLoadedApp.java`.

### ATL-288

**`unregisterReceiver` of a receiver that isn't registered throws nothing**; AOSP throws
`IllegalArgumentException`.
- Found 2026-12-20 (:=ATL-clean-18-12-26::C3=:).
- Where: `dine-atl/src/api-impl/android/content/Context.java`.

### ATL-289

**Contexts start with another theme than AOSP's.** An Application's, a service's and a package's context
start with the application's theme, a configuration context with the theme resource of the context it
came from; AOSP's start with the default theme.
- Found 2026-12-20 (:=ATL-clean-18-12-26::C3=:).
- Where: `dine-atl/src/api-impl/android/app/ContextImpl.java`,
  `dine-atl/src/api-impl/android/atl/ATLLoadedApp.java`.

### ATL-290

**An AssetManager per configuration.** An app's Resources share one, which carries the configuration of
the one updated last, so an override leaks into the app's lookups and back
(:=bug-tracker::ATL-94=: has the symptoms).
- Needs: `Theme.setTo` across AssetManagers, and a change to the contract that an app has one.
- Found 2026-12-20 (:=ATL-clean-18-12-26::C3=:).
- Where: `dine-atl/src/api-impl/android/app/ContextImpl.java`,
  `dine-atl/src/api-impl/android/content/res/AssetManager.java`.

### ATL-291

**A parcelled `PreferenceActivity.Header` loses its Intent.** `Intent` has a `CREATOR` since dine-atl cd90e535, and the header doesn't use it yet.
- Found 2026-12-22 (:=ATL-clean-18-12-26::C10=:).
- Where: `dine-atl/src/api-impl/android/preference/PreferenceActivity.java` (its file header cites this entry).


### ATL-292

**`Animation` draws no frames.** A started animation runs to its end at once on the app's main loop, so
its transformation never reaches a view; an endless one only starts and ends on `cancel()`. A repeat
count of 1000 or more stops there and never ends. `View.startAnimation` calls `setStartTime` too, so such
an animation has this drive next to the view's own clock.
- `AnimationTest#testNothingRunsWithoutAView` is an expected failure: on Android only a view's draw drives one.
- Found 2026-12-20 (:=ATL-clean-18-12-26::C4=:).
- Where: `dine-atl/src/api-impl/android/view/animation/Animation.java`.

### ATL-293

**A `Transition` never runs, so its listeners are never called**: there is no `TransitionManager`.
- Found 2026-12-20 (:=ATL-clean-18-12-26::C4=:).
- Where: `dine-atl/src/api-impl/android/transition/Transition.java`.

### ATL-294

**`CheckedTextView` draws no check mark.** It keeps the checked state and the mark's drawable.
- Found 2026-12-20 (:=ATL-clean-18-12-26::C4=:).
- Where: `dine-atl/src/api-impl/android/widget/CheckedTextView.java`.

### ATL-295

**`Debug`'s memory figures are zero** (native heap, memory info, Binder counts, PSS), and
`waitForDebugger` returns at once.
- Found 2026-12-20 (:=ATL-clean-18-12-26::C4=:).
- Where: `dine-atl/src/api-impl/android/os/Debug.java`.

### ATL-296

**`Icon` is not `Parcelable`** (Bitmap has no parceling), **and the only URI it takes is a file path**: no
content-URI icons.
- Found 2026-12-20 (:=ATL-clean-18-12-26::C4=:).
- Where: `dine-atl/src/api-impl/android/graphics/drawable/Icon.java`.

### ATL-297

**`Geocoder` has no backend.** `isPresent` is false and lookups answer empty lists.
- Found 2026-12-20 (:=ATL-clean-18-12-26::C4=:).
- Where: `dine-atl/src/api-impl/android/location/Geocoder.java`.

### ATL-298

**A `BitmapDrawable` the toolkit shows itself ignores alpha, gravity and tile modes**, and its size isn't
scaled for density.
- Found 2026-12-20 (:=ATL-clean-18-12-26::C4=:).
- Where: `dine-atl/src/api-impl/android/graphics/drawable/BitmapDrawable.java`.

### ATL-299

**`PowerManager`'s state queries answer fixed values**: awake, interactive, no power save. Wake locks are
:=general-todo::ATL-184=:.
- Found 2026-12-20 (:=ATL-clean-18-12-26::C4=:).
- Where: `dine-atl/src/api-impl/android/os/PowerManager.java`.

### ATL-300

**`AssetManager.dumpTheme` dumps nothing** and logs that no theme dump is available: androidfw's C API has
none.
- Found 2026-12-20 (:=ATL-clean-18-12-26::C5=:).
- Where: `dine-atl/src/api-impl/android/content/res/AssetManager.java`.

### ATL-301

**MediaCodec decodes video on gtk only, and there only into a SurfaceView's Surface.** `configure` throws
`IllegalArgumentException` for a video format with any other Surface or none, and `setOutputSurface`
keeps the first. Audio needs no Surface. Headless and iOS list no video decoder.
- Owner: :=atl-port::M9=:.
- Found 2026-12-20 (:=ATL-clean-18-12-26::C5=:).
- Where: `dine-atl/src/api-impl/android/media/MediaCodec.java`,
  `dine-atl/src/api-impl-jni/media/android_media_MediaCodec.c`.

### ATL-304

**`MediaSession.Callback.onMediaButtonEvent` handles no key.** It answers false; AOSP maps the media keys
to `onPlay`, `onPause` and the rest.
- Found 2026-12-20 (:=ATL-clean-18-12-26::C5=:).
- Where: `dine-atl/src/api-impl/android/media/session/MediaSession.java`.

### ATL-305

**`ANativeWindow` has no CPU buffers.** `getFormat`, `lock`, `unlockAndPost` and `setBuffersTransform` answer -1,
`setFrameRate` 0 and `fromSurfaceTexture` NULL. `setBuffersGeometry` fixes the size alone.
- Found 2026-12-20 (:=ATL-clean-18-12-26::C5=:).
- Where: `dine-atl/src/libandroid/native_window.c`.

### ATL-306

**Vulkan on a SurfaceView needs `ATL_DIRECT_EGL`.** Without it `vkCreateAndroidSurfaceKHR` answers
`VK_ERROR_INITIALIZATION_FAILED`. The Vulkan overrides were only built, never run.
- Found 2026-12-20 (:=ATL-clean-18-12-26::C5=:).
- Where: `dine-atl/src/libandroid/native_window.c`.

### ATL-311

**`ContentResolver.requestSync` with a null account or authority logs and syncs nothing.** AOSP syncs
every account of the type, or every authority.
- Found 2026-12-21 (:=ATL-clean-18-12-26::C6=:). The account store exists since :=ATL-clean-18-12-26::C11=:.
- Where: `dine-atl/src/api-impl/android/content/ContentResolver.java`.

### ATL-312

**Automatic and periodic sync are stubs.** `getMasterSyncAutomatically` answers true, `getIsSyncable` 1,
`getSyncAutomatically`, `isSyncActive` and `isSyncPending` false; the setters, `addPeriodicSync` and
`removePeriodicSync` (after AOSP's checks of the extras) and `cancelSync` do nothing.
- Found 2026-12-21 (:=ATL-clean-18-12-26::C6=:).
- Where: `dine-atl/src/api-impl/android/content/ContentResolver.java`.

### ATL-313

**Content observers are never called.** `registerContentObserver` keeps nothing and `notifyChange` does
nothing, in every form.
- Found 2026-12-21 (:=ATL-clean-18-12-26::C6=:).
- Where: `dine-atl/src/api-impl/android/content/ContentResolver.java`.

### ATL-314

**`Parcel.writeString` throws `IllegalArgumentException` for a string over 65534 encoded bytes**: the
stored layout has a 2-byte length. AOSP has no cap.
- Found 2026-12-21 (:=ATL-clean-18-12-26::C6=:).
- Where: `dine-atl/src/api-impl/android/os/Parcel.java`.

### ATL-315

**`LayoutTransition` is a stub**: no animation on a child's adding, removal or move;
`setAnimateParentHierarchy` is accepted and ignored.
- Found 2026-12-21 (:=ATL-clean-18-12-26::C7=:).
- Where: `dine-atl/src/api-impl/android/animation/LayoutTransition.java`.

### ATL-316

**View's TouchDelegate, scroll indicators, PointerIcon and tooltips have no effect**: their setters store
or ignore the value.
- Found 2026-12-21 (:=ATL-clean-18-12-26::C7=:).
- Where: `dine-atl/src/api-impl/android/view/View.java`.

### ATL-320

**No gtk row drives a SeekBar, a Spinner, a WebView or a drag of a ScrollView.** It takes test activities
that show them, and an agent touch that GTK's own gestures see: today's reaches only `input.c`.
- Found 2026-12-21 (:=ATL-clean-18-12-26::C7=:).
- Where: `dine-atl/tests/app-ui/`, `dine-atl/src/backends/ui/gtk/input.c`.

### ATL-321

**The toolkit draws children in the order of the array.** Elevation and `translationZ` order only the
draws on a bitmap's canvas and the touch dispatch.
- Fix: send the index sorted by Z to `native_addView`, and add a child again when its Z changes.
- Found 2026-12-21 (:=ATL-clean-18-12-26::C7=:).
- Where: `dine-atl/src/api-impl/android/view/ViewGroup.java`.

### ATL-322

**Implement the SDK members `View` and `ViewGroup` lack.** AOSP `android-security-10.0.0_r75`'s
`api/current.txt` (the API 29 SDK) has 189 public or protected members of `android.view.View`,
`ViewGroup` and their nested classes that the build lacks; an app that calls one gets
`NoSuchMethodError` or `NoSuchFieldError`. Neither the old build nor :=ATL-clean-18-12-26::C7=:'s
rewrite has them. All are AOSP API, so AOSP's code is the first source for each; whether each body
builds on ATL is unchecked. Hidden AOSP members and those added after API 29 are not listed.
The list and gallery ports of :=ATL-clean-18-12-26::C8=: keep private helpers or leave parts out for lack of
them: `detachViewsFromParent`, `overScrollBy`, nested scrolling, `getSolidColor`, temporary detach.
- `View` (137): `addChildrenForAccessibility`, `addExtraDataToAccessibilityNodeInfo`,
  `addOnUnhandledKeyEventListener`, `autofill` (2), `buildLayer`, `cancelDragAndDrop`,
  `checkInputConnectionProxy`, `createContextMenu`, `dispatchCapturedPointerEvent`,
  `dispatchDisplayHint`, `dispatchDragEvent`, `dispatchFinishTemporaryDetach`,
  `dispatchKeyShortcutEvent`, `dispatchNestedPrePerformAccessibilityAction`,
  `dispatchPointerCaptureChanged`, `dispatchPopulateAccessibilityEvent`,
  `dispatchProvideAutofillStructure`, `dispatchProvideStructure`, `dispatchRestoreInstanceState`,
  `dispatchSaveInstanceState`, `dispatchStartTemporaryDetach`, `dispatchTrackballEvent`,
  `dispatchUnhandledMove`, `dispatchWindowSystemUiVisiblityChanged`, `findViewsWithText`,
  `getAccessibilityTraversalAfter`, `getAnimationMatrix`, `getAttributeResolutionStack`,
  `getAttributeSourceResourceMap`, `getAutofillHints`, `getAutofillType`, `getAutofillValue`,
  `getBottomFadingEdgeStrength`, `getBottomPaddingOffset`, `getClipBounds(Rect)`,
  `getContentCaptureSession`, `getContextMenuInfo`, `getDrawingCacheBackgroundColor`,
  `getDrawingCacheQuality`, `getFilterTouchesWhenObscured`, `getForegroundTintBlendMode`,
  `getHasOverlappingRendering`, `getHorizontalScrollbarThumbDrawable`,
  `getHorizontalScrollbarTrackDrawable`, `getLeftFadingEdgeStrength`, `getLeftPaddingOffset`,
  `getLocationInSurface`, `getMeasuredHeightAndState`, `getOutlineAmbientShadowColor`,
  `getOutlineSpotShadowColor`, `getParentForAccessibility`, `getRevealOnFocusHint`,
  `getRightFadingEdgeStrength`, `getRightPaddingOffset`, `getScrollBarDefaultDelayBeforeFade`,
  `getScrollBarFadeDuration`, `getScrollBarSize`, `getSolidColor`, `getSourceLayoutResId`,
  `getTopFadingEdgeStrength`, `getTopPaddingOffset`, `getUniqueDrawingId`,
  `getVerticalScrollbarThumbDrawable`, `getVerticalScrollbarTrackDrawable`, `getWindowAttachCount`,
  `hasNestedScrollingParent`, `hasPointerCapture`, `isForceDarkAllowed`, `isImportantForAutofill`,
  `isOpaque`, `isPaddingOffsetRequired`, `isPivotSet`, `isSaveEnabled`, `isSaveFromParentEnabled`,
  `isScreenReaderFocusable`, `isSoundEffectsEnabled`, `isTemporarilyDetached`,
  `isVisibleToUserForAutofill`, `keyboardNavigationClusterSearch`, `onCapturedPointerEvent`,
  `onDisplayHint`, `onDragEvent`, `onFinishTemporaryDetach`, `onInitializeAccessibilityEvent`,
  `onKeyShortcut`, `onOverScrolled`, `onPointerCaptureChange`, `onPopulateAccessibilityEvent`,
  `onProvideAutofillStructure`, `onProvideAutofillVirtualStructure`, `onProvideStructure`,
  `onProvideVirtualStructure`, `onResolvePointerIcon`, `onRestoreInstanceState`,
  `onSaveInstanceState`, `onScreenStateChanged`, `onSetAlpha`, `onStartTemporaryDetach`,
  `onTrackballEvent`, `onWindowSystemUiVisibilityChanged`, `overScrollBy`, `releasePointerCapture`,
  `removeOnUnhandledKeyEventListener`, `requestPointerCapture`, `requestUnbufferedDispatch`,
  `resetPivot`, `sendAccessibilityEventUnchecked`, `setAnimationMatrix`, `setAutofillId`,
  `setContentCaptureSession`, `setContextClickable`, `setDrawingCacheBackgroundColor`,
  `setDrawingCacheQuality`, `setFilterTouchesWhenObscured`, `setHorizontalScrollbarThumbDrawable`,
  `setHorizontalScrollbarTrackDrawable`, `setLayerPaint`, `setOnCapturedPointerListener`,
  `setOnContextClickListener`, `setOutlineAmbientShadowColor`, `setOutlineSpotShadowColor`,
  `setRevealOnFocusHint`, `setScrollBarDefaultDelayBeforeFade`, `setScrollBarFadeDuration`,
  `setScrollBarSize`, `setSoundEffectsEnabled`, `setTransitionVisibility`,
  `setVerticalScrollbarThumbDrawable`, `setVerticalScrollbarTrackDrawable`,
  `setWillNotCacheDrawing`, `startDrag`, `startDragAndDrop`, `startNestedScroll`,
  `transformMatrixToLocal`, `updateDragShadow`, `willNotCacheDrawing`.
- `View.AccessibilityDelegate` (9): `addExtraDataToAccessibilityNodeInfo`,
  `dispatchPopulateAccessibilityEvent`, `getAccessibilityNodeProvider`,
  `onInitializeAccessibilityEvent`, `onInitializeAccessibilityNodeInfo`,
  `onPopulateAccessibilityEvent`, `onRequestSendAccessibilityEvent`, `performAccessibilityAction`,
  `sendAccessibilityEventUnchecked`.
- `View.BaseSavedState` (4): `(Parcel)`, `(Parcel, ClassLoader)`, `(Parcelable)`, `CREATOR`.
- `View.OnDragListener` (1): `onDrag`.
- `ViewGroup` (37): `attachLayoutAnimationParameters`, `canAnimate`, `detachAllViewsFromParent`,
  `detachViewsFromParent`, `dispatchFreezeSelfOnly`, `dispatchThawSelfOnly`,
  `gatherTransparentRegion`, `getLayoutAnimation`, `getLayoutAnimationListener`, `getLayoutMode`,
  `getNestedScrollAxes`, `isAlwaysDrawnWithCacheEnabled`, `isAnimationCacheEnabled`,
  `isChildrenDrawnWithCacheEnabled`, `LAYOUT_MODE_CLIP_BOUNDS`,
  `notifySubtreeAccessibilityStateChanged`, `onInterceptHoverEvent`,
  `onNestedPrePerformAccessibilityAction`, `onRequestSendAccessibilityEvent`,
  `PERSISTENT_ANIMATION_CACHE`, `PERSISTENT_NO_CACHE`, `recomputeViewAttributes`, `removeViews`,
  `removeViewsInLayout`, `requestSendAccessibilityEvent`, `requestTransparentRegion`,
  `setChildrenDrawingCacheEnabled`, `setChildrenDrawnWithCacheEnabled`, `setLayoutAnimation`,
  `setLayoutAnimationListener`, `setStaticTransformationsEnabled`, `showContextMenuForChild` (2),
  `startActionModeForChild` (2), `startLayoutAnimation`, `suppressLayout`.
- `ViewGroup.LayoutParams` (1): `layoutAnimationParameters`.
- Found 2026-12-21 (:=ATL-clean-18-12-26::C7=:).
- Where: `dine-atl/src/api-impl/android/view/View.java`, `ViewGroup.java`.

### ATL-323

**`compoundDrawablePadding` leaves no gap.** `getCompoundPadding*` and `getTotalPadding*` count it; the
measured size doesn't and nothing draws it, since the ui slot takes none.
- Found 2026-12-22 (:=ATL-clean-18-12-26::C8=:).
- Where: `dine-atl/src/api-impl/android/widget/TextView.java`, `dine-atl/src/slots/ui.h`
  (`ui_text_set_drawables`).

### ATL-324

**TextView lacks what the text node has no slot for**: a shown `setError` popup
(:=bug-tracker::ATL-261=:), marquee, auto size, cursor visibility, action mode callbacks.
- Found 2026-12-22 (:=ATL-clean-18-12-26::C8=:).
- Where: `dine-atl/src/api-impl/android/widget/TextView.java`.

### ATL-325

**A plain TextView applies no `InputFilter` in `setText`, and doesn't set its transformation as a span.**
- Found 2026-12-22 (:=ATL-clean-18-12-26::C8=:).
- Where: `dine-atl/src/api-impl/android/widget/TextView.java`.

### ATL-326

**Parts left out of the list ports.** `AbsListView` has no fast scroller, edge glow, context menu, saved
state or remote adapters; `Gallery` has no context menu and doesn't fade unselected items.
- Found 2026-12-22 (:=ATL-clean-18-12-26::C8=:).
- Where: `dine-atl/src/api-impl/android/widget/AbsListView.java`, `Gallery.java`.

### ATL-327

**A default style's text appearance doesn't upper-case**, so a `ToggleButton` keeps its text as written;
AOSP's is in capitals. A layout's own `textAllCaps` or `textAppearance` applies. Waits for `Button` to
take its default style too.
- Found 2026-12-22 (:=ATL-clean-18-12-26::C8=:).
- Where: `dine-atl/src/api-impl/android/widget/TextView.java`.

### ATL-329

**Fragments have no enter and exit transitions and no shared elements**: `FragmentTransition` isn't
ported.
- Found 2026-12-22 (:=ATL-clean-18-12-26::C9=:).
- Where: `dine-atl/src/api-impl/android/app/FragmentManager.java`, `BackStackRecord.java`.

### ATL-330

**`TextUtils` parcels a text without its spans** (`ParcelableSpan` has its methods since dine-atl 7888acf0), **and its
`ellipsize` measures by the paint alone.**
- Found 2026-12-22 (:=ATL-clean-18-12-26::C9=:).
- Where: `dine-atl/src/api-impl/android/text/TextUtils.java`.

### ATL-332

**Activity parts that are missing or do nothing**: default key modes, search, the result of an
IntentSender's start (answered as cancelled), managed dialogs over `recreate()`,
`createPendingResult`, the default Up button for a `parentActivityName`.
- Found 2026-12-22 (:=ATL-clean-18-12-26::C9=:).
- Where: `dine-atl/src/api-impl/android/app/Activity.java`.

### ATL-333

**`DialogFragment` and `ListFragment` are missing.** `DialogFragment` needs members `Dialog` lacks
(:=general-todo::ATL-65=: is one).
- Found 2026-12-22 (:=ATL-clean-18-12-26::C9=:).
- Where: `dine-atl/src/api-impl/android/app/`.

### ATL-334

**AudioManager has one host level for all streams.** No mute, volume panel, sound or `VOLUME_CHANGED`
broadcast; the suggested stream is always music; cancelling a volume dialog writes the level back
rounded to the stream's steps.
- Found 2026-12-22 (:=ATL-clean-18-12-26::C10=:).
- Where: `dine-atl/src/api-impl/android/media/AudioManager.java`.

### ATL-335

**AudioManager neither reads nor changes the route, the capture state, the call mode, the audio devices
or the sound effects.** So `getDevices` is empty, an `AudioDeviceCallback` never hears,
`ACTION_AUDIO_BECOMING_NOISY` is never sent when headphones go, and `playSoundEffect` does nothing, nor
does `View.playSoundEffect`, the click sound.
- Found 2026-12-22 (:=ATL-clean-18-12-26::C10=:).
- Where: `dine-atl/src/api-impl/android/media/AudioManager.java`, `android/view/View.java`.

### ATL-336

**NotificationManager keeps no channels, and `getActiveNotifications` is empty.** gtk shows only the title,
text, icon, actions and click; headless and iOS show nothing (:=platform-features::13=:).
- Found 2026-12-22 (:=ATL-clean-18-12-26::C10=:).
- Where: `dine-atl/src/api-impl/android/app/NotificationManager.java`.

### ATL-337

**`RingtoneManager` knows no ringtones and no default.** A `Ringtone` plays the Uri it is given, but not a
default one, and has no fallback sound. Missing: `getIncludeDrm`,
`setIncludeDrm`, `setActualDefaultRingtoneUri`, `openDefaultRingtoneUri`. A `RingtonePreference` needs an
app that answers `ACTION_RINGTONE_PICKER`.
- Found 2026-12-22 (:=ATL-clean-18-12-26::C10=:).
- Where: `dine-atl/src/api-impl/android/media/RingtoneManager.java`, `Ringtone.java`.

### ATL-339

**A preference dialog reopened after `recreate()` loses its own state.** `Dialog` saves whether it is shown and what an override adds
(dine-atl 1525b197), but `View.saveHierarchyState` and `restoreHierarchyState` are empty, so no view's state is in it. Reopening one wasn't tried.
- Found 2026-12-22 (:=ATL-clean-18-12-26::C10=:).
- Where: `dine-atl/src/api-impl/android/view/View.java`.


### ATL-341

**Account authenticators never run.** `addAccount`, `getAuthToken` without a stored token,
`confirmCredentials` and the like answer AOSP's "bind failure", `hasFeatures` is false, and a removal
doesn't ask the authenticator.
- Found 2026-12-22 (:=ATL-clean-18-12-26::C11=:).
- Where: `dine-atl/src/api-impl/android/atl/ATLAccounts.java`.

### ATL-342

**No account chooser and no grant screen.** `getAuthTokenByFeatures` fails with several accounts, or with
one the app can't see.
- Found 2026-12-22 (:=ATL-clean-18-12-26::C11=:).
- Where: `dine-atl/src/api-impl/android/atl/ATLAccounts.java`.

### ATL-343

**Account passwords and tokens are plain text in `registry.sqlite`.** Its mode is 0600, which keeps out
other users of the host only: every app in Dine runs as one user and can open the file
(:=general-todo::ATL-32=:).
- Found 2026-12-22 (:=ATL-clean-18-12-26::C11=:).
- Where: `dine-atl/src/api-impl/android/atl/ATLAccountStore.java`.

### ATL-344

**`GET_ACCOUNTS` and `READ_CONTACTS` are never granted**, so an app for an older Android doesn't see other
apps' accounts by default.
- Found 2026-12-22 (:=ATL-clean-18-12-26::C11=:).
- Where: `dine-atl/src/api-impl/android/atl/ATLAccounts.java`.

### ATL-345

**An account change made by another process on the same prefix reaches no listener and sends no
broadcast.**
- Found 2026-12-22 (:=ATL-clean-18-12-26::C11=:).
- Where: `dine-atl/src/api-impl/android/atl/ATLAccounts.java`.

### ATL-346

**Text-to-speech engine apps aren't used.** `ACTION_CHECK_TTS_DATA` throws
`ActivityNotFoundException`, and speech always goes to the host's synthesizer.
- Found 2026-12-22 (:=ATL-clean-18-12-26::C12=:).
- Where: `dine-atl/src/api-impl/android/speech/tts/TextToSpeech.java`.

### ATL-347

**TextToSpeech has no earcons, no recordings for `addSpeech` (the text is spoken) and no
`synthesizeToFile`.**
- Found 2026-12-22 (:=ATL-clean-18-12-26::C12=:).
- Where: `dine-atl/src/api-impl/android/speech/tts/TextToSpeech.java`.

### ATL-348

**TextToSpeech sends no `onRangeStart` and no queue-completed broadcast, and ignores pan and audio
attributes.**
- Found 2026-12-22 (:=ATL-clean-18-12-26::C12=:).
- Where: `dine-atl/src/api-impl/android/speech/tts/TextToSpeech.java`.

### ATL-358

**`CookieManager` keeps no cookies.** `getCookie` answers an empty string, `acceptThirdPartyCookies` false.
- Found 2026-12-23 (:=ATL-clean-18-12-26::C14=:).
- Where: `dine-atl/src/api-impl/android/webkit/CookieManager.java`.

### ATL-360

**`Service.stopSelf`, `stopSelf(int)` and `stopSelfResult` only log**, so a service that ends itself keeps
running.
- Found 2026-12-20 (:=ATL-clean-18-12-26::C3=:).
- Where: `dine-atl/src/api-impl/android/app/Service.java`.

### ATL-369

**`PopupWindow.setTouchModal` has no test.** The gtk scenario `input:popup-outside` covers a popup that
lets an outside touch through; none covers a modal one, or the setter.
- Found 2026-12-21 (:=ATL-clean-18-12-26::C7=:).
- Where: `dine-atl/tests/app-ui/`, `dine-atl/src/api-impl/android/widget/PopupWindow.java`.

### ATL-379

**On iOS an app can't change the volume.** `setStreamVolume` and the `adjust` calls do nothing: iOS gives
apps no way to set the output level. Decided for good by the user ("Read-only phone volume", 2026-12-13);
apps still read the phone's level.
- Where: `dine-atl/src/backends/media/ios/volume.m` (`media_volume_set`).

### ATL-380

**AudioRecord has no markers or position periods, no routing, no `getActiveMicrophones` and no
`getTimestamp`.** On iOS it opens at most two channels.
- Found 2026-12-14 (:=M7d::T7=:).
- Where: `dine-atl/src/api-impl/android/media/AudioRecord.java`, `src/backends/media/ios/in.m`.

### ATL-381

**On iOS SoundPool can't load Ogg Opus**: stb_vorbis reads Vorbis only, so the load fails; gtk
decodes it. On both, all apps of the VM share 128 voices, and a play beyond them is silent.
- Found 2026-12-13 (:=M7d::T5=:).
- Where: `dine-atl/src/backends/media/ios/sound.m` (`decode_vorbis`), `src/shared/media_voices.c`
  (`MAX_VOICES`).

### ATL-382

**A ducked app's sound drops at once**, where AOSP lowers it over 500 ms; it comes back at once too.
- Found 2026-12-14 (:=M7d::T6=:).
- Where: `dine-atl/src/api-impl/android/atl/ATLAudioFocus.java` (`duckPlayers`, `unduckPlayers`).

### ATL-383

**:=atl-port::M7d=: checks nobody ran.** What its suites and by-hand rounds left unchecked:
- On the iPhone:
  - a phone call during sound: whether focus is lost and regained, what iOS answers when Dine comes to
    the front or an app asks for focus during the call, and whether sound returns after it;
  - Bluetooth headphones turned off while recording (tried, inconclusive);
  - recording through a hands-free headset, whose tap passes may exceed the 400 ms the capture ring
    allows for, and a recording that goes on after an interruption;
  - output on a 16 kHz hands-free route with 4096-frame passes, which exceed the stream's ring; a
    48000 Hz track's buffer growing on a 44100 Hz device; a route with a long latency, where the 100
    ms cap on the fade's wait (`out.m` `media_ios_engine_stop`) can cut the sound;
  - iOS's own microphone prompt: iOS already had an Allow for Dine, which only deleting Dine resets;
  - mp3, aac and flac through SoundPool; tracks at rates other than 44100 and 48000 Hz or with 3 to 8
    channels;
  - the interruption path for iOS before 27.
- gtk: whether PulseAudio's `snd_pcm_delay` can wait while `media_out_timestamp` holds the stream's
  lock and Java the track's; a sound device without PulseAudio; setting the volume of a muted
  `Master`.
- Tests: no row tells a dead volume mirror on iOS from a muted phone; the values of an 8-bit track
  (only the count is checked); a ducking loser that targets SDK 25 or lower; the media APK's guard
  that it records only after its own question.
- Found 2026-12-13 to 2026-12-23 (:=M7d::T3=: to :=M7d::T8=:, their result files' unverified lists).
- Where: `dine-atl/src/backends/media/`, `src/api-impl/android/media/`, `tests/app-ui/media/media.py`.

### ATL-384

**The desktop build's sound under WSLg has WSLg's own faults.** By the user's ears (2026-12-23) the first
sound after a pause crackles, and a steady tone has a minor noise. At the sound server's output
(`parec -d RDPSink.monitor`) the tone has no break, so the noise arises in WSLg's RDP leg or in Windows.
- Also measured there: the sink runs about 15% fast; GStreamer's `pulsesink` cuts a file's last 31
  ms (ATL's output doesn't use it); the PC's microphone gave mostly near-silence, though the capture
  path reads a known tone exactly.
- `AudioTrack.getTimestamp` on gtk can't see the RDP leg, so it runs ahead of what is heard.
- Nothing to fix in ATL is known. A Linux machine with its own sound card wasn't tried.
- Where: `dine-atl/src/backends/media/desktop-linux/`.

### ATL-385

**More formats and codecs for `media`, on iOS and gtk.** The user asked for this ticket with
:=atl-port::M7e=:'s scope (2026-12-24): "Also file a ticket for integrating more advanced endecoding
later". What :=atl-port::M7e=: leaves out by its plan (`notes/done/M7e.md`, "Questions for you"):
- MediaPlayer on iOS: Opus, webm, mkv, and Ogg streams from the network; they report an error to the app.
- MediaExtractor on iOS: Ogg, and a video's picture track (gtk lists it). `OddFilesTest.testAnOggFilesTrack`, `testAVideosTracks` and
  `testAVideoWithoutSound` are expected failures there.
- MediaCodec on iOS and gtk: decoders for Vorbis, AMR and G.711, and every encoder.
- MediaCodec on iOS and gtk: `audio/raw`, which Android decodes. An app's loop from MediaExtractor to
  MediaCodec fails on a WAV file with `IOException` (:=M7e::T10=:).
- FFmpeg on iOS is one way; :=atl-port::M7e=: left it to this ticket.
- Also here: SoundPool's Ogg Opus on iOS, :=general-todo::ATL-381=:.
- Where: `dine-atl/src/backends/media/`.

### ATL-386

**No `VideoView`.** `MediaController` has its transport controls since dine-atl d415a88d; on iOS and headless its slider has no native. A picture in a VideoView needs :=atl-port::M9=:'s SurfaceView.
- Found 2026-12-24 (:=M7e::T1=:); out of :=atl-port::M7e=:'s scope by the user's answer.
- Where: `dine-atl/src/api-impl/android/widget/`.

### ATL-387

**`MediaRecorder` has constants and empty methods**: its calls succeed and no file is written. It needs the encoders of
:=general-todo::ATL-385=:; the microphone is there (AudioRecord).
- Found 2026-12-24 (:=M7e::T1=:); out of :=atl-port::M7e=:'s scope by the user's answer.
- Where: `dine-atl/src/api-impl/android/media/MediaRecorder.java`.

### ATL-388

**NDK media is a stub**: `AMediaCodec_*`, `AMediaFormat_*` and `AMediaExtractor_new` do nothing. No app's
native code loads on headless or iOS, so today only gtk apps reach them.
- Found 2026-12-24 (:=M7e::T1=:, read from the code).
- Where: `dine-atl/src/libandroid/media.c`.

### ATL-389

**MediaExtractor and MediaMetadataRetriever take no http(s) address.** By :=atl-port::M7e=:'s plan they read
local sources only, on every backend: the extractor throws `IOException`, the retriever
`IllegalArgumentException`. MediaPlayer plays http(s) and HLS.
- Found 2026-12-24 (`notes/done/M7e.md`, default 8).
- Where: `dine-atl/src/api-impl/android/media/`.

### ATL-390

**MediaPlayer sends only `User-Agent` and cookies of the http headers an app gives it.** iOS has public
options for those two (`AVURLAssetHTTPUserAgentKey`, `AVURLAssetHTTPCookiesKey`) and none for others, so by
:=atl-port::M7e=:'s plan any other header, `Authorization` among them, is logged once per name and not sent.
AOSP also sends the cookies of `CookieHandler.getDefault()`; here only those the app passes go out.
- Found 2026-12-24 (`notes/done/M7e.md`, default 9; the cookies: :=M7e::T4=:).
- Where: `dine-atl/src/api-impl/android/atl/ATLMediaSource.java` (`ofUrl`), `dine-atl/src/backends/media/`.

### ATL-391

**A `MediaDataSource` is read whole before playback, not on demand.** By :=atl-port::M7e=:'s plan the player
copies it into a file at prepare, on the preparing thread, so a long one starts late and an endless one
never prepares; MediaExtractor and MediaMetadataRetriever copy it in `setDataSource`.
- Found 2026-12-24 (`notes/done/M7e.md`, default 10).
- Where: `dine-atl/src/api-impl/android/atl/ATLMediaSource.java`.

### ATL-392

**MediaPlayer refuses speeds and pitches its backends can't play.** By :=atl-port::M7e=:'s plan
`setPlaybackParams` throws `IllegalArgumentException` for a speed outside 0.5 to 2, a pitch other than 1,
and any speed but 1 for an Ogg file or a live stream on iOS and for a URL that can't seek on gtk. Set
before the prepare of such a source, the speed is accepted and reads 1 once it is prepared.
- `SourcesTest.testALiveStreamsSpeed` asks a live stream for 1.5, an expected failure on iOS.
- Found 2026-12-24 (`notes/done/M7e.md`, default 17).
- Where: `dine-atl/src/backends/media/`.

### ATL-393

**No `VolumeShaper`: MediaPlayer and AudioTrack have no `createVolumeShaper` (API 26).** An app that calls it
gets a `NoSuchMethodError` or a `NoClassDefFoundError` there. None of the 7 APKs in `third_party/apks` names
`VolumeShaper` in its dex files.
- Found 2026-12-24 (:=M7e::T4=:).
- Where: `dine-atl/src/api-impl/android/media/MediaPlayer.java`, `AudioTrack.java`. No media backend ramps a
  gain yet.

### ATL-394

**A file deleted right after `prepareAsync()` may fail to play.** Android plays from the descriptor it holds;
here the media slot takes a path, which a backend opens after `ATLMediaSource` closed its own descriptor. An
app that deletes its file between the two hears `onError`. A delete before the prepare is covered: such a
source is copied.
- Found 2026-12-24 (:=M7e::T4=:, by reading; not seen in a run).
- Where: `dine-atl/src/api-impl/android/atl/ATLMediaSource.java`, `dine-atl/src/backends/media/`.
- On the phone a file deleted after the prepare still played to its end and through a seek (m4a, mp3;
  :=M7e::T6=:).

### ATL-403

**On iOS some sources have one volume for both sides**, the louder one's: an HLS stream, as an audio tap gets
no sound there, and below iOS 27 a mono file. `setVolume(left, right)` with two values logs it once.
- Found 2026-12-24 (:=M7e::T6=:, :=M7e::T13=:).
- Where: `dine-atl/src/backends/media/ios/player.m` (`one_volume`, `create_tap`).

### ATL-404

**A track's MediaFormat from MediaExtractor leaves out what some apps read:** `rotation-degrees` (a portrait
phone clip has no hint; it matters once :=atl-port::M9=: shows a picture), `encoder-delay` and
`encoder-padding`, by which Android's MediaCodec cuts an encoder's priming and what a trimmed file leaves
out (here the app hears both), the bit rate, the profile and the level.
- On gtk the pictures of an MP4 track that starts late begin at the delay, which Android 10 ignores; and
  some seeks in an MPEG-PS file (.mpg, .vob) land a few frames off, as FFmpeg gives some packets there no
  time.
- Found 2026-12-24 (:=M7e::T10=:).
- Where: `struct media_track_format` in `dine-atl/src/slots/media.h`, the `extractor` file of each media
  backend, `dine-atl/src/shared/android_media_MediaExtractor.c`.

### ATL-405

**MediaMetadataRetriever leaves keys unanswered.** Always null: `NUM_TRACKS`, `DATE`, `COMPOSER`, `WRITER`,
`AUTHOR`, `DISC_NUMBER`, `COMPILATION`, `LOCATION`, `VIDEO_FRAME_COUNT`, `CAPTURE_FRAMERATE`, and the image,
EXIF, XMP and colour keys. Android 10 fills the first eight from the same tags. Frames of a video are
:=atl-port::M9=:'s.
- Found 2026-12-24 (:=M7e::T12=:).
- Where: `struct media_metadata` in `dine-atl/src/slots/media.h`, its three backends,
  `dine-atl/src/shared/android_media_MediaMetadataRetriever.c`.

### ATL-406

**MediaCodec lacks calls some players use:** `setOnFrameRenderedListener` and `getMetrics` are absent, so a call
ends in `NoSuchMethodError`; `KEY_AAC_MAX_OUTPUT_CHANNEL_COUNT` and `BUFFER_FLAG_PARTIAL_FRAME` are ignored.
Encoders and input surfaces are :=general-todo::ATL-385=:, secure input :=general-todo::ATL-407=:.
- Found 2026-12-24 (:=M7e::T7=:).
- Where: `dine-atl/src/api-impl/android/media/MediaCodec.java`.

### ATL-407

**No copy protection and no subtitles in `media`.** The user left both out of :=atl-port::M7e=:. An app sees:
- `MediaPlayer.prepareDrm` throws as for a source without DRM info, `addTimedTextSource` refuses every type,
  and `getTrackInfo` gives the audio track only;
- MediaCodec has no `queueSecureInputBuffer`, there is no `MediaDrm`, and `MediaExtractor.getPsshInfo` is
  null; `getDrmInitData`, `getCasInfo` and `setMediaCas` are absent.
- Found 2026-12-24 (`notes/done/M7e.md`, answer 1 and default 16; :=M7e::T7=:, :=M7e::T10=:).
- Where: `dine-atl/src/api-impl/android/media/`.

### ATL-408

**MediaPlayer never sends `MEDIA_INFO_BUFFERING_START` and `MEDIA_INFO_BUFFERING_END`**, so an app that shows a
spinner while a stream stalls shows none. The slot has no event for a stall.
- Found 2026-12-24 (:=M7e::T2=:).
- Where: `enum media_player_event` in `dine-atl/src/shared/upcall.h`, the `player` file of each media backend.

### ATL-410

**:=atl-port::M7e=: checks nobody ran.** What its suites and recordings left unchecked:
- MediaPlayer on the phone:
  - whether AVPlayer activates the audio session by itself while it prepares or is paused (only
    `AVPlayer.h` was read: "when playback starts");
  - that AVPlayerItem's observers are told on the main queue, on which the fix of a use after free at a
    close rests, and that iOS tells of an interruption within 0.5 s of its pause (else `play_on` plays once
    during it);
  - an end that iOS tells only after a whole later seek, which would complete falsely (by reading);
  - an http source whose reported duration is wrong;
  - unequal volumes with HE-AAC v2, with a remote file whose track names no format, with more than two
    channels, and on iOS below 27;
  - http playback without `NSAllowsArbitraryLoadsForMedia` on iOS 17.4 to 26.
- MediaExtractor on the phone: a seek or an open while Dine is away; a reading while Dine keeps running in the
  background; an interrupted A-law or mu-law file; PCM in MP4 or MOV with an edit list; the language of a
  track that names none.
- MediaCodec: HE-AAC v2 beyond a probe on the phone; Opus without codec data or with other packet lengths, and
  3 to 8 channels other than 5.1, in a row (the phone was probed); decoding after iOS restarts its audio
  service; FFmpeg versions other than 9.1; MediaCodecList's sample rates.
- MediaExtractor on gtk: AMR, AC-3, MPEG-4 part 2, H.263, MPEG-2 and AV1; several edits in one track, on
  the phone too; encrypted files. HEVC only on made-up units and one real file.
- MediaMetadataRetriever on the phone: an ID3 genre number, an iTunes predefined genre, a FLAC with ID3 tags.
- gtk's video: a hardware decoder's picture on screen; the codec's own reference to the widget, which only a
  probe checked; the drop of a frame whose texture can't be built, by reading only. VideoCodecTest's check of
  GTK's criticals passes unseen when stderr is a terminal or a pipe (the harness gives a file).
- `getPlaybackParams` answers speed 0 while paused from memory of NuPlayer.cpp, which wasn't read.
- `tools/dine test runtime --ios --network` wasn't run.
- No test: a next player reset between its choice and its start; `reset()` beside a `setDataSource`, and a
  time discontinuity after a reset; `setWakeMode`, `setScreenOnWhilePlaying`, the buffering listener; a
  Ringtone at stream volume 0; ADTS AAC behind an ID3 tag (its row passes without the fix); on the
  phone the length check of ADTS headers, the release of the PCM buffer at a format change (it prevents a
  heap overflow) and the duration of a raw .flac with large blocks; the NULL checks
  after failed allocations in the retriever, the codec list, focus and speech. No failing run for these
  MediaPlayerTest cases: looping, seeks, SyncParams, `prepareAsync`, a player without a main Looper, http
  headers and cookies.
- Found 2026-12-24 (:=M7e::T2=: to :=M7e::T16=:, their result files' unverified lists).
- Where: `dine-atl/src/backends/media/`, `dine-atl/src/api-impl/android/media/`, `dine-atl/tests/`.

### ATL-412

**Android API that ordinary open-source apps stop on at start.** 18 apps from F-Droid were started on the
headless and gtk builds; these stop on a missing class, method or field:
- `android.widget.SearchView`: Vanilla Music (`vanilla-music` in the apps suite), Editor;
- `android.widget.SimpleCursorAdapter`: OI Shopping List;
- `View.getMeasuredHeightAndState()`: Material Tea Timer;
- `InputDevice.getVibrator()`: `sample_sdl2_app.apk`, once its window is portrait.

Two stop for another reason, cause unknown: Puzzles says it "is missing a required file" and exits, Flym
throws "Cannot access database on the main thread".
- State: open. Lane L9 rewrites `View` and may close its line (:=GPL-parallel::P8=:); nothing else owns the rest.
- Also in: `notes/lacking-entities-stash.md` (`SimpleCursorAdapter`, `getMeasuredHeightAndState`).

### ATL-416

**Drawing behind AOSP's rarer graphics classes.** Path measuring (trimmed vector paths), 3D camera matrices, region
decoding, mask filters, path effects, shadow layers, font loading and the frames of a `SurfaceTexture` need work in the
gfx slot. Lane L6 gives the API only (`rewrite/L6.md`).
- State: open. Found 2026-12-24 (:=GPL-parallel::P6=:).
- Where: `dine-atl/src/api-impl/android/graphics/`, `dine-atl/src/slots/gfx.h`.

### ATL-417

**The MPRIS player should offer the whole MPRIS specification**, version 2.2, with every member it calls mandatory.
`rewrite/L3.md` has the part that our C serves.
- State: open. Found 2026-12-24 (:=GPL-parallel::P6=:).
- Where: `dine-atl/src/api-impl-jni/media/`, `dine-atl/src/api-impl-jni/app/android_app_NotificationManager.c`.

### ATL-419

**Apps that had a rule of their own.** The rewrite of dine-atl has no rule for a single app (the user, 2026-12-24).
After lanes L9 and L10 are in, try NewPipe, OctoDroid and WhatsApp by hand; what is broken gets a fix that serves
every app. The integrator has the details in `out/cleanroom/p6/dirty-notes.md`.

### ATL-427

**An http stream whose server sends no `Accept-Ranges` can't seek.** It plays from the start to the end. A server may honour
ranges without that header; only a range request would tell. Android's extractor tries one.
- Found 2026-12-25 (:=GPL-parallel::P8=:); decided to leave it. An answer 206 to a range request made anyway counts.
- Where: `dine-atl/src/backends/media/desktop-linux/player.c`.

### ATL-430

**gtk: text whose directions mix measures each cluster by itself**, so an Arabic letter gets its isolated width there.
- State: open; found 2026-12-25, :=GPL-parallel::P8=:.
- Where: `dine-atl/src/shared/android_graphics_Paint.c`.

### ATL-433

**Nothing fills `Settings.System.TIME_12_24`**, so `DateFormat.is24HourFormat` follows the locale and not the host's own 12 or 24
hour setting (the phone's switch, a desktop's clock format).
- State: open; found 2026-12-25, :=GPL-parallel::P8=:.
- Fix: a call of the `device` or `system` slot that says it.

### ATL-441

**`WebView` lacks the calls of a browser:** `goBack`, `goForward`, `canGoBack`, `reload`, `getUrl`, `getTitle`, `getProgress`. An app that calls one gets
`NoSuchMethodError`. It is a class for gtk only: on iOS and headless its constructor throws `UnsatisfiedLinkError`.
- State: open; found 2026-12-25, :=GPL-parallel::P8=:.
- Where: `dine-atl/src/api-impl/android/webkit/WebView.java`, `src/api-impl-jni/widgets/android_webkit_WebView.c`.

### ATL-445

**Small gaps of `android.app` and `android.view` against AOSP, each named by its author:**
- `ActivityManager.RunningTaskInfo` and `RecentTaskInfo` aren't Parcelable, `JobInfo` and `JobWorkItem` neither: `Intent` had no Parcel form when
  they were written.
- `DatePicker.setValidationCallback` is missing, so `DatePickerDialog` can't turn its OK button off.
  `TimePicker` keeps the 24 hour flag and always shows 24 hours.
- `View.animate()` makes a new animator at each call; `isOpaque`, `buildLayer` and `dispatchUnhandledMove` are missing.
- `Window.Callback` lacks `onWindowAttributesChanged`, `dispatchGenericMotionEvent` and `dispatchKeyShortcutEvent`.
- gtk: `setOnHoverListener` hears nothing, since only an override of `dispatchHoverEvent` turns hover events on (`src/shared/android_view_View.c`).
- Two foreground services of one app with one id: the end of one takes the notification of both.
- `IntentSender` and `PendingIntent` can't read each other from a Parcel; in AOSP both write the same target.
- The final status of `PackageInstaller.uninstall` has no `EXTRA_LEGACY_STATUS`.
- `main.c` calls `remove_ongoing_notifications` after `g_application_run`, where nothing can be sent; the application's `shutdown` signal does
  it already. The call, its declaration and its comment can go.
- State: open; found 2026-12-25, :=GPL-parallel::P8=:.

### ATL-452

**UnifiedPush's current D-Bus protocol.** The specification (`DBUS_0.3.0`) defines `Connector2` and `Distributor2`, whose methods
take and return dictionaries, with VAPID keys and reasons for a refused registration. `push.c` and its two XML files speak
version 1, which the text no longer has (the last one: `specifications/dbus.md` at `69a69d17`).
- Found 2026-12-25 (:=GPL-parallel::P10=:). Whether KDE's distributor still serves version 1 only, both or version 2 is unchecked.
- Where: `dine-atl/src/backends/system/desktop-linux/push.c`, `dine-atl/meson.build` (`gdbus-codegen`).

### ATL-470

**Widgets and drawables that take their calls and show nothing, or less than Android.**
- `Toolbar` has no menu: `getMenu`, `inflateMenu` and `setOnMenuItemClickListener` are absent. The action
  bar's menu is :=general-todo::ATL-42=:.
- `ZoomButtonsController` never shows, `RemoteViews.apply` answers null and its setters keep nothing,
  `EdgeEffect` draws no glow and is always finished.
- `RippleDrawable` draws its layers without the ripple and the hover background.
- A container drawable that the toolkit draws doesn't cross-fade: the new child fades in, the old one goes at
  once (`showCurrent` gives the toolkit one child). On a Java canvas `draw` draws both.
- `QwertyKeyListener` opens no `CharacterPickerDialog`.
- `LocaleSpan` changes nothing. Its comment says that `Paint` has no locale; `Paint` keeps text locales now,
  but no text is shaped by them.
- State: open, read from the code 2026-12-25 (:=GPL-parallel::P12=:); told by the authors of lanes L7 and L8.
- Where: `dine-atl/src/api-impl/android/widget/`, `android/graphics/drawable/RippleDrawable.java`,
  `DrawableContainer.java`, `android/text/method/QwertyKeyListener.java`,
  `android/text/style/LocaleSpan.java`.

### ATL-471

**Public members of `android.*` that are missing**, compared with API 29. An app that calls one gets
`NoSuchMethodError`, `NoSuchFieldError` or `NoClassDefFoundError`. `View` and `ViewGroup` are
:=general-todo::ATL-322=:.
- `Cursor`: `setNotificationUris`, `getNotificationUris`, `setExtras`.
- `Activity`: `startActivityFromChild`, `startIntentSenderFromChild`, `finishActivityFromChild`,
  `navigateUpToFromChild`.
- `Menu`: `addSubMenu(CharSequence)`, `setGroupEnabled`, `setQwertyMode`, `isShortcutKey`, `performShortcut`.
- `MenuItem`: `collapseActionView`, `getIntent`, `getMenuInfo`, `getAlphabeticShortcut`, `getNumericShortcut`,
  `getActionProvider`, `setActionProvider`.
- `ViewParent`: `createContextMenu`, `showContextMenuForChild`, `startActionModeForChild`,
  `recomputeViewAttributes`, `requestTransparentRegion`, `keyboardNavigationClusterSearch` and the four of
  accessibility.
- `InputMethod` has its constants and no method.
- `Notification`: the fields `contentIntent` and `actions`. Ours are package-private, as `intent` and a list,
  and `NotificationManager` reads them.
- `Resources.Theme.getChangingConfigurations`, and the class `android.opengl.EGLExt`.
- State: open, read from the code 2026-12-25 (:=GPL-parallel::P12=:); no app was seen to end on one. AppCompat
  calls `Menu.performShortcut` and `setQwertyMode` on key shortcuts. The abstract methods of `Menu`,
  `MenuItem`, `ViewParent` and `InputMethod` were left out because our implementers lack them, so those come
  first.
- Where: `dine-atl/src/api-impl/android/`.

### ATL-472

**Text positions inside a ligature are those of its edges.** `Layout.getPrimaryHorizontal` gives a letter
inside one the ligature's start on gtk, and `Paint.getOffsetForAdvance` answers cluster edges only. AOSP
divides the ligature's width among its letters, as our `Paint.getRunAdvance` does.
- State: open, read from the code 2026-12-25 (:=GPL-parallel::P12=:); told by the author of lane L6. What Core
  Text answers on the phone is unchecked.
- Where: `gfx_text_carets` in `dine-atl/src/slots/gfx.h` and `src/backends/gfx/gsk/text.c`,
  `src/api-impl/android/graphics/Paint.java`.

### ATL-473

**NDK calls in libandroid that answer an error or nothing.**
- `AndroidBitmap_compress` writes PNG only, from premultiplied sRGB pixels; JPEG and WebP answer
  `ANDROID_BITMAP_RESULT_JNI_EXCEPTION`. `Bitmap.compress` in Java answers false for them, for the same
  reason: the gfx slot encodes nothing but PNG.
- `AMotionEvent_fromJava` and `AKeyEvent_fromJava` answer NULL.
- State: open, read from the code 2026-12-25 (:=GPL-parallel::P12=:); told by the author of lane L2.
- Where: `dine-atl/src/libandroid/bitmap.c`, `input.c`, `src/api-impl/android/graphics/Bitmap.java`,
  `src/slots/gfx.h` (`gfx_bitmap_encode_png`).

### ATL-474

**Two of AOSP's rules for a new window are missing.**
- `FLAG_TRANSLUCENT_STATUS` and `FLAG_TRANSLUCENT_NAVIGATION` change nothing. AOSP lays the content under the
  bars for them, as `SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN` and `SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION` do
  (`ViewRootImpl.getImpliedSystemUiVisibility`). `Window` sets both flags from the theme, and `sendFrame`
  doesn't read them.
- Nothing calls `restoreDefaultFocus` after a window's first layout. AOSP does when the app targets less than
  API 28 or the window isn't in touch mode (`sAlwaysAssignFocus` in `ViewRootImpl.performTraversals`), so that
  a view has the focus from the start. `View.clearFocus` has its half of that rule.
- State: open, read from the code 2026-12-25 (:=GPL-parallel::P12=:); told by the author of lane L9.
- Where: `dine-atl/src/api-impl/android/view/Window.java` (`readTheme`, `sendFrame`), `View.java`.

### ATL-479

**gtk has no one-process mode.** dine-atl's `process_mode` lets a build run several apps in one process, but the `gtk` host declares per-process
only, so the Linux desktop can't run several apps in one VM.
- State: open; found 2026-12-26 (:=MA3::T2=:). The user: "let's then add a "property" to backends - some support one-process apps, some don't, some support
  only one-process"; the desktop's part was left out of that run.
- What is in the way: `host_app` is one pointer for the process (`gtk_ui.h`: `ui_window_app`, `ui_view_app`, the agent, D-Bus actions, the back button, the libc path
  rewrite); GTK's main thread is the app's Android main thread, and GTK runs on one thread only, so a second app needs its calls marshalled; `atl_app_take_attaches`
  is called at the start.
- Fix: these per app, then `one-process` in the `gtk` row of the table in `dine-atl/meson.build`, with the VM options the cli host passes.
- Where: `dine-atl/meson.build` (`process_modes`), `dine-atl/src/main-executable/main.c`, `dine-atl/src/backends/ui/gtk/`.

### ATL-483

**The crash window in a Flatpak.** A Flatpak's sandbox ends with the app's main process, and the crash window's process most likely with it, so an app run
from a Flatpak would close without a word.
- State: open, not checked; found 2026-12-26 (:=MA3::T19=:). Dine has no Flatpak package, only `FLATPAK_ID` in `main.c`.
- Fix: start the window through the portal's `org.freedesktop.portal.Flatpak.Spawn`.
- Where: `dine-atl/src/backends/host/gtk/crash_window.c`.

### ATL-500

**`View.setContentDescription` isn't passed to UIKit.** Java keeps it, and nothing in
`dine-atl/src/backends/ui/uikit` reads it, so a view that draws itself has no label there: the UI agent can't tap
it by name (a row sends the finger to a point instead, :=MA3::T17=:). By that VoiceOver has nothing to read
either; not tried with VoiceOver. No stage owns accessibility yet.

### ATL-525

**OpenGL natives are built only with ui=gtk.** `GLES10`, `GLES20`, EGL 1.0 and EGL14 throw `UnsatisfiedLinkError` on headless and on the phone.
- Expected failures there: `GLTest`, `GLES20BufferTest`.
- Where: `dine-atl/meson.build` (`legacy_srcs`).
- Owner: :=atl-port::M9=:.

### ATL-526

**`RenderNode` works only on the gsk graphics backend.** Its natives build GskRenderNodes; on the record and coregraphics backends they are missing.
- Expected failures there: `RenderNodeTest`.
- Where: `dine-atl/src/api-impl-jni/graphics/`, `src/slots/gfx.h`.
- Owner: :=atl-port::M9=: (its paragraph on records backends).

### ATL-527

**`SurfaceView` has no surface outside gtk.** `SurfaceHolder`'s callbacks, its canvas and `GLSurfaceView` need natives of the gtk build.
- Expected failures there: `SurfaceViewTest`.
- Where: `dine-atl/src/api-impl-jni/widgets/android_view_SurfaceView.c`.
- Owner: :=atl-port::M9=:.

### ATL-528

**Headless measures text unit by unit.** Its fixed metrics know no clusters (an accent, a ligature, a zero-width character count as letters of
their own) and no ink bounds. The fixed metrics keep view-tree dumps exact, so a fix has to leave plain text as it is.
- Expected failures: six of `TextTest`, `InkBoundsTest#testBoundsAreInk`.
- Where: `dine-atl/src/backends/gfx/record/`.
- Owner: none; proposed: none before a layout on headless needs it.

## DINE

### DINE-6

**Try JIT through StikDebug on the dev phone (iPhone 13, iOS 27.2).** Sideloaded, dev-signed
apps can get JIT through StikDebug from iOS 17.4; iOS 26.4 broke it for some users
(`notes/meta.md` "iOS constraints").

### DINE-7

**Navigation checks on the phone:**
- a vertical scroll in the middle of the screen never fires Home, and a swipe from the top-left
  corner opens Notification Center, not Home (`notes/nav-gestures.md` "By hand on the phone");
- immersive (the atl screen's "nav immersive"; its window reaches the screen's top and bottom,
  screenshot 2026-11-22; a DVT screenshot shows no home indicator on any screen, so the indicator
  is a hand check): the first swipe up only reveals and the second
  leaves; the same from the top with the status bar hidden (`.top` deferred);
- the safe-area values Dine sends on the iPhone;
- the iOS 26+ full-content pop gesture.

The settings check waits for :=atl-port::M8c=:. `test dine-ui` checks: a short swipe cancels on both axes, a swipe
over the activities APK's excluded span fires nothing, the apps list's swipe-down returns to the app
(`gestures`) and to the launcher (`launcher`).

### DINE-8

**A navigation settings screen bound to the `NavigationSettings` model.** :=atl-port::M8c=: builds the store,
the model and the agent command, not a screen (`notes/nav-gestures.md` "Settings").

### DINE-10

**Licensing checks for a packaged app** (`licensing/app-store.md`):
- ATL's `uikit` backend, for private APIs;
- the last ~14k characters of the App Store Review Guidelines page, which shows no update date;
- a private-API scan of the linked binary beyond the grep and the required-reason symbols;
- how many of the 505 dine-atl Java files without an AOSP header are AOSP copies with the headers
  stripped; those would be Apache 2.0 and shrink a rewrite;
- uploading without a Mac, and the Xcode license (`notes/meta.md`).

### DINE-12

**Native code of an APK on iOS.** iOS can't load an APK's `.so` files and there is no JIT, so the
`native` slot is `none` there. For the no-JIT case `notes/meta.md` plans to "substitute iOS builds of
known libraries"; `notes/interpreter-optimization-thoughts/findings.md` studies interpreting the
`.so` instead and says no stage owns it and nothing schedules it. Nothing decides between the two or
builds either. TachiyomiSY's native dependencies to rebuild for iOS or replace are in
`notes/meta.md`: SQLCipher, QuickJS, a libvips-based decoder, libarchive and zstd, and a WebGPU
viewer for the optional renderer. JIT is :=general-todo::DINE-6=:.
- Also in: :=atl-port::M8a=: warns at import about an APK's native libraries (`notes/atl-port.md`).

### DINE-13

**A bridge from an app's own HTTP downloads to a background `URLSession`.**
`notes/background-tasks.md` names a "split plan" as one way a conversational downloader continues in
the background: the part that needs app logic runs while Dine is in front, and the images go to a
background `URLSession` in one batch. It needs a bridge in Dine's HTTP layer, because the app does
its own downloads. No Option in that file builds it (Option 1's `DownloadManager` backend serves apps
that call `DownloadManager`; Option 4 documents the limit), and :=atl-port::M8d=:'s questions don't test it.
- Where: `notes/background-tasks.md` "Split plan"; Dine's HTTP layer (not located).

### DINE-14

**Check the licences of the APKs dev builds bundle.** `tools/libexec/build-ios-dev.sh` puts 18
third-party APKs into `Dine.app/dev`. Six are from atl_test_apks, whose README says "to our knowledge" they allow
redistribution; no upstream licence was read (Gravity Defied's first). osmdroid's demo app is Apache-2.0. The 11 from
F-Droid have the licence F-Droid lists in their rows, most of them GPL-3.0, which asks for the source to go along.
- Until then dev builds go to nobody (`docs/first-run.md` §8). Release builds bundle none.
- Wanted: each APK's licence, next to its row there. `licenses/Notices.txt` in the bundle covers Dine's own parts only.

### DINE-15

**A launcher test.** No step adds an app or reads a launcher tile: `test dine-ui launcher` opens Add
App's dialog and cancels it (:=new-test-suite::TS4=:, the user: "Open and cancel only"), since a row added stays in the
phone's list and nothing deletes it; the relaunch waits for `loaded N apps`, which an empty table
passes. Wanted, once :=atl-port::M8a=:'s launcher lists the registry's
rows: a row added, shown again after a relaunch (`tests/launcher/`, which has the edge classifier's
test only), and a 40-character name in the launcher's four columns (truncation was seen only on
the atl screen's five, with names up to 15 characters).

### DINE-16

**Back and Home behave differently towards the launcher: Back leaves it as it was, Home resets it at
once.** The user, 2026-11-22: "distinguish back and home actions in their behaviour. Back from just
started app does not reset the launcher state and just closes (or in the future minimizes/stops)
the app. Home resets the launcher - e.g. scrolled to top, main launcher screen RIGHT AWAY. The
secret is to reset the launcher view even when you just start the app closing gesture (home). If
you started the gesture and decided to not continue - this is fine, yes it will be already reset
and back will send you to the main launcher screen in reset state, no contradiction or bugs -
android phones do this, at least samsungs".
- Back out of an app (Back on the screen it started with): the app closes, later minimizes or
  stops, and the launcher shows as the user left it, with its pushed screen and scroll position.
- Home: the launcher resets (its main screen, scrolled to the top) as soon as the Home gesture
  begins, before it commits. A cancelled gesture keeps the app and the reset is not undone: a later
  Back lands on the reset launcher, as meant.
- Today: Back on the task root resets as Home does (`taskMoved` calls `dismissToRoot("back")`); an
  app's exit leaves the launcher as it was (`exited`); Home resets only after the container's
  dismissal has ended and only the path, not the scroll (`dismissToRoot`). That late reset stays
  until this is built (the user: "leave A for now").
- Where: `apps/Dine/Sources/Dine/Navigation.swift`; `EdgeGestures.swift` (a gesture knows it is
  Home when the pan begins, once its axis picked the binding); `LauncherView.swift` (nothing can
  scroll it to the top). The Home accessibility action has no gesture: it resets when it runs.
- Trap: UIKit drops a path change made during the dismissal of a container with an alert over it,
  and the path then claims a root that doesn't show. Unverified: whether it takes one while the
  container covers the launcher and nothing moves, which the early reset needs, with an alert, a
  menu or the keyboard up too. `dine-ui` `atl-dialog-late` and `atl-two-apps` showed the refusal; their
  ios rows `dialogs:back-home-ios` and `isolation:two-apps` go Home with the alert up but wait only for
  `nav: container dismissed home` and `- onStop - yay!`; `test dine-ui gestures` checks the launcher
  after a Home with the activities APK's alert up and the atl screen pushed (`nav: launcher root`, `Add
  App`). There the order before the fix (the path reset right as the dismissal starts) went
  through as well (:=new-test-suite::TS4=:, 2026-11-30): that alert doesn't bring the refusal back.
- Changes with it: `notes/nav-gestures.md` "Actions" ("Back on the root activity is Home"), and
  `test dine-ui gestures`'s "Back on the task root" step, which gets a check that the launcher shows as it was
  (the launcher's "Recent apps" works only at its root). `activities:main-ios`'s back on the task root waits only for
  `nav: A onStop` and `nav: container dismissed back`, and its `restore()` opens the apps list
  through Dine's dev control.

### DINE-18

**Temporary: a launcher button resets every app's permission answers.** The "…" button at the
bottom of Dine's Apps screen opens "Reset app permissions"; after a confirmation it writes
`permissions-reset` in the prefix (`dine_atl_reset_permissions` in artbridge, then
`atl_embedded_reset_permissions`), and ATL deletes every row of the registry's `permissions` table
at its next read of stored answers. iOS's own answers for Dine are not reset. It stands in for
undoing a denial until a per-app permissions screen in the launcher's app info replaces it; the
four layers (Swift, artbridge, ATL C, Java) go with it, each marked "Temporary (:=general-todo::DINE-18=:)".
- Where (what goes with it): `apps/Dine/Sources/Dine/LauncherView.swift`;
  `native/artbridge/artbridge.cpp`, `include/dineart.h`; in dine-atl
  `src/backends/host/embedded/atl_embedded.h`, `embedded.c`, `src/shared/permissions_reset.{h,c}`
  (and its line in `meson.build`), `src/shared/android_atl_ATLPermissions.c` (`nativeResetMarker`),
  `src/shared/android_atl_ATLTestHooks.c`,
  `src/api-impl/android/atl/ATLPermissions.java` (`takeReset`), `ATLInstaller.java`
  (`resetPermissions`), `ATLRegistry.java` (`deleteAllPermissions`), `ATLTestHooks.java`, the
  tests that write the marker (`RuntimePermissionsTest`, the `device` suite's `LocationTest`) and
  `doc/Architecture.md`'s `src/shared/` line; `tools/py/dine/dineui.py` opens the menu and its
  confirmation, then dismisses it.
- Found 2026-12-08 (:=M7c::T6=:).

### DINE-21

**Landscape on iPhone.** Dine's `Info.plist` allows portrait only there (`UISupportedInterfaceOrientations`; the iPad list has all
four), so turning the phone does nothing and an app made for landscape runs in portrait. Asked about by the user
2026-12-25. Android apps also expect `setRequestedOrientation`, a configuration change and `Display.getRotation`.

## TOOL

### TOOL-6

**An ATL test hook `ATL_SCREENSHOT=<file>` that saves a window to PNG after its first frame,** and
optionally its GTK render node as text: a diffable golden of what gsk draws, like the headless
display-list golden. Its timing is exact, and it needs no compositor screenshot (`grim` on the
hidden sway does that part today), but GTK still needs a display. `gtk4-rendernode-tool render`
(installed with gtk4) turns a saved render node into a PNG. ATL already renders GTK
drawings to images (the view readback test hook `gfx_test_render_view`) and encodes PNGs
(`dine-atl/src/backends/gfx/gsk/bitmap.c`); the gtk test hooks have a
window-ready point (`src/main-executable/main.c`, `src/backends/ui/gtk/dump.c`).

### TOOL-7

**Runtime-suite tests that fail for want of a tool:** `952-invoke-custom` and
`979-const-method-handle` need ASM 6, `701-easy-div-rem` has a Python 2 generator, `130-hprof`
needs `hprof-conv`, `141-class-unload` and `150-loadlibrary` need upstream's native test lib
`libarttest` (which 100 skipped tests need too). `071-dexfile-map-clean`, `677-fsi` and
`707-checker-invalid-profile` need dex2oat, which dine-art never runs: they stay expected
failures (707's `check` also calls `./default-check`, which the harness doesn't provide). Reasons per test: `dine-art/tests/runtime/expectations/linux-x86_64.json`.

### TOOL-9

**`tools/dine dbg ui ls` walks the key window only.** The walk misses a keyboard's
`inputAccessoryView` (the pads' round return button), which sits in the keyboard's window: `ls`
doesn't list it and a screenshot may not show it (`notes/dev-reference.md` "UI agent").
- Where: uidrive's walk (`../dine-uidrive`, `src/uidrive/agent/ax.mm`).

### TOOL-14

**The runtime suite on the phone is a list of authored tests only.** `tools/dine test runtime --ios` runs
`corpus.toml`'s `[ios]` list graded, each test in a fresh Dine. The phone runner of
`notes/atl-port.md` "Tests" (a test mode in Dine, tests pushed and pulled, batches in one VM) has
no stage. Until it exists the AOSP run-tests never run on arm64, and some authored ones stay
Linux-only (`dine-art/tests/runtime/README.md`, "On the phone", has each with its reason).
`dine-0007-native-libs` is one, so the Apple rule that a library outside the embedder's symbol lists doesn't load has no test.
- Measured 2026-11-29: `pymobiledevice3 apps push`, `pull` and `rm` work on the
  development-signed Dine on iOS 27.2, about 1.8 s per command; the installed bundle id has xtool's
  `XTL-<team>.` prefix.
- Of the 586 run-tests that pass on Linux, about 520 to 540 could share one VM (an estimate by a
  grep: 10 call `System.exit`; others need flags, a secondary dex, a class path or their own
  loader).

### TOOL-15

**`dbg ui` reaches only the tiles of the atl screen that are on the screen.** The grid is lazy
(`LazyVGrid`) and `dbg ui` lists only built elements with a frame on the screen, so a dine-ui step
can't activate a tile further down (seen 2026-11-21, overhaul A7: with a 29th tile before `config`
the `atl-keyboard-dialog` step found no `keyboard dialog`). Workaround: five columns, so the iPhone
13 shows the 36 tiles at once (seen 2026-11-22), with the tiles the scenarios use first in
`AtlView.swift`. `test dine-ui gestures` taps `activities` and `isolation`; the app-ui and apps suites
start their APKs through Dine's dev control. :=atl-port::M7a=:'s `device` and `device by hand` tiles are the 37th
and 38th, last: eight rows of five, and `dbg ui` reached `device by hand` without a scroll
(2026-11-30, :=M7a::T6=:).
- Fix: a dine-ui `drag` step that scrolls the grid to the tile (untried: the grid fits the screen
  today), or a scroll action in the agent. A grid that builds every tile isn't enough: the walk
  skips what is off the screen.
- Where: `apps/Dine/Sources/Dine/Dev/AtlView.swift`, `tools/py/dine/dineui.py`.

### TOOL-16

**Test gaps routed to overhaul A9 and left there.** Each passes today with the rule it would guard
broken (found 2026-11-14 to 2026-11-21: the instruments audit, the A9 review, the stage claims).
- The package suite's harness: a JUnit test no longer discovered lowers the row count and the run stays
  green; unused scripted answers and missing `dialog:` lines aren't graded; refusals are graded on the
  exit status alone (`cli:provider_conflict` takes any non-zero); the fixtures dir is never emptied;
  `test_package.py` covers `grade_scenario` only; no `--gtk` mode for the gtk host's `--uninstall` and
  `--allow-fake-signature`.
- Installs: no split APK (CLI or session); no abandoned session; no second operation in one driver process; no session install of `gms` over
  its generated row; no reinstall that grants the fake signature; no equal-size fixtures that differ past
  one 64 KiB compare chunk; no Cancel to an intent install or uninstall, no dismissed dialog, no refused
  uninstall of a preinstalled package; `cli:path_run` doesn't check that the app started or which
  version ran.
- The registry: no committed blob of the current `PackageCodec` format; `cli:reparse` passes any blob longer
  than a byte and no later process decodes it; no generated row is made stale;
  `RegistryTest#testStaleRows`' last assertion can only see null; no update changes a package's
  components, so no check reads the index tables after one.
- `PackageContextTest` loads no class or resource through a package context.
- A foreground service whose last client unbinds: nothing checks that its notification goes (`ATLLoadedApp`, the second
  `atlDestroyed()`; the end through `stopService` has `background:notifications`).
- No run reaches a commit that throws: `ATLInstaller.end`'s `landed` reads for an install and an
  uninstall are code-path proof only (no failure can be planted there without a product hook).
- `AppStateTest` (`--one-vm`) checks receivers, preferences and installer sessions per app; jobs and
  providers aren't (an authority can't be shared; the isolation apps have no job service).
- Multidex, per-ABI native libraries (:=general-todo::ATL-106=:) and broken zips have no fixture.
- Of the app-code suites only `permissions` and `isolation/target-29` target 28 or more, so only they
  run api-impl's branches for it.
- The draw golden: `drawLines` runs with offset 0 and the whole array only, and nothing calls `drawOval`
  (`DrawActivity`).
- Code-path proof only (overhaul A9): the session's sync, the two-process races of an uninstall's
  put-back against an install, a second `Session.commit`.
- Where: `tests/harness/package.py`, `tests/harness/test_package.py`, `dine-atl/tests/package/`,
  `dine-atl/tests/app-code/**/AndroidManifest.xml`, `dine-atl/tests/app-ui/apks/` (DrawActivity).

### TOOL-17

**Test gaps of builds, tools and test mode (overhaul A10, from the stage claims).**
- An expected failure of `test apps` keeps its reason when the app stops earlier
  (`tests/harness/expect.py` compares statuses only) (M6a-4).
- gtk: no check reads the GApplication id of `--package`, and gtk's `--install` and `--uninstall`
  never run (MA0-MA1-14).
- The parts of `tools/dine ios` that need no phone have no test: `sync-ios-icons.sh` with a
  missing icon, `cmd_lldb`'s arguments, `tunnel_status`'s text (app-tools-17).
- `dineui.run` (`tools/py/dine/dineui.py`): the relaunch rule, a declined activation and the
  still-alive check have no unit test (app-tools-8).
- gtk's debug target: no check attaches lldb, sets a breakpoint and reads an expression
  (app-tools-3).
- Test mode with several apps: no run has two apps answered from `ATL_DIALOG_ANSWERS` (each main
  thread reads the whole list with its own cursor) (MA2-10).
- Code-path proof only (overhaul A10): Home before an app's start on uikit, `LldbHost.kill` against
  a real lldb, `stop-server --kill-app` on the phone, gtk `shutdown`'s failed kill; removing the
  dismissal's IME zero alone fails nothing (the keyboard's hide notification sends it too).

### TOOL-18

**Test gaps of the instruments themselves (overhaul A0's audit, left open by A0 to A10).** None shows
a product defect; the audit's id is in brackets.
- Runtime suite: the log filter drops every line below FATAL, so a new runtime error line fails
  nothing (`corpus.toml` `log_tags`; its reason predates the runtime without boot image)
  (grading-r2-2).
- Runtime suite: two runs share `out/tests/runtime/build/` with no lock, and `ios run`'s payload
  build is one of them (grading-r1-7); a test that expects a non-zero exit can't pass, and the 14
  custom-run-script tests never run (grading-r3-1).
- Apps suite: nothing pins the third-party APKs' content, only their file names (framework-r2-6).
- The app-ui suite's gtk rows: found for `linux smoke`'s gtk checks and not rechecked since
  their port, they inherit the desktop's session bus (all but `keyboard:ime-dialog`), portal
  night and GTK settings (critic 3); the threads APK never runs on glib, whose worker-thread poll
  only `loop_test`'s stubs stand in for (smoke-a-r2-6). `test dine-ui` stops at the first failure,
  with no option to go on (critic 10).
- Runtime suite on the phone: a test's `art main returned` ends it with no check that Dine still
  runs (phone-r2-5; the app-ui suite fails `views:real-app-ios` if its app ends by itself). No
  check reads the art probe's `art probe …` lines, which the art screen logs when it opens
  (phone-r2-1).
- `test dine-ui`: a step's `ok` lines pass in any order (critic 4); a run leaves no scenario, pattern
  or verdict in the session log (phone-r3-7). The ios rows ported from it: `screen:immersive-ios`
  compares Java's `nav: I size` with nothing, only the surface with Dine's size (phone-r3-5);
  `views:main-ios` doesn't read `views createFromPath missing` (phone-r2-1).
- gtk's debug target: the unit tests stub ATL and the agent, so `dbg ui` against a real ATL
  (`insert`, `back`) runs in no check; the app-ui suite's gtk rows drive the agent directly
  (phone-r2-3, app-tools-4).
- CLI: no test runs `cli.main` for `test` or `linux`, and it turns a handler's non-int result into
  exit 0 (dispatch-r1-4); `test_server.py` takes 0.5 s for "the server is busy" (phone-r1-14).
- No Linux build compiles the side without `test_hooks`; only the iOS release build does
  (critic 5).
- `DispatchCostTest#testMoveCost` asserts nothing (critic 7).
- gtk rows: only `graphics:draw` fails on a GLib critical, and only a Gtk or Gsk one
  (smoke-a-r2-2).
- Headless rows: `popups:*` skip a stray "menu item" or "popup row" line (smoke-c-r1-4); no
  run shows a light panel alert's show line (smoke-b-r2-4); the dialog chrome's dp at another density
  has no check (smoke-b-r3-2).
- A0's fixes that no run proved: children ended on a signal, test APKs renamed into place, markers
  at the deadline, the abbreviated-flag refusal, the gd check without output (ledger A0).

### TOOL-22

**Recheck why iOS links use xtool's `ld64.lld`.** The toolchain file, `env.sh`,
`notes/dev-reference.md` "iOS builds" and `docs/first-run.md` §9 say the system `ld64.lld` rejects
the SDK's `.tbd` stubs. The system LLD 23.1.4 linked uidrive's agent dylib against UIKit and
Foundation without error, with the same load commands; executables weren't tried.
- Found 2026-11-25 (the toolchain's shared-library flag, left out in a test link).
- Where: `tools/cmake/ios.toolchain.cmake`, `env.sh`, `notes/dev-reference.md`, `docs/first-run.md`.
- Then: link Dine and artbridge with the system LLD; restate the reason, or drop the `-B` flags.

### TOOL-30

**The gtk target's `dbg ui` can't scroll a ScrollView.** gtk's ScrollView is a GtkScrolledWindow,
which GTK pans from its own gestures; the agent's `touch` reaches Java's dispatch only
(`input_pointer`), and GTK 4 has no public `GdkEvent` constructor. `ui drag` on a list and `ui
press down|tab` moved nothing in Gravity Defied's Options; only the app's own keypad (`ui activate
"8"`) brought a row in. A row out of view answers `off screen` to `ui activate` and `ui tap`.
- Found 2026-11-29 (:=new-test-suite::TS2b=:, :=general-todo::TOOL-28=:'s repro).
- Where: dine-atl's gtk agent (`src/backends/ui/gtk/agent.c`), `src/backends/ui/gtk/widgets.c`
  (`ui_scroll_new`), `tools/py/dine/dbg/targets/gtk.py`.
- Fix: an agent verb that moves the adjustments of the GtkScrolledWindow under a point, as a
  wheel does (its `value-changed` reports to Java), behind a `dbg ui` verb.

### TOOL-31

**The app-code suite doesn't run on the phone.** Its JUnit APKs run through ATL's `--instrument`
and `test_runner.jar`; Dine's embedded ATL host has no instrumentation (`atl_embedded_config` has
no such field), and Dine's bundle has no `test_runner.jar` (`out/ios/share/atl` holds the other
jars and `framework-res.apk` only).
- Found 2026-11-29 (:=new-test-suite::TS5=: of `notes/done/new-test-suite.md`).
- Where: `dine-atl/src/backends/host/embedded/atl_embedded.h` (`atl_embedded_config`),
  `tools/libexec/build-ios-atl.sh` (the jars of `out/ios/share/atl`).
- Owner: none yet; :=general-todo::TOOL-14=:'s phone runner could carry it.

### TOOL-33

**Build the app-ui suite's `IosSession` on `iosdrive.Run`.** Both launch a fresh Dine, send it
one control request and launch Dine once more when the request wasn't delivered (`Abort` after the second miss; `Dead` when it was delivered and nothing answers), follow
the capture with a reader thread over `iosdrive.read`, write a row log, and check the process list:
`IosSession` once in `stop()`, `END_GRACE` 1.5 s after the row's last app ended; `Run` in `wait()`,
every `ALIVE_EVERY` 2 s while it finds nothing, with `GONE_GRACE` 1 s for a dead Dine's last lines.
`IosSession` adds the row's stream and its close at an app's end, the started apps' titles, an
error reply that fails the row (`Run` keeps it in `error`), the dumps and the agent's input.
- Found 2026-11-30 (the final review of `notes/done/new-test-suite.md`'s run).
- Where: `tests/harness/appui.py` (`IosSession._launch`, `_read`, `_take`, `note`, `stop`),
  `tools/py/dine/iosdrive.py` (`Run`).
- Then: `IosSession` takes `Run`'s launch, reader and log and keeps its stream and end rules;
  whether one grace serves both waits is unchecked.

### TOOL-41

**The package suite doesn't run on the phone.** Its CLI rows check host-side files, and Dine has
no install path before :=atl-port::M8a=:; on the phone only the app-ui suite's
`installer:app-context` installs, in the app.
- Owner: none yet; waits on :=atl-port::M8a=:'s APK import.
- Found 2026-11-29 (:=new-test-suite::TS5=:).
- Where: `dine-atl/tests/package`.

### TOOL-46

**A `tools/dine` command that records the phone's sound.** The phone rows grade frames the engine rendered, not
what is heard: a player whose left and right volumes both came out as the louder one passed them, and only
a recording showed it (:=M7e::T13=:). A script made for that stage captures the phone's audio output through
pymobiledevice3's screen stream and decodes it with libfdk-aac; with it a row could grade tones, sides and
gaps.
- Found 2026-12-24 (:=M7e::T13=:).
- Where: `out/handoff/m7e/t13/cap.py` (gitignored: only on this PC).

### TOOL-49

**A runtime suite run with the JIT.** Every suite passes `-Xint`, so only `threads:jit` covers compiled code. The
runtime suite's tests pass with it as they do without (2026-12-25, a scratch script).
- Found 2026-12-25 (:=bug-tracker::ATL-425=:).
- Then: a `--jit` run that leaves `-Xint` and `-Xusejit:false` out of the corpus's `vm_args` and takes
  `-Xjitthreshold:0`, graded against the same expectations. The app suites keep `-Xint`: they stand in for the phone.
- Where: `dine-art/tests/runtime/corpus.toml`, `tests/harness/cli.py`, `tests/harness/run.py`.
