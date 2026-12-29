<!-- SPDX-License-Identifier: MIT -->
# Bug tracker: fixed and discarded

Entries of `notes/bug-tracker.md` that are fixed or discarded, in its namespace `bug-tracker`
(`notes/README.md`). A fixed entry keeps its heading and is one line: title, date, commit.

## Fixed

### ART-30

**With two apps in one VM, one app's pools and TLS defaults served the other.** 2026-12-27, :=MA3::T7=: and :=MA3::T16=:: each run has its
own (`dine-0037`, `dine-0050`; how: `notes/decisions.md`). What threads of no app still share: :=bug-tracker::ART-87=:.

### ART-38

**An uncaught exception could hang the process: the built-in handler ran the app's shutdown hooks.** 2026-12-26, :=MA3::T8=:: a crash ends
through `AppEnd`, which runs none, in both process modes (`dine-0033`, `dine-0034`).

### ART-66

**An ended app's dex files stayed mapped: "Failed to close dex file in finalizer", 7 to 11 times in 100 stops of `storm-stop`.** 2026-12-28,
:=MA3::T20=: (`dine-0063`; how: `notes/decisions.md`). A failed close kept all of the app's dex files: 0.35 MB in Gravity Defied, 7.9 in Loop
Habit Tracker, 17.6 in OpenStreetMap.

### ATL-501

**`invalidate()` on a view that draws nothing asked for no pass on headless and uikit, so a pre-draw listener might not run.** 2026-12-28,
:=MA3::T20=: (`frames:plain`).

### ATL-247

**A location request made after its app ended was never released.** 2026-12-28, :=MA3::T27=: (`device-location`): the service refuses it and
the caller frees its record.

### ART-26

**On Apple the pages ART released still counted as Dine's memory.** 2026-12-28, :=MA3::T20=: (`dine-0062-released-pages`); how: `notes/decisions.md`, numbers: `findings-runtime.md` "Memory".

### DINE-23

**A tap on the crash window's Copy or Close within about 250 ms of one on Details did nothing: the buttons still moved.** 2026-12-28, :=MA3::T18=: (smoke `windows`, ten quick taps).

### ART-89

**A `ResourceBundle` that one app made under the system class loader was found by every app.** 2026-12-28, :=MA3::T25=: (`dine-0058-bundles-per-app`).

### ATL-493

**Three failed starts of a component gave another text than Android's.** 2026-12-27, :=MA3::T14=:.

### TOOL-57

**A suite's new run could delete the directory of one that still ran.** 2026-12-27, :=MA3::T13=:.

### ART-62

**One app's stack overflow could block every other app's serialization of the same class.** 2026-12-27, :=MA3::T15=:, dine-art 8af33538.

### ART-71

**A daemon thread whose timed wait ended while `~Runtime` ran crashed the process.** 2026-12-27, :=MA3::T15=:, dine-art 04565a1d: `DestroyJavaVM`
keeps the VM's memory while daemon threads are left (`dine-0047-daemons-at-exit`).

### ATL-484

**The turns of `ATLTestHooks` stayed taken when a run ended.** 2026-12-27, :=MA3::T12=: (`ends:turns`).

### ATL-486

**ATL's natives used the NULL that a failed JNI call gives.** 2026-12-27, :=MA3::T22=:, dine-atl 0a3bdca7.

### ATL-482

**The interpreter row `media:main` could hang: its APK let a collection free the playing AudioTrack.** 2026-12-26, dine-atl c15191df.

### ATL-191

**A headless view-tree dump came with a node whose parent line was missing: a log line of another thread went out in two pieces around it.** 2026-12-26, dine-art a6cb8c8f (one `writev` a message).

### ART-3

**Every time zone was GMT: no tzdata.** 2026-12-25, :=GPL-parallel::P10=:, dine-art `7bb5034c`: zones come from ICU4J's data, the default from the
host or, on iOS, from the phone (`dine-0019-timezone`, `dine-0020-host-zone`).

### ATL-460

**Curves came out about 5% too large in region fills and point tests (`Path.op`, `Region.setPath`, `path_contains`).** 2026-12-25, dine-atl bbd18a2f (`path`).

