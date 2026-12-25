<!-- SPDX-License-Identifier: MIT -->
# Rewrite areas of ATL-clean-18-12-26

The clean-room run `../../done/ATL-clean-18-12-26.md` builds `../future-dirty-ATL-upstream-spec.md` and
rewrites, whole, every dine-atl file the spec's items touch that holds upstream lines not found in
AOSP. This file lists those files (the targets), groups them into areas, and says which spec items
each area builds. `<area>.md` beside it is the interface spec of each area's targets.

## Target rule

A dine-atl file is a target when a spec item needs it edited and its row in
the inventory (`../inventory.py`) regenerated 2026-12-18 at dine-atl `c0805798` (not committed:
the committed `../dine-atl-files.tsv` is the 2026-12-14 one; the run's end regenerates it) has `upstream_not_in_aosp`
over 0 and a category other than `aosp_identical`, `aosp_clean`, `ours`, `ours_no_signal`,
`ours_review_cut`, `ours_review_jni`, `ours_aosp`, `generated`. Docs, tests and binaries stay out
(`upstream_doc`, `upstream_test`, `upstream_binary`). Which files the items need was read from the
code on the dirty side; a file needed only if an "Expected to hold" item fails is not a target.

Each target is written new, without its old text: AOSP's file of any release where that file
replaces ours, else new code against the interface spec. 72 targets, 4,817 upstream lines not in
AOSP (2026-12-18 inventory); C5a added one during the run: 73 targets, 4,843 lines.

## Areas

Serial, in this order. An area's targets stay hidden until the area starts; a later area edits an
earlier area's targets like any other file. A spec item belongs to the area where all the files it
edits are written.

| Area | Title | Targets | Upstream lines not in AOSP | Spec items |
|---|---|---|---|---|
| C2 | build file | `meson.build` | 10 | none; later areas add their sources and tests to it |
| C3 | Context and the app object | `Context`, `ContextImpl`, `ATLLoadedApp` | 494 | `Context.registerReceiver` with permission, handler and flags |
| C4 | small stubs | `Geocoder`, `BitmapDrawable`, `Debug`, `CheckedTextView`, `Icon`, `PowerManager`, `Typeface`, `DateUtils`, `Environment`, `SizeF`, `Transition`, `view/animation/Animation` | 223 | the stub table's rows for these classes; `SingleLineTransformationMethod`, `AutoTransition`, `RotateAnimation`; Expected: `LocationManager.getAllProviders`, `Location.distanceBetween` |
| C5 | assets, bitmaps, media, gtk natives | `AssetManager.java`, `android_content_res_AssetManager.c`, `Bitmap.java`, `android_graphics_Bitmap.c`, `MediaCodec`, `MediaSession`, `libandroid/looper.{c,h}`, `libandroid/native_window.c`, `backends/loop/glib/loop.c` | 1,174 | seek whence, `openAssetFd` of a missing path, `getGenerationId`, `Bitmap.getDensity`, `MediaCodec` 16 KiB, `MediaSession.Callback` and `Rating`, `ALooper_addFd`/`removeFd`, Vulkan |
| C5a | the Application class | `Application` | 26 | none; added during the run: after C5's `AssetManager`, the app icon lookup must take icon 0 as no icon |
| C6 | Parcel, Binder, providers, sync | `Parcel`, `Binder`, `IBinder`, `Messenger`, `IMessenger`, `ContentProvider`, `ContentResolver`, `ContentProviderClient`, `ContentValues`, `Uri`, `AbstractThreadedSyncAdapter`, `ATLSigHelper` | 798 | the Build list of "Content providers, IPC, sync" |
| C7 | view core | `View`, `ViewGroup`, `Drawable`, `ViewConfiguration`, `LayoutTransition`, `slots/ui.h`, `shared/android_view_View.c`, `backends/ui/gtk/view.c`, `api-impl-jni/views/AndroidLayout.c` | 1,156 | "Views and drawable state" but the `TextView` and `LayoutParams` items; `View.ROTATION`, `View.setZ`; that section's Expected list; Expected: `getScaledEdgeSlop`, the `WindowInsets` getters, `SurfaceView`'s four-argument constructor, `Toast.setDuration`, `PopupWindow.showAsDropDown(View)` |
| C8 | widgets | `TextView`, `Gallery`, `AbsListView`, `ImageView` | 397 | `TextView`'s compound drawables; `ViewGroup.LayoutParams` without gravity and weight (edits the C7 files too); `ImageView.getMaxWidth`, `getMaxHeight` for `PreferenceImageView`; Expected: `ImageView`'s state, `TextView`'s colours |
| C9 | Activity and fragments | `Activity`, `Fragment`, `FragmentManager`, `FragmentTransaction`, `ListActivity`, `LayoutInflater`, `TextUtils`, `PropertyValuesHolder` | 463 | "Fragments"; `ListActivity`'s row click; Expected: the lifecycle `Post` and `Pre` callbacks |
| C10 | settings screens | `Preference`, `PreferenceActivity`, `ListPreference`, `PreferenceManager`, `AudioManager`, `NotificationManager`, `Ringtone`, `RingtoneManager` | 82 | "Settings screens" but the row click; Expected: `AlertDialog.setMessage(null)` |
| C11 | accounts | `AccountManager`, `Account`, `slots/system.h` | 9 | "Accounts"; `Context.ACCOUNT_SERVICE` (edits `ContextImpl`) |
| C12 | speech | `speech/tts/TextToSpeech`, `shared/app.c` | 11 | "Speech" |

Java targets are under `dine-atl/src/api-impl/android/`; the exact paths are in each `<area>.md`.
Why the less obvious ones are in: `Messenger` and `IMessenger` implement or use `IBinder`, whose
`transact` gains `throws RemoteException`; `ContentValues` becomes parcelable for `ContentProviderOperation`;
`LayoutInflater`, `TextUtils` and `PropertyValuesHolder` lack calls AOSP's fragment stack makes;
`AudioManager`, `NotificationManager`, `Ringtone` and `RingtoneManager` lack calls AOSP's preference
package makes; `ContextImpl` maps the account service; `system.h` may take the account store's call;
`AndroidLayout.c` is gtk's side of `View.layout`; `android_graphics_Bitmap.c` answers `getGenerationId`; `app.c` ends the app's speech
connection; `meson.build` registers the native tests and the speech sources, so it goes first.

Each area also hides the JNI headers of its Java targets that have natives
(`src/api-impl-jni/generated_headers/<class>.h`, 15 in all: C3 2, C4 1, C5 4, C7 3, C8 2, C9 1, C10
2). They hold the old classes' private constants; the Linux build writes them anew from the new
classes.

## Upstream files outside the set

655 other dine-atl files hold upstream lines not in AOSP, not counting docs, tests, binaries and
licence texts (the list is the room's
`.cleanroom/upstream-files.txt`). An area that finds it must edit one stops and reports: the dirty
side adds it to a later area with an interface spec, and it is hidden from then on.
