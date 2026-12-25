<!-- SPDX-License-Identifier: MIT -->
# Behaviour spec: upstream ATL updates to build

What to build for the upstream ATL changes `d658957d..2db81583`, as the merge decisions for Dine
settle them. It replaces reading upstream: whoever implements from it reads no upstream diff,
source or history. The clean-room rules are in `README.md`, "Clean room".

Android names are AOSP's. AOSP code from any release (15 and newer included) is fine when it
helps and builds and runs on our ART and libcore. Apps see `SDK_INT` 29. What this spec says AOSP
does was read at `android-security-10.0.0_r75`, the tag dine-art's ART is on.

## Rules for every area

- Where AOSP has the code, take AOSP's from the release that fits (any), keep
  its notice, name the tag in its header and list it in `dine-atl/licensing/AOSP.md`.
- A stub gets AOSP's implementation when that is small and its dependencies exist in our tree.
  Otherwise it stays a stub and gets a `general-todo` code.
- Several apps share one VM: no process-wide app or `Context` statics, per-app state hangs off the
  app, and one app cannot read another's private data.
- A new native called from shared Java exists in every build (gtk, headless, iOS). Platform code
  goes behind a backend slot, implemented in every backend, with no JNI in a backend and no gtk or
  glib outside the desktop build.
- Natives call Java through our generated wrappers: an entry in `src/jni_calls/jni_calls.list` and its
  `jc_*` call (`doc/QuickHelp.md`). No raw JNI lookups and no export annotations. After any change
  to that list or to C that calls Java, `tools/dine test unit` passes.
- A file whose header says `From <AOSP path> at <tag>, unmodified.` stays AOSP's text: a change it
  would need goes to its callers (`notes/decisions.md`), e.g. `UtteranceProgressListener`.
- `PackageCodec` persists package rows as `Parcel` bytes; its `PARSE_VERSION` and `FIELDS_HASH`
  rules (in `PackageCodec.java`) and `CodecTest#testFieldsHash` keep holding after any `Parcel`
  change. A change to the bytes `Parcel` writes for those rows is a change to that format.
- Every new test is found by its suite (framework tests from the test APK's dex, native tests by a
  `test()` in `meson.build`, interpreter scenarios as modules of `tests/interpreter/`), gets its
  expectation entry through `--update-expectations` (`tests/harness/README.md` "Baselines"), and
  was seen failing without the change it guards. Suites that take `--one-vm` run with it too.

"Expected to hold" lists behaviour our tree is believed to have already. Nobody has run it: check
each, and build what is missing.

## Views and drawable state

### Build

- `View.setSelected`, `setActivated` and `setHovered`, with `isSelected`, `isActivated`,
  `isHovered`, `onHoverChanged` and the `dispatchSet*` methods of `View` and `ViewGroup`, as in AOSP,
  beside the pressed state.
- `onCreateDrawableState`, `mergeDrawableStates`, `getDrawableState`, `refreshDrawableState` and
  `drawableStateChanged` as in AOSP. `setEnabled` refreshes the state.
- `duplicateParentState`, from layout XML or `setDuplicateParentStateEnabled`:
  `ViewGroup.drawableStateChanged` refreshes those children.
- `TextView` gives its drawable state to its compound drawables (left, top, right, bottom).
- `ViewGroup.LayoutParams` carries no gravity or weight; only container subclasses do. On gtk a
  widget fills whatever the layout gives it.
- `ViewGroup.addViewInLayout` with a child detached by `detachViewFromParent` reattaches that child,
  with no duplicate. `Gallery` depends on this.
- `View.layout` called from an `OnLayoutChangeListener`, on the notified view or an ancestor still
  in layout, does not crash. The new bounds read back at once, and gtk shows them by the next
  frame.
- `ViewConfiguration.getScaledVerticalScrollFactor` and `getScaledHorizontalScrollFactor`: AOSP's
  `config_verticalScrollFactor` and `config_horizontalScrollFactor` (both 64 dp), scaled by density.
