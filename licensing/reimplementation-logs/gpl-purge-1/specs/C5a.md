<!-- SPDX-License-Identifier: MIT -->
# C5a: the Application class

Targets: 1, added during the run: C5's AssetManager follows AOSP for resource id 0, and the app
icon lookup at each gtk start must then treat icon 0 as AOSP does. API from `javap` on the gtk
build's `hax.jar`; AOSP visibility at `android-security-10.0.0_r75`. Test rows:
`dine-atl/tests/{framework,interpreter}/expectations/<target>.tests.txt`. Current state, not
required: where a Kind or API line differs from AOSP, the rewrite may take AOSP's form, unless a
Behaviour item names a caller or test that needs ours.

## `src/api-impl/android/app/Application.java`

**Kind.** `public class android.app.Application extends android.content.ContextWrapper implements
android.content.ComponentCallbacks2`, with two public nested interfaces: `ActivityLifecycleCallbacks`
(API 29's, with the `default` `onActivityPre*` and `onActivityPost*` methods around each of
`Created`, `Started`, `Resumed`, `Paused`, `Stopped`, `SaveInstanceState`, `Destroyed`) and
`OnProvideAssistDataListener`.
**AOSP.** `core/java/android/app/Application.java`, every tree; the `Pre` and `Post` callbacks from
`android-security-10.0.0_r75` on.
**API used by other files.**
(a) `public Application()`; `onCreate`, `onTerminate`, `onConfigurationChanged`, `onLowMemory`,
`onTrimMemory`, `registerComponentCallbacks`, `unregisterComponentCallbacks`,
`registerActivityLifecycleCallbacks`, `unregisterActivityLifecycleCallbacks`,
`registerOnProvideAssistDataListener`, `unregisterOnProvideAssistDataListener`,
`public static String getProcessName()`.
Made by `atl/ATLLoadedApp.java` `getApplication()`: the manifest's class by reflection through its
no-arg constructor, else `new Application()`, then `ContextWrapper.atl_attach_base_context`; until
then the base context is null. `ATLLoadedApp` calls `onConfigurationChanged` when the night mode
changes. Apps reach it as `getApplication()` and `getApplicationContext()`.
(b) Not AOSP's, kept:
- `public long native_window`: written by `ATLLoadedApp.start(long)`, read by
  `ATLLoadedApp.getNativeWindow()`.
- `ActivityLifecycleCallbacks[] collectActivityLifecycleCallbacks()`, package-private (AOSP has
  the name, private, returning `Object[]`): `app/Activity.java` 2 (C9's target, compiled against it
  until then), which walks the result at each lifecycle step. It returns a new array of the
  registered callbacks in registration order, or an empty one, so a callback may register or
  unregister while the array is walked.
- `String get_app_label()`, package-private: `app/NotificationManager.java` 1 (C10's target) and C.

**Called from C.** `src/jni_calls/jni_calls.list` lists `android.app.Application`'s
`get_app_icon_path`, `get_app_icon_paintable`, `get_app_label`, `get_supported_mime_types`; their
wrappers take their signatures from the compiled class. `src/main-executable/main.c` (gtk build)
calls `get_app_icon_path` at every start (the window icon), and the other three under `--install`
(the desktop entry). None may leave an exception pending: `main.c` exits on one.
- `private String get_app_icon_path()`
- `private long get_app_icon_paintable()`
- `String get_app_label()`
- `String get_supported_mime_types()`

**Natives.** None.
**Tests.** Framework `basics`, both Linux targets:
`LifecycleCallbacksTest#testCallbackOrderOnPause`, `#testCallbacksSurroundTheLifecycle`.
Interpreter, gtk: every row (39): each start asks for the icon path, and a logged exception fails
a row; C5 left them failing for that reason, and this area brings them back. `config:night`,
`config:night-480`, `config:plain` (headless): the Application and the
`ComponentCallbacks` the windows APK registers on it hear the night mode change. The dialog and
widgets APKs also register `ComponentCallbacks` on their Application.
**Behaviour beyond AOSP.**
- `get_app_icon_path()`: the path inside the APK of the app's icon, as `getString` gives the value
  of the resource that `get_atl_loaded_app().pkg.applicationInfo.icon` names. Icon 0 means no icon
  (AOSP's meaning) and is not looked up; an id that does not resolve counts as no icon too. With no
  icon, the path of the framework's `android.R.mipmap.sym_def_app_icon`. A path that ends in `.xml`
  (an adaptive or vector icon) gives null, and `main.c` then draws `get_app_icon_paintable()`. No
  case throws or logs a stack trace.
- `get_app_icon_paintable()`: the paintable handle (the `Drawable` paintable API) of the drawable
  `getPackageManager().getApplicationIcon(applicationInfo)` returns.
- `get_app_label()`: the app's label in AOSP's `PackageItemInfo.loadLabel` order: the manifest's
  non-localized label, else the string of `applicationInfo.labelRes` when it is not 0, else the
  package name. It does not throw for a label id 0.
- `get_supported_mime_types()`: the value of the desktop entry's `MimeType` key. For every activity
  of `get_atl_loaded_app().pkg` (`PackageParser.Activity`), each of its intent filters
  (`PackageParser.IntentInfo`), and each data scheme in it but `http` and `https` (a desktop entry
  can't claim only some hosts), `x-scheme-handler/<scheme>;`, concatenated in that order; null
  when there is none.
- `getProcessName()`: the package name, `ActivityThread.currentPackageName()`; `android:process`
  is ignored.
- `onConfigurationChanged`: hands the configuration to every registered `ComponentCallbacks`, as
  AOSP does. `onLowMemory` and `onTrimMemory` may dispatch as AOSP's do; nothing here calls them.
- Both callback lists may be changed from any thread, and a callback may change them while it is
  being called.
- `OnProvideAssistDataListener`: kept as AOSP keeps them, or ignored; there is no assist here.