### ATL-454

**gtk: a widget of GTK's inside a view that draws through Java could miss its redraw: a slider in a list stood still until a click elsewhere.** 2026-12-25, dine-atl e1ce0027 (`ui-redraw`).

### ATL-214

**gtk: a Button of an app with a dark theme had near-white text on a near-white background. GTK's light or dark look follows the app's theme now, not the desktop.** 2026-12-25, dine-atl e1ce0027 (`ui-color-scheme`, `ThemeTextTest`).

### ATL-439

**gtk: a Button with no background of its own showed the Android theme's text colour on GTK's button.** 2026-12-25, with :=bug-tracker::ATL-214=:, dine-atl e1ce0027.

### ATL-448

**`processName` was null for an app that declares none, so apps that look for their own process (NewPipe) died in `onCreate`; since dine-atl 1525b197.** 2026-12-25, dine-atl a178546c (`PackageManagerTest`).

### ART-45

**On the phone a write to a socket that the server had closed ended Dine: Darwin may deliver SIGPIPE to a thread that isn't ART's. ART ignores it there now.** 2026-12-25, :=GPL-parallel::P9=:, dine-art 1d92f2b7 (`dine-0013-tls`).

### ART-4

**iOS startup logged `AsynchronousCloseMonitor: setting blocked thread signal handler failed`, and closing a socket didn't wake a read blocked on it.** 2026-12-25, :=GPL-parallel::P9=:, dine-art 1d92f2b7 (`dine-0013-tls`): `SIGIO` on Apple.

### ART-35

**`Cipher.getParameters()` of an AES cipher threw: no provider had AES or GCM `AlgorithmParameters`.** 2026-12-25, :=GPL-parallel::P9=:, dine-art 1d92f2b7 (`dine-0014-crypto`).

### ART-37

**`dine-0003-https` failed on a phone whose language isn't English.** 2026-12-25, :=GPL-parallel::P9=:, dine-art 1d92f2b7: the test prints only its own words.

### ATL-370

**`X509TrustManagerExtensions.checkServerTrusted` accepted any chain.** 2026-12-25, :=GPL-parallel::P9=:, dine-atl 8bd4072b (`X509TrustManagerExtensionsTest`).

### DINE-4

**On iOS an app trust manager that called the default one's `checkServerTrusted` failed.** 2026-12-25, :=GPL-parallel::P9=:, dine-art 1d92f2b7 (`dine-0017-https-names`).

### ATL-425

**ATL on Linux started without `-X -Xint` died with SIGSEGV: ART's JIT takes references for addresses, and dine-art's were
offsets from a heap above 4 GB, with the implicit checks off.** 2026-12-25, dine-art c8cd6502.

### ATL-413

**`ANativeWindow_fromSurface` waited for the main loop on every call from another thread, which could lock up with
`GLSurfaceView`'s waits; it returns at once for a widget that has a size (not with `ATL_DIRECT_EGL`).** 2026-12-25, :=GPL-parallel::P8=:,
dine-atl 6a26e77e.

### ATL-132

**TransitionDrawable drew its second layer whatever the state; it is AOSP's file now.** 2026-12-24,
:=GPL-parallel::P5=:, dine-atl 6ddc6e80.

### ATL-303

**gtk's MediaCodec natives ended the process on a missing decoder or a frame that couldn't be mapped or built;
the first is a `CodecException` now, the others drop the frame.** 2026-12-24, :=M7e::T8=:, dine-atl
6c1837be.

### ATL-368

**gtk's MediaCodec copied too many bytes of a video's codec data; csd-0 and csd-1 are joined each by its own
size (`codec_data.c`).** 2026-12-24, :=M7e::T8=:, dine-atl 6c1837be.

### ATL-1

**The incremental hax.jar build didn't recompile a class whose only link to another class is a
compile-time constant it reads from it; every Java edit now runs a full javac
(`dine-atl/build-aux/java_jar.py`), which also drops deleted classes and their JNI headers and follows
the boot jars.** 2026-12-17, GPL purge items 1 to 3, dine-atl 3e3dcbc4.

### ATL-118