- `LayoutTransition.setAnimateParentHierarchy` is accepted.
- `Drawable.applyTheme`, `Drawable.canApplyTheme` and `ConstantState.canApplyTheme` on the base
  classes. Theming of `GradientDrawable` is not part of this.
- `Drawable.isAutoMirrored` returns false.

### Expected to hold

- Touches follow AOSP's `ViewGroup.dispatchTouchEvent`: siblings front to back, interception with
  a cancel to the old target, `requestDisallowInterceptTouchEvent`, the clickable and long-clickable
  rules, long press. `MotionEvent.offsetLocation` moves every pointer. Invisible views take no
  input.
- A non-clickable `Button` does not consume touches. The gtk widgets behind `EditText`, `Button`,
  `SeekBar`, `ScrollView`, `Spinner` and `WebView` still receive input.
- `TextWatcher`s and the editor-action listener of an `EditText` are called.
- `PopupWindow` outside-touch, focusable, touch-modal and dismiss-listener behaviour is AOSP's,
  and no native reference keeps a closed popup or a discarded text field alive.
- `MenuItem.setOnMenuItemClickListener` works in a `PopupMenu`.
- `View.hasFocus` is true when the view or a descendant has focus.
- `AlertDialog.setView` and `AlertDialog.Builder.setView` show the view.
- `CompoundButton` has the checked state in its drawable state, refreshed by the user's tap and by
  `setChecked`.
- `ImageView` passes its drawable state to its image, also when the image is set.
- `TextView` applies its `ColorStateList` for the current state, and `getCurrentTextColor` returns
  that colour.
- `StateListDrawable` copies from the drawable cache keep separate states.

### Acceptance

- framework `graphics`: drawable state with selected, activated, hovered and
  `duplicateParentState` (from XML and from the setter), and the four compound drawables of a
  `TextView`; `refreshDrawableState` updates `getDrawableState` and invalidates.
- framework `input`: a `ListView` selection shows in the selected row's drawable state.
- interpreter scenario `views-state`, headless and `--gtk`: a view tree whose pressed, selected and
  activated states show in its drawables.
- interpreter `--gtk`: a `layout_gravity` child in a `FrameLayout` and in a `LinearLayout` lands
  where its container puts it; an `OnLayoutChangeListener` that calls `child.layout()` neither
  crashes nor loops, and the new bounds read back at once.
- framework: the scroll factors, `setAnimateParentHierarchy`, `applyTheme`, `canApplyTheme`,
  `isAutoMirrored`, `View.ROTATION` and `View.setZ` answer as above.
- Each "Expected to hold" item has a framework or interpreter test.

## Content providers, IPC, sync

### Build

- Every provider lookup in this area (`call`, `applyBatch`, the `ContentResolver` overloads, sync)
  is among the calling app's providers, and an unknown authority throws `IllegalArgumentException`
  where AOSP does.
- AOSP's `ContentProvider.PipeDataWriter` and `openPipeHelper`.
- `ContentProvider.call` in both forms, `ContentResolver.call` by `Uri` and by authority, and
  `ContentProviderClient.call`.
- `applyBatch` with AOSP's `ContentProviderOperation` and `ContentProviderResult`, the full
  builder included. `ContentValues.putObject` (API 30) is not added until a consumer needs it.
- `Uri` is parcelable in AOSP's format: `Uri.CREATOR` and `Uri.writeToParcel`, through a `Parcel`
  and through `readParcelable(null)`, which `UriPermission` uses.
- `Parcel` reads past the end return zero or null. `readException` with nothing written means no
  exception.
- `Binder.transact` reaches `onTransact`, with the data rewound before and the reply after.
  `queryLocalInterface` returns the owner for the binder's own descriptor. The signatures throw
  `RemoteException`.
- `ContentResolver.requestSync` throws `IllegalArgumentException` for null extras. It binds the
  calling app's `android.content.SyncAdapter` service (among several, the one whose sync-adapter
  metadata matches the authority and account type) with its real `ComponentName`, runs
  `onPerformSync` on the adapter's thread with the account, the extras, the authority, a
  `ContentProviderClient` when the provider exists and a `SyncResult`, then unbinds. Errors are
  logged, not thrown to the caller. `SyncResult` and `SyncStats` are AOSP's.