**libandroid's `AConfiguration` was all stubs; it now holds the asset manager's configuration, in an
author's clean-room port of AOSP's file.** 2026-12-17, dine-atl c0805798.

### ATL-171

**No locale-qualified resource was ever chosen; the locale reaches the asset manager as AOSP's
language tag.** 2026-12-17, dine-atl c0805798. What is left: :=bug-tracker::ATL-271=: (the device's
language, `setLocales`) and :=bug-tracker::ATL-94=: (contexts share the language set last).

### ATL-256

**`AccessibilityManager.getRecommendedTimeoutMillis` (API 29) was missing, so a material Snackbar's
`show()` threw and Dine exited; AOSP's method is ported, with no accessibility timeout set.**
2026-12-11, dine-atl 10c8e2ae.

### ATL-257

**`WindowInsets` had no `equals()`, so androidx's insets listener re-requested insets forever; it
now compares the insets, the maximums and the shown types, a missing entry as `Insets.NONE`.**
2026-12-11, dine-atl 10c8e2ae.

### ATL-258

**uikit and headless never called `View.computeScroll()`, so Scroller animations didn't run; the
records draw pass now calls it, as AOSP's `updateDisplayListIfDirty`, for a view invalidated
since its last call.** 2026-12-11, dine-atl 10c8e2ae.

### TOOL-36

**`windows:popup-ios` could find the launcher instead of the app: its `activate` read the screen
once, before UIKit had the views; it now waits with `shows("anchor")` first.** 2026-12-08, :=M7c::T4=:
(`notes/done/M7c.md`), dine-atl 58c826dc.

### ART-34

**On Apple a reused large-object chunk kept its old bytes, a stale lock word among them, and the
first `synchronized` on the new object crashed in `MonitorPool::LookupMonitor`; `FreeListSpace::Free`
now zeroes it (`ZeroAndReleasePages`).** 2026-12-08, :=M7c::T4=:, dine-art e2986d8a.

### DINE-27

**An app started while the container of one that had just ended was still up didn't start.** 2026-12-29, the test rework's step 6: `run`
takes `UIApplication.shared.appsWindow`. Check: `test dine-ui start-under-alert`, 3 of 3 failed before.

### DINE-17

**The iOS share sheet showed in English on a Spanish phone; with `CFBundleAllowMixedLocalizations`
it shows in Spanish (by hand, :=M7c::T10=:; the picker not rechecked).** 2026-12-08, :=M7c::T2=:, dine
19bc895.

### ATL-172

**A share resolved to no activity: SEND went to the gtk dialog before resolution.** 2026-12-06,
:=M7b::T6=: (`notes/done/M7b.md`), dine-atl 01f3a409.

### TOOL-19

**A signal during a `linux smoke` check may leave ATL and its work dir behind; gone with `linux
smoke` and its scripts, whose checks now run in the test harness's `spawn` sessions.** 2026-11-29,
:=new-test-suite::TS2b=: (`notes/done/new-test-suite.md`).

### ATL-190

**A window's soft-input state, applied in a posted message, hid the keyboard a tap had brought up
meanwhile; AOSP applies it before input reaches the window, so a later show request now keeps its
keyboard.** 2026-11-29, :=new-test-suite::TS2a=: (`notes/done/new-test-suite.md`), dine-atl 2b56c3a0.

### ATL-189

**The cli host's `dump` could run between two Java messages and show a press that a posted
`UnsetPressedState` was about to clear; it waits until no Java message is due (1 s at most).**
2026-11-29, :=new-test-suite::TS2a=: (`notes/done/new-test-suite.md`), dine-atl 2b56c3a0.

### ATL-188

**Under `-c`, an app that exited while the cli host waited for its next line hung: `exit()`'s
flush waited for stdin's lock, which `getline` held.** 2026-11-29, :=new-test-suite::TS2a=: (`notes/done/new-test-suite.md`),
dine-atl 2b56c3a0.

### ATL-186

**The cli host's `tap <text>` tapped a text node cut off by an ancestor's bounds (a scrolled
parent) and reported it as tapped; it says `tap: off screen <text>` now.** 2026-11-29, :=new-test-suite::TS2a=:
(`notes/done/new-test-suite.md`), dine-atl 2b56c3a0.

### ATL-187

**A host's insets or window size reached main-thread work (a pending traversal, the exclusion
update) before the posted dispatch that tells the app.** 2026-11-28, :=new-test-suite::TS1=: (`notes/done/new-test-suite.md`),
dine-atl ba61ff9e.

### ART-33

**Not a defect: the storm probe's "Found invalid root" aborts came from a stale `libprobe.so`
(built 2026-11-02 against an older libart); `run.sh` builds the probes first now.** 2026-11-22,
overhaul A11, dine 9c44c64.

### ATL-177

**`ATLKeyboardDialog.setCanceledOnTouchOutside` segfaulted on gtk: the dialog slot read the
`atl-dialog` state its layer-shell window lacks.** 2026-11-22, overhaul A11, dine-atl 11e04f36.

### ATL-178

**`Instrumentation.startActivitySync` started explicit intents only.** 2026-11-22, overhaul A11,
dine-atl 11e04f36.

### ATL-55

**`Bitmap.createBitmap` with a matrix kept the part's size and the source's config.** 2026-11-15,
overhaul A4, dine-atl e42e0454.

### ATL-70

**`Instrumentation.waitForIdleSync` waited for nothing.** 2026-11-15, overhaul A3, dine-atl 8feb728c.

### ART-2

**`Thread::GetCpuMicroTime` and `ThreadCpuNanoTime` logged `unimplemented` on Apple and returned -1;
`ProcessCpuNanoTime` returned wall time.** 2026-11-09, bugs step, dine-art a29f9375.

### ART-5

**On iOS startup logged `Could not reserve sentinel fault page`.** 2026-11-09, bugs step, dine-art
a29f9375.

### ART-6

**Startup logged `DexFile … is in boot class path but is not in a known location` once per boot
jar.** 2026-11-09, bugs step, dine-art a29f9375.

### ART-8

**`art_quick_invoke_stub` sized its frame from all of `x2`, while `args_size` is a `uint32_t`.**
2026-11-09, bugs step, dine-art a29f9375.

### ART-23

**`OatFileAssistant::GetBestOatFile` ran dex2oat through `Exec`, and crashed on a null oat file name
when no dalvik cache dir existed.** 2026-11-09, bugs step, dine-art a29f9375.

### ATL-4

**framework-res said 3-button navigation.** 2026-11-03, :=atl-port::M6b1=:, dine-atl cff73b6f.

### ATL-8

**gtk TextViews took Java's px text size as points.** 2026-11-09, bugs step, dine-atl c0784ce8.

### ATL-9

**gtk drew stroked text filled.** 2026-11-09, bugs step, dine-atl c0784ce8.

### ATL-11

**gtk text measured off the main thread was in Sans, on the main thread in GTK's font.** 2026-11-09,
bugs step, dine-atl c0784ce8.

### ATL-12

**gtk's max-lines cap laid the label out at the whole view's width.** 2026-11-09, bugs step,
dine-atl c0784ce8.

### ATL-13

**`setInputType(TYPE_CLASS_NUMBER)` after `setKeyListener(DigitsKeyListener)` kept an EditText
multi-line.** 2026-11-09, bugs step, dine-atl e7a207c6.

### ATL-16

**`TextView.getLayout()` made a new BoringLayout on every call.** 2026-11-09, bugs step,
dine-atl e7a207c6.

### ATL-33

**gsk drew some PorterDuff color filters as SRC_IN.** 2026-11-04, :=atl-port::M6b=: review, dine-atl 73077776.

### ATL-34

**Intent filters kept only the data scheme.** 2026-12-06, :=M7b::T3=: (`notes/done/M7b.md`), dine-atl c22bba54.

### ATL-37

**Two installed packages could claim one provider authority.** 2026-11-09, bugs step,
dine-atl e7a207c6.

### ATL-40

**`JobScheduler.cancel` never stopped a job.** 2026-11-09, bugs step, dine-atl e7a207c6.

### ATL-64

**A background drawable gave its view no padding.** 2026-11-08, with :=atl-port::M6b3a=:, dine-atl 79754ea9.