- `AbstractThreadedSyncAdapter` has AOSP's public API: both constructors, `getContext`,
  `getSyncAdapterBinder`, the abstract `onPerformSync`, `onSyncCanceled` in both forms,
  `onSecurityException` and `onUnsyncableAccount`.
- `notifyChange` with `syncToNetwork` behaves like the two-argument form.
- Automatic and periodic sync stay stubs with a `general-todo` code: `getMasterSyncAutomatically` is
  true, `getIsSyncable` is 1, `getSyncAutomatically` is false, and the setters and `addPeriodicSync`
  do nothing.
- The stand-in for Google Play Services reports exactly one signature, Google's: the package's own
  signatures are replaced, not added to.

### Expected to hold

- Callbacks registered with `Activity.registerActivityLifecycleCallbacks` get
  `onActivityPostCreated`, `PostStarted`, `PostResumed`, `PrePaused`, `PreStopped` and
  `PreDestroyed`. AndroidX drives its `Lifecycle` with these.

### Acceptance

- framework `basics`: a `Uri` round trip through `Parcel` and through `readParcelable(null)`; reads
  past the end answer zero or null; `readException` with nothing written returns; `Binder.transact`
  reaches `onTransact` with the data rewound, and `queryLocalInterface` answers the owner.
- framework `intents` or `system`: `call` in every form; `applyBatch` with a failing operation;
  an unknown authority throws `IllegalArgumentException`; `PipeDataWriter` through
  `openPipeHelper` reads back what it wrote; `requestSync` reaches `onPerformSync` with the account,
  extras, authority and client, and null extras throw; with `--one-vm`, one app's lookup does not
  find another app's provider.
- framework `lifecycle`: the `Post` and `Pre` callbacks, in AOSP's order.
- The stand-in for Google Play Services reports one signature.

## Stubs, assets, bitmaps, media, gtk native code

### Build

- `AssetManager`'s seek maps AOSP's whence (0 current, -1 start, 1 end) to `SEEK_*`, so `mark`,
  `skip` and `reset` on an `AssetInputStream` read the right bytes.
- `openAssetFd` of a missing path throws `FileNotFoundException`.
- `Bitmap.getGenerationId` differs between bitmaps and changes when the pixels change, including a
  native draw into `Canvas(Bitmap)`. Ids come from one process-wide atomic counter.
- `MediaCodec` output buffers hold at least 16 KiB (Opus voice notes).
- `MediaSession.Callback` has every method of AOSP's, each with an empty default, so an app's
  subclass compiles and links against the full API. The gtk media-controls native calls only the
  methods it already calls. `onSetRating` brings `android.media.Rating` in under the stub rule.
- gtk, `ALooper_addFd` on the main looper: the callback fires with the `ALOOPER_EVENT_*` flags,
  returning 0 removes the descriptor, and so does `ALooper_removeFd`. Without a callback it returns
  -1 and never ends the process.
- gtk, Vulkan on a `SurfaceView`: `VK_KHR_surface` is enabled, `currentExtent` is the window's size,
  and the identity, 90, 180 and 270 transforms are supported, also when the create, destroy and
  capability functions come from `vkGetInstanceProcAddr`. Checked by build only: no test app
  uses Vulkan.

The calls below must exist, since apps crash without them. Each follows the stub rule; the last
column is the least it may answer as a stub.