### ATL-75

**`TextView.getLineCount()` always returned 1.** 2026-11-09, bugs step, dine-atl c0784ce8.

### ATL-160

**A floating dialog was placed in the whole window, AOSP places it above the keyboard.** 2026-11-21,
overhaul A7, dine-atl 5cfdb9ca.

### ATL-60

**`Bitmap.compress` threw the stream's IOException, and a NullPointerException when the encode failed; it
answers false for both.** 2026-12-20, :=ATL-clean-18-12-26::C5=:, dine-atl 491c8544.

### ATL-110

**TextView's intrinsic-bounds setters and `setCompoundDrawablePadding` were stubs; they are AOSP's.**
2026-12-22, :=ATL-clean-18-12-26::C8=:, dine-atl 71d065e7. The gap itself isn't drawn:
:=general-todo::ATL-323=:.

### ATL-209

**A `Parcel` read past its end threw `ParcelFormatException`; it answers 0 or null.** 2026-12-21,
:=ATL-clean-18-12-26::C6=:, dine-atl 7d1632dd.

### ATL-225

**`ContentProvider.openFile` was abstract; it throws `FileNotFoundException`, AOSP's default.** 2026-12-21,
:=ATL-clean-18-12-26::C6=:, dine-atl 7d1632dd.

### ATL-101

**SoundPool ignored the volume, rate, loop and priority of `play`, and four calls only printed a warning;
it has AOSP's whole API.** 2026-12-13, :=M7d::T5=:, dine-atl fd262322; gtk's voices in one stream 2026-12-23,
:=M7d::T8=:, dine-atl e4212aa9.

### ATL-371

**`ToneGenerator` had no `startTone` and no constants; it has AOSP's API and answers that a tone can't play.** 2026-12-25, :=GPL-parallel::P8=:, dine-atl 6b52213a.

### ATL-378

**`AudioManager.isMusicActive()` stayed true after a static track played to its end.** 2026-12-25, :=GPL-parallel::P8=:, dine-atl 6b52213a.

### ATL-398

**gtk showed no picture when the VAAPI driver couldn't export a frame; the frame is copied to memory.** 2026-12-25, :=GPL-parallel::P8=:,
dine-atl 6b52213a; read, not run on such a driver.

### ATL-399

**An app's subclass of SoundPool could run its own `hashCode` and `equals` inside ATL's locks.** 2026-12-25, :=GPL-parallel::P8=:, dine-atl 6b52213a.

### ATL-420

**A window over a `SurfaceView` showed through where the app's GL left alpha below 1; the holder's format decides,
as on Android.** 2026-12-25, :=GPL-parallel::P8=:, dine-atl d4441af0.

### ATL-45

**An app with no theme that targets API 24 or more got the dark `Theme_DeviceDefault`; it gets
`Theme_DeviceDefault_Light_DarkActionBar`, as on Android.** 2026-12-25, :=GPL-parallel::P8=:, dine-atl 60258d97.

### ATL-270

**A Configuration's layout direction was always left-to-right; it follows the locale.** 2026-12-25, :=GPL-parallel::P8=:, dine-atl 60258d97. What a
right-to-left configuration does to ATL's layouts is unchecked (:=bug-tracker::ATL-17=:).

### ATL-125

**`Path.isConvex` always answered false.** 2026-12-25, :=GPL-parallel::P8=:, dine-atl 239b25b3.

### ATL-423

**`BitmapFactory` ignored `Options.inSampleSize`.** 2026-12-25, :=GPL-parallel::P8=:, dine-atl 239b25b3. The whole picture is still decoded first,
so only the result is smaller.

### ATL-123

**On gsk a translucent FILL_AND_STROKE paint with a shader or a blend mode blended twice under the stroke.** 2026-12-25, :=GPL-parallel::P8=:,
dine-atl 239b25b3 (`CanvasTest#testFillAndStrokeCoversOnce`).

### ATL-183

**`LeadingMarginSpan.LeadingMarginSpan2` was missing, so Gravity Defied's "Installed mods" ended the app.** 2026-12-25, :=GPL-parallel::P8=:, dine-atl 7888acf0.