| Call | Least answer |
|---|---|
| `Context.registerReceiver` with permission, handler and flags | as the two-argument form |
| `Geocoder(Context, Locale)` | constructs |
| `BitmapDrawable(Resources, InputStream)` | decodes the stream |
| `Debug.getRuntimeStat` | a non-null string |
| `CheckedTextView.getCheckMarkDrawable` | null |
| `SingleLineTransformationMethod` | AOSP's |
| `android.transition.AutoTransition` | AOSP's |
| `Icon.createWithResource`, `createWithBitmap`, `loadDrawable` | non-null objects |
| `PowerManager.WakeLock.release(int)` | as `release()` |
| `Bitmap.getDensity` | `DENSITY_DEFAULT` |
| `Typeface.create(Typeface, int weight, boolean italic)` | the given typeface, or the default |
| `DateUtils.getRelativeDateTimeString` | AOSP's |
| `View.ROTATION` | maps to `setRotation` and `getRotation` |
| `Environment.isExternalStorageEmulated(File)` | false |
| `View.setZ` | accepted |
| `android.view.animation.RotateAnimation` | AOSP's |
| `android.util.SizeF` | AOSP's |

### Expected to hold

- `ViewConfiguration.getScaledEdgeSlop`, the `WindowInsets` system-gesture, mandatory-gesture and
  tappable-element getters, the four-argument `SurfaceView` constructor, `Toast.setDuration` and
  `PopupWindow.showAsDropDown(View)`.
- `LocationManager.getAllProviders` agrees with `getProviders`.
- `Location.distanceBetween` computes on the WGS84 ellipsoid.

### Acceptance

- framework: `AssetInputStream` `mark`, `skip` and `reset`; `openAssetFd` of a missing path;
  `getGenerationId` across two bitmaps, after `setPixel` and after a native draw into
  `Canvas(Bitmap)`; `getDensity`; a `MediaCodec` output buffer of at least 16 KiB; a
  `MediaSession.Callback` subclass that overrides nothing; every row of the table above with its
  least answer; `getAllProviders` and a known `distanceBetween`.
- `test native --gtk`: `ALooper_addFd` with a callback (fires with `ALOOPER_EVENT_INPUT`, 0 removes
  it), `ALooper_removeFd`, and no callback answering -1 with the process alive.
- Vulkan: both Linux builds and the iOS build compile; nothing runs it.

## Fragments

### Build

- AOSP's `android.app` fragment stack replaces our stubs: `Fragment`, `FragmentManager`
  (`FragmentManagerImpl`), `FragmentTransaction`, `BackStackRecord`, `FragmentController`,
  `FragmentHostCallback`, `FragmentContainer`, `FragmentBreadCrumbs`, `FragmentState`,
  `FragmentManagerState` and what they need.
- Our `Activity` owns a `FragmentController` and makes AOSP's dispatch calls at the matching
  points of its own lifecycle: create, start, resume and so on, `execPendingActions`, Back popping
  the back stack, `onSaveInstanceState`.
- A part that needs what we lack (loaders, `onMultiWindowModeChanged`) is trimmed and recorded in
  `licensing/AOSP.md`.
- `Fragment.requestPermissions` and `Fragment.instantiate`, through the app's class loader, keep
  working.

### Acceptance

- framework `lifecycle`: add, replace, Back popping the back stack, a fragment added after resume
  reaching resumed, `Fragment.instantiate` of an app class, a permission result reaching the
  fragment.

## Settings screens

### Build

- AOSP's `android.preference` package, all 25 files, and
  `com.android.internal.widget.PreferenceImageView`, replacing our hand-written files.
  `PreferenceActivity` and `PreferenceFragment` sit on the fragment stack above.
- `VolumePreference` and `SeekBarVolumizer` use our `AudioManager`, `RingtonePreference` our
  `RingtoneManager`. A call either lacks stays and gets a `general-todo` code.
- The `preference*.xml` layouts in `res/framework-res` stay as they are. AOSP's
  `preference_list_content_single.xml` is added, and `framework-res.apk` and
  `com.android.internal`'s `R` and `Manifest` are regenerated with
  `-Dregenerate_framework_res=true`. No public `android.R` id may move.
- A row click in a `ListActivity` calls `onListItemClick`.

### Expected to hold

- `AlertDialog.setMessage(null)` clears the message, and a button with null text is hidden.

### Acceptance

- framework `controls`: a `PreferenceActivity` built from XML without headers, with checkbox, list
  and edit preferences; values persisted to the default shared preferences; a click toggling a
  checkbox; a dependency disabling its dependent; a `PreferenceFragment` in a plain activity; a
  `ListActivity` row click; `AlertDialog.setMessage(null)`.