### ATL-269

**Keyframes in XML animators were ignored.** 2026-12-25, :=GPL-parallel::P8=:, dine-atl 7888acf0: AOSP's `AnimatorInflater`.

### ART-28

**A lambda whose interface has a default method could keep its class loader alive from a boot class.** 2026-12-25, :=GPL-parallel::P8=:,
dine-art c4bfcb67: `LambdaProxy` written anew, no static names a loader (`dine-0012-lambda`).

### ATL-308

**`AssetManager.getLocales` leaked the array androidfw's C API returns.** 2026-12-25, :=GPL-parallel::P8=:, dine-atl a42af2a9.

### ATL-62

**`tools/dine dbg attach` couldn't attach to a gtk ATL that hung before its window had a width.** 2026-12-25, :=GPL-parallel::P8=:, dine-atl 64374330: the
`prctl` comes at startup when `ATL_DBG_AGENT` is set; read, not run.

### ATL-174

**`ACTION_INSTALL_PACKAGE` returned its result whether or not the app asked.** 2026-12-25, :=GPL-parallel::P8=:, dine-atl 64374330; read, not run.

### ATL-180

**A package named `..` or `.staging` was installed outside its own folder; such names are refused.** 2026-12-25, :=GPL-parallel::P8=:, dine-atl 64374330;
read, not run.

### ATL-212

**A SENDTO link to the host lost its extras.** 2026-12-25, :=GPL-parallel::P8=:, dine-atl 64374330 (`ResolutionTest#testASendToLinkCarriesTheExtras`).

### ATL-219

**A file copied for the host was replaced while the host might hold it; each share and open has a folder of its own.** 2026-12-25, :=GPL-parallel::P8=:,
dine-atl 64374330.

### ATL-220

**`intent_serialize` and `intent_deserialize` left local references.** 2026-12-25, :=GPL-parallel::P8=:, dine-atl 64374330.

### ATL-349

**Closing a gtk window ran no app end.** 2026-12-25, :=GPL-parallel::P8=:, dine-atl 64374330.

### ATL-71

**`ScrollView.setFillViewport` did nothing, and `HorizontalScrollView` skipped its default style.** 2026-12-25, :=GPL-parallel::P8=:, dine-atl d415a88d
(`ContainersTest#testScrollViewFillsItsViewport`).

### ATL-317

**`AutoCompleteTextView.setFrame` called `layout()`.** 2026-12-25, :=GPL-parallel::P8=:, dine-atl d415a88d: AOSP's.

### ATL-357

**A gtk Spinner's drop-down row could stay drawn as disabled.** 2026-12-25, :=GPL-parallel::P8=:, dine-atl d415a88d: binding a row clears it. Never reproduced.

### ATL-418

**`View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR` had no effect.** 2026-12-25, :=GPL-parallel::P8=:, dine-atl 16efe935 (`SystemUiTest#testLightStatusBarFlag`).

### ATL-61

**On WSLg the gtk build wrote an uninitialised screen size into the config at startup.** 2026-12-25, :=GPL-parallel::P8=:, dine-atl 16efe935: a size comes only
from a real monitor; read, not run on WSLg.

### ATL-107

**On gtk a sans span used fontconfig's "sans", not GTK's font.** 2026-12-25, :=GPL-parallel::P8=:, dine-atl 16efe935; looked at.

### ATL-111

**Unchecked: a capped gtk TextView may show part of line max+1 in its bottom padding.** 2026-12-25, :=GPL-parallel::P8=:, dine-atl 16efe935: it is clipped; looked at.

### ATL-168

**gtk's key codes followed the first layout's keyvals, Android's the key's position.** 2026-12-25, :=GPL-parallel::P8=:, dine-atl 16efe935: a table by position; run with
a French layout.

### ATL-318

**gtk's edit handlers reached a field's wrapper without a check.** 2026-12-25, :=GPL-parallel::P8=:, dine-atl 16efe935.

### ATL-192

**gtk: a ScrollView's scroll offset and its drawn rows could disagree.** 2026-12-25, :=GPL-parallel::P8=:, dine-atl 16efe935: not reproduced with the new
`widgets.c`; its steps ran in the debugger and in 3 fresh starts, 9 reads of adjustment, rows and `mScrollY` agreed. No real pointer was tried.

### ATL-338

**SharedPreferences change listeners were never called.** 2026-12-25, :=GPL-parallel::P8=:, dine-atl 1525b197
(`PreferencesTest#testListenersHearOfEachChangeOnTheMainThread`).

### ATL-363

**`Instrumentation.newActivity` threw a `NullPointerException`.** 2026-12-25, :=GPL-parallel::P8=:, dine-atl 1525b197 (`StartSyncTest`).

### ATL-354

**`Service.startForeground` never posted its notification.** 2026-12-25, :=GPL-parallel::P8=:, dine-atl 1525b197: it does, and the notification goes with the service
(`settings:notifications`).

### ATL-76

**JobScheduler kept a finished job pending, and a reused JobInfo could start twice.** 2026-12-25, :=GPL-parallel::P8=:, dine-atl 1525b197 (`JobSchedulerTest`).

### ATL-100

**`JobScheduler.enqueue` returned `RESULT_SUCCESS` and scheduled nothing.** 2026-12-25, :=GPL-parallel::P8=:, dine-atl 1525b197 (`JobSchedulerTest`).

### ATL-351

**gtk's `ongoing_notifications` table was changed outside the mutex.** 2026-12-25, :=GPL-parallel::P8=:, dine-atl 1525b197; read, not run.

### ATL-353

**A media notification with no `MediaSession` exported a NULL MPRIS player.** 2026-12-25, :=GPL-parallel::P8=:, dine-atl 1525b197; read, not run.

### ATL-85

**Debug output on every run.** 2026-12-25, :=GPL-parallel::P8=:, dine-atl 16efe935 (the GTK warning), 1525b197 (`SystemProperties`).

### ATL-361

**`PackageManager.getApplicationIcon(ApplicationInfo)` threw for an app without an icon.** 2026-12-25, :=GPL-parallel::P8=:, dine-atl cd90e535
(`PackageManagerTest#testAnAppWithoutAnIconGetsTheDefaultOne`).

### ATL-226

**`PathPermission` was not in `PackageCodec.CLASSES`.** 2026-12-25, :=GPL-parallel::P8=:, dine-atl cd90e535: the registry's format is version 6.

### DINE-5

**Dine's bundle carried dine-atl's AOSP code without the notices that Apache 2.0 asks for.** 2026-12-25, :=GPL-parallel::P12=:: `licenses/Notices.txt` from `apps/Dine/notices.list`.

## Discarded

### ATL-87

**An iOS Switch's thumb can't be dragged.** A tap toggles the switch.
- State: discarded (2026-11-09, the user: "doesn't make sense, too hard"); not to be implemented.
- Where: `dine-atl/src/backends/ui/uikit/view.m` (the `UISwitch` node).

### TOOL-48

**The unit test `test_run_row_fails_when_atl_ends_itself` can fail under load.**
- State: discarded (2026-12-25): the same defect as :=bug-tracker::TOOL-34=:, whose entry has its facts.

### TOOL-50

**`settings:notifications` (gtk) lost the last `desktop: close 4` now and then: the fake desktop died with the app.** Fixed
2026-12-25, dine-atl c3943c30: it is the app's parent now and ends after the bus has passed on everything.

### TOOL-59

**app-code ran a test on every target, also where it can't check anything.** Fixed 2026-12-29: a `targets` file beside a suite's manifest
names the builds it runs on.

### TOOL-40

**`screen:immersive-ios` activated right after a log wait, with no wait for the screen.** Fixed 2026-12-29, dine-atl ff7f3b5d: the row waits for
"windowed" on the screen before it taps it.

### ATL-236

**`AES/CBC/PKCS5Padding` with a keystore key throws `NullPointerException`.** Discarded 2026-12-29: Android does too (Conscrypt declines a key
without a format, Bouncy Castle takes it and finds no bytes); `KeyStoreTest#testPkcs5PaddingTakesNoKeystoreKey` stays as it is.