- interpreter `--gtk`: a settings screen shown and a checkbox tapped.
- The regenerated `framework-res.apk` moves no public `android.R` id (`res/values/public*.xml`
  against the R class before and after).

## Accounts

### Build

- AOSP's public API: `AccountManager`, `Account` with its `CREATOR`, `AccountManagerCallback`,
  `AccountManagerFuture`, `OnAccountsUpdateListener` and `Context.ACCOUNT_SERVICE`.
- One manager per app, over a per-device store that every build already has (the keystore of none,
  desktop Linux and iOS, or another one). New native code only if no existing store fits, then in
  every backend. The `system` slot's keystore is keyed by package and alias and cannot list across
  packages, so accounts other apps may see can need a new store call.
- Visibility is AOSP's on one device: the account's authenticator package owns it, and another
  app sees it per AOSP's rules as far as our package manager answers them. `getPassword` and auth
  tokens are for the owner only.
- Accounts last as long as the store keeps them (the none keystore only while the process runs).
  `addAccountExplicitly` fails for an existing account. Passwords, user data, auth tokens, listing
  by type and package, visibility, asynchronous `removeAccount` and account-change listeners work as
  in AOSP.
- `hasFeatures` follows the stub rule; as a stub its future answers false.

### Acceptance

- framework `system`: add, list by type, user data, password, `removeAccount`'s future, a listener
  called on change, a second `addAccountExplicitly` failing, `Account` through a `Parcel`,
  `hasFeatures` answering false; with `--one-vm`, one app cannot read another's password.

## Speech

### Build

- AOSP's `TextToSpeech` public API, with our own implementation: `OnInitListener`,
  `UtteranceProgressListener` (`onStart`, `onDone`, `onError`), `OnUtteranceCompletedListener`,
  `speak` with `queueMode`, with or without params, `stop`, `shutdown`, the language calls,
  `getVoice` and `getDefaultVoice`.
- The media backend slot gets speech calls with three backends: desktop Linux (`libspeechd`, a
  dependency of the desktop build only; `speech-dispatcher` is the daemon it talks to), iOS
  (`AVSpeechSynthesizer`) and none, where init fails and `OnInitListener` gets `ERROR`.
- A shared service posts callbacks to the app's main looper, keeps no global tables, honours
  `queueMode` (`QUEUE_FLUSH` clears that app's queue) and closes the app's connection when the app
  ends.
- iOS speech follows the audio session policy of the media slot, and nothing waits on UIKit's
  thread.
- Desktop Linux bounds the connection attempt, by a timeout or with autospawn off, since `spd_open`
  without autospawn hangs. A failed open answers `ERROR` to the listener within 5 s.

### Acceptance

- framework `media`: init on headless answers `ERROR` to the listener; on `--gtk` an answer within
  5 s; `speak`, `stop` and `shutdown` don't throw after a failed init.
- `test native`: the shared speech service against a test backend: `QUEUE_FLUSH` clears the app's
  queue, `QUEUE_ADD` appends, start, done and error reach the app's looper, and the app's end
  closes its connection.
- By hand: speech heard on gtk (WSLg) and on the phone.

## Rewrite

The run that builds this spec (`../done/ATL-clean-18-12-26.md`) also rewrites, whole, each file its items
touch that holds upstream lines not found in AOSP: the rule and the list are in `rewrite/areas.md`,
each area's interface spec in `rewrite/<area>.md`.

- Where AOSP's file of some release can replace ours, take it whole (any release, newer ones
  included), keep its notice and name the tag; else write the file new against the interface spec.
- Refactoring and optimising are welcome, AOSP's classes included; the interface in the area's
  spec stays, and nothing regresses (the suites decide).
- The author of a file never sees any part of its old text.

## Not taken

- Upstream's generated upcall layer and its export annotations: our own generated wrappers
  (:=general-todo::ATL-268=:) do that job.
- `CookieManager` keeps its current refusal, with a `general-todo` code.
