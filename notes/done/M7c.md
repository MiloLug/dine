# :=atl-port::M7c=:: keystore, location with runtime permissions, motion sensors, the Info.plist merge, wallpaper and push

The plan of :=atl-port::M7c=:, done, as written for its run: its paths are those of that run.
Its tasks are in the namespace `M7c` (`notes/README.md`).

Stage :=atl-port::M7c=: of `notes/atl-port.md`: the `system` slot's keystore and its wallpaper and push stubs
(items :=platform-features::12=:, :=platform-features::14=:, :=platform-features::17=:), the `device` slot's location with runtime
permissions and the Info.plist merge (item :=platform-features::5=:; with it Save Image in the share sheet,
:=general-todo::ATL-218=:, and the bundle's languages,
:=bug-tracker::DINE-17=:), and the motion sensors behind iOS's Motion prompt (pressure,
step counter, step detector; item :=platform-features::2=:'s iPhone list). Written for an orchestrated run
(`/orchestrate notes/M7c-keystore-location.md`): one background session per task below, each
starting with no context but this file. A task reads the shared sections (everything before
"Tasks") and its own section. Facts carry their evidence (`path:line`, a command); what nobody
checked is under "Unverified" and is checked by the task that meets it. Paths without a repo
prefix are in the superproject `/static/projects/mine/dine`; `dine-atl/` is the ATL fork
(submodule, branch `dine`); `S` = `dine-atl/src`; `J` = `S/api-impl`.

## Task, in the user's words

- "let's implement M7c"
- On how a user undoes "Deny & don't ask again": "Let's just add a whole dime reset perms button -
  top solution for now, mark at every level as tmp, so it doesn't get settled in for good"
- At the gate: "After I approve the plan, I want you to just write it down and start a
  compeletely independent session in a new win terminal tab, with rc enabled, so I could start the
  orch with a clear context"

## Questions for you (the user's answers, verbatim labels)

1. Location ask: "Per app, Dine asks (Recommended)": Dine shows Android's own question in the app
   ("Allow <app> to access this device's location?"); the answer is kept for that app until it is
   uninstalled. The first time any app is allowed, iOS's prompt for Dine follows once. An app never
   allowed gets nothing.
2. Motion: "In M7c": pressure, step counter and step detector on the iPhone; a second permission
   group (ACTIVITY_RECOGNITION) through the same ask path; CMAltimeter, CMPedometer; the Motion
   usage text; hand checks on the phone.
3. Key types: "AES and HMAC (Recommended)": gtk's set finished (key sizes, list, delete, AOSP's
   spec classes); RSA and EC get a code.
4. Push: "No distributor (Recommended)": on the iPhone and headless apps see no UnifiedPush
   distributor; the Linux desktop keeps today's D-Bus push.
5. Execution: "Orchestrated run (Recommended)".
6. Language: "Follow the phone, one key (Recommended)": `CFBundleAllowMixedLocalizations`;
   if the share sheet stays English on the Spanish phone, `CFBundleLocalizations` with iOS's
   languages (:=M7c::T10=: makes that edit).
7. Undoing a denial: the user's words above: one temporary button in Dine's launcher that clears
   every app's stored permission answers; marked temporary at every level (Swift, the C call, Java,
   the notes, a tracker code naming its replacement: a per-app permissions screen in the
   launcher's app info).

Defaults taken without asking (the user may object at the gate):
8. Info.plist keys in :=atl-port::M7c=:: only its own: `NSLocationWhenInUseUsageDescription`,
   `NSMotionUsageDescription`, `NSPhotoLibraryAddUsageDescription`,
   `CFBundleAllowMixedLocalizations`. Usage strings in English, one sentence each, naming
   "Android apps in Dine". No "Always" location key; `UIFileSharingEnabled`,
   `LSSupportsOpeningDocumentsInPlace`, document types and background modes stay with their
   stages (filesystem proposal, :=atl-port::M8a=:, :=atl-port::M8d=:).
9. Fine and coarse: COARSE when the host allows any accuracy; FINE only with full accuracy (iOS's
   Precise switch on). No temporary-full-accuracy request. Coarse-only apps get the host's fixes
   unfudged; AOSP 10's LocationFudger gets an ATL code.
10. Background location: `ACCESS_BACKGROUND_LOCATION` stays denied and is never asked; an ATL code
    for :=atl-port::M8f=:.
11. Legacy apps (targetSdk < 23): Android 10's permission review: the same per-app question shows
    over their first activity at first launch, for each handled group they declare.
12. A revoke in iOS Settings reads DENIED at the next check; running apps are not ended (Android
    ends them; an ATL code). Location delivery stops and providers report disabled. iOS's "Allow
    Once" falls back to undetermined; the app's next request asks iOS again with no Dine question.
13. gtk: `ATL_UGLY_ENABLE_LOCATION` stays as `desktop-linux`'s host access for location (unset:
    denied, after the question). `RECORD_AUDIO`'s env branch stays until :=atl-port::M7d=:, which moves the
    microphone into the same ask path.
14. Keystore on the phone: "the key survives a relaunch" is checked by hand (the ios target can't
    relaunch inside a row, and a row that reads an earlier row's key breaks `-f`).
15. Keychain items: generic passwords, service `dine.keystore.<package>`, account = alias,
    `kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly`. Uninstall deletes the package's keys and
    grants; so does installing a package that has no registry row (Keychain items may outlive
    Dine's deletion; a stale prefix row-less package must start clean).
16. Keys are non-extractable as on Android (`getEncoded()` null): AOSP 10's provider layout
    (below), because BC's `AES/GCM/NoPadding` without an IV picks a 16-byte IV
    (`dine-art/external/bouncycastle/bcprov/.../symmetric/util/BaseBlockCipher.java:527-529,
    991-998`), Android's keystore 12.
17. The keystore blob keeps today's layout (`[int32 len][algorithm][key bytes]`,
    `AndroidKeyStore.java:65-71`), so gtk's existing keys stay readable; the creation date is slot
    metadata (libsecret attribute, Keychain `kSecAttrCreationDate`, `none`'s map), null for a gtk
    key stored before :=atl-port::M7c=:.
18. Significant motion stays absent on the iPhone (no iOS source chosen); an ATL code.
19. The pressure sensor needs no Android permission, and AOSP 10 gives the step sensors to apps
    targeting 28 or lower without ACTIVITY_RECOGNITION (SensorService `canAccessSensor` at the
    tag). If CMAltimeter or CMPedometer waits for iOS's Motion prompt, starting the sensor shows
    that prompt with no Android question before it.

## Approach

### Runtime permissions (shared Java; no slot of their own)

The grant table stays in shared Java; each group's host access comes from the `device` slot
(`notes/platform-features.md:43-45`).

- Handled groups, one table in a new `J/android/atl/ATLPermissions.java` (the process-wide service
  role, as `ATLClipboard`): LOCATION (`ACCESS_FINE_LOCATION`, `ACCESS_COARSE_LOCATION`; host access
  LOCATION) and ACTIVITY_RECOGNITION (host access MOTION). :=atl-port::M7d=: adds MICROPHONE. Other dangerous
  permissions answer as today (`PackageManager.java:1864-1896`).
- Stored per package in the registry: table `permissions(pkg TEXT NOT NULL, name TEXT NOT NULL,
  flags INTEGER NOT NULL, PRIMARY KEY(pkg, name))`, flags AOSP 10's
  `FLAG_PERMISSION_USER_SET`/`USER_FIXED` plus a granted bit. Created with `CREATE TABLE IF NOT
  EXISTS` beside the others (`ATLRegistry.java:116-126`), schema version unchanged (an older
  build ignores the table). Written only through `ATLInstaller` (the registry's one writer,
  `ATLRegistry.java:23-27`); `ATLInstaller.uninstall` deletes the package's rows in its
  transaction (`ATLInstaller.java:294-325`), and an install with no existing row does too. Read
  per check, no cache: only handled groups query it.
- `checkPermission(perm, pkg)` for a handled permission: requested in the manifest AND stored
  granted AND the host access allows it (FINE: GRANTED; COARSE: REDUCED or GRANTED; MOTION:
  GRANTED). `grantedPermissions` (`PackageManager.java:1923`) follows.
- `Activity.requestPermissions` (`Activity.java:867-889`): not requested in the manifest:
  DENIED; handled groups not granted and not user-fixed: Android 10's question as an
  `AlertDialog` over the activity, one per group, in order (texts and buttons from AOSP 10
  PermissionController: "Allow <b>%1$s</b> to access this device's location?", "Allow only while
  using the app", "Deny", on a repeat "Deny & don't ask again"; the activity-recognition group's
  "Allow"/"Deny"). Answers are stored. Then every requested handled group that is granted (now or
  before) and whose host access is UNDETERMINED gets `device_access_request`; the result waits for
  `atl_upcall_device_access_changed`, posted to the app's main thread. Results come from
  `checkSelfPermission` after the last answer. With no question and no host request the result is
  posted at once, as today (`tests/framework/basics` `PermissionTest` keeps passing). One pending
  host request per kind for the whole VM; every app waiting on it gets the answer; an app that
  ends while waiting is dropped from the list. `shouldShowRequestPermissionRationale` as AOSP 10:
  denied, user-set, not user-fixed.
- The dialog is an `AlertDialog`, so headless answers it with `answer`, gtk with
  `ATL_DIALOG_ANSWERS`, the phone with `activate` (in-process `UIAlertController`,
  `notes/dev-reference.md:98-100`). It doesn't pause the activity (AOSP's is an activity): a note
  beside :=general-todo::ATL-216=:.
- Temporary reset (decision 7): `ATLPermissions` honours a marker file in the prefix
  (`permissions-reset`): at the registry's open and at each handled check, a present marker makes
  `ATLInstaller` delete every row of `permissions`, then the marker. ATL's embedded host exports
  `atl_embedded_reset_permissions(prefix)` (writes the marker; no VM, no JNI, any thread), artbridge
  wraps it as `dine_atl_reset_permissions(prefix)` (`native/artbridge/include/dineart.h`), and
  Dine's launcher (`apps/Dine/Sources/Dine/LauncherView.swift`, not `Dev/`) gets a toolbar menu
  item "Reset app permissions" with a confirmation. UIKit's thread never touches the VM. Each of
  the four layers carries a one-line comment naming the tracker code and that it is temporary.
  iOS's own answer for Dine is not reset (iOS has no API).
- Test hooks (`ATLTestHooks`): scripted dialog answers for framework suites; reset one package's
  grants, so rows don't depend on grants left by earlier runs or by hand.

### `device` slot: access, location, motion

Sketch; the task fixes the exact shapes and records them.
- Access: `enum device_access_kind {DEVICE_ACCESS_LOCATION, DEVICE_ACCESS_MOTION}`,
  `enum device_access {UNDETERMINED, DENIED, REDUCED, GRANTED}`. `device_access_get(kind)`: the
  backend's mirror; may wait for the backend's first answer; never on UIKit's thread (the contract
  of `device_connectivity_get`, `S/slots/device.h`). `device_access_request(kind)`: shows the host
  prompt only when UNDETERMINED and Dine is active; every call ends in exactly one
  `atl_upcall_device_access_changed(kind)` (any thread): at once when not UNDETERMINED or when
  Dine isn't active, else when the prompt is answered or Dine resigns active, whichever is first.
  `none`: GRANTED for both (no host gate; Android grants the permission without the hardware),
  logged once. `desktop-linux`: LOCATION from `ATL_UGLY_ENABLE_LOCATION`, MOTION GRANTED. `ios`:
  LOCATION from CLLocationManager's authorization and accuracy authorization; MOTION from
  CMPedometer's (whether CMAltimeter shares it: :=M7c::T9=:).
- Location: the backend's providers (`ios`: `gps` best accuracy, `network` hundred metres, both one
  CLLocationManager; `desktop-linux`: `gps` and `network` over the location portal at EXACT and
  NEIGHBORHOOD; `none`: none), the host switch (`device_location_enabled`), start/stop per provider
  with interval and distance, the last fix; upcalls for a fix and for the switch. Java adds
  `passive` when any provider exists. The `"xdgportal"` name goes (`notes/atl-port.md:250`).
- Shared C `S/shared/location_service.{h,c}` as `sensor_service.c`: per-app requests; the backend
  runs each provider at the smallest interval any app asks; fixes reach each app through the
  delivery thread (`S/shared/device_delivery.c`), then the listener's Looper; `atl_app_end`
  (`S/shared/app.c:107-115`) drops the app's requests. Today's fan-out of every fix to every
  loaded app on the portal's thread (`LocationManager.java:35-45`) goes.
- `ios` threads: the CLLocationManager is created on the main queue with `dispatch_async` (as
  `vibrator.m:162-175`), never on an app's thread (it dies with its app); its delegate runs there
  and only updates mirrors and calls upcalls. UIKit's thread never waits for an Android thread;
  a first read before the delegate's first callback waits on a condvar off UIKit's thread, as
  `connectivity.m` (`FIRST_PATH_WAIT_S`). Dine's active state comes from
  `UIApplicationDidBecomeActive/WillResignActiveNotification` observers, as `clipboard.m:26-27`.
- Java: `LocationManager` per app, cached in `ATLLoadedApp` beside the other device managers;
  AOSP 10 ports of `Location`, `LocationListener` (four methods), `LocationProvider`, `Criteria`,
  `LocationRequest` where the API needs it; `requestLocationUpdates` overloads (listener + Looper,
  Criteria, `requestSingleUpdate`), `removeUpdates`, `getLastKnownLocation`, `getProviders`,
  `getBestProvider`, `isProviderEnabled`, `isLocationEnabled`, with AOSP 10's `SecurityException`
  and `IllegalArgumentException` texts. `registerGnssStatusCallback` and `GpsStatus` get AOSP 10's
  FINE check; their fake status stays (an ATL code). The PendingIntent variants: an ATL code if not
  built.
- Motion sensors in `S/backends/device/ios/sensors.m`: TYPE_PRESSURE (6, CMAltimeter, hPa),
  TYPE_STEP_COUNTER (19, CMPedometer steps since the first start, as a float),
  TYPE_STEP_DETECTOR (18, one event per step increase), listed only when iOS says available. The
  step sensors' required permission as AOSP 10 SensorService (decision 19).

### `system` slot: keystore, wallpaper, push

- Keystore: the slot stores opaque blobs per package and alias; crypto stays in Java on
  BouncyCastle (`dine-art/Makefile:49-53`, provider 2 in `security.properties:22-29`). Calls name
  a package, so `system.h:8-9`'s "no call names one" and `notes/platform-features.md:455` change:
  `system_keystore_put(pkg, alias, blob, len)`, `_get` (blob and creation time), `_delete`,
  `_aliases`, `_clear(pkg)`.
  - `desktop-linux`: today's libsecret code moved; schema name = the package (the gtk app id,
    `S/main-executable/main.c:640-647`, `AndroidKeyStore.c:11-14`), so existing gtk keys stay
    readable; a `created` attribute.
  - `none`: a map per package in memory for the process; `system: none keystore <call>` once.
  - `ios`: the Keychain (decision 15), SecItem calls on the calling thread.
  - Test hooks: a test keystore (in memory) that gtk rows take, so no row writes the user's login
    keyring or waits on a locked collection; libsecret is checked by hand.
  - Java, AOSP 10's provider layout: `AndroidKeyStoreProvider.install()` adds the KeyStore and
    KeyGenerator provider last (as today, `Context.java:108-112`) and inserts
    `AndroidKeyStoreBCWorkaroundProvider` just before BC with the Cipher and Mac SPIs, restricted
    by `SupportedKeyClasses` to the keystore key classes; keys are `AndroidKeyStoreSecretKey`
    (AOSP 10 class names, `getEncoded()` null). ATL's SPIs delegate to BC with the stored bytes;
    `AES/GCM/NoPadding` encryption without an IV gets 12 random bytes. Transformations: AOSP 10's
    AES list (GCM, CBC, CTR, ECB with their paddings) and HmacSHA1/224/256/384/512. `AndroidKeyStore`
    completed (aliases, contains, delete, size, creation date, entries, importing a SecretKey);
    `KeyGenerator` honours the spec's key size; AOSP 10 ports of `KeyProperties`,
    `KeyGenParameterSpec` (an `AlgorithmParameterSpec`; today's isn't, `KeyGenParameterSpec.java:7`),
    `KeyProtection` and the keystore exceptions apps catch. Purposes and modes are not enforced;
    `KeyInfo`, RSA and EC: ATL codes.
  - Uninstall and a row-less install call `_clear(pkg)` after their commit.
- Wallpaper: `system_wallpaper_allowed()`, `system_wallpaper_set_png(png, len)`; the shared glue
  encodes (`gfx_bitmap_encode_png`, as `android_app_WallpaperManager.c:19`); `desktop-linux` is
  today's portal call; `none` and `ios`: not allowed, set logs and does nothing. Java gains
  `isSetWallpaperAllowed`, `isWallpaperSupported`, `getSystemService("wallpaper")` and AOSP 10's
  `SET_WALLPAPER` enforcement on the setters.
- Push: `system_push_available()`, `system_push_export(pkg)`, `system_push_register(pkg, token)`;
  upcalls for a new endpoint and a message, posted to the app's main thread, where Java builds and
  sends today's broadcasts (today the D-Bus callbacks call Java on glib's thread,
  `android_content_Context.c:31-71`). `desktop-linux` takes the D-Bus connector and its
  gdbus-codegen (`meson.build:187-192`, `:271-278`); `none` and `ios`: unavailable, logged once.
  `PackageManager.queryBroadcastReceivers`' fake distributor (`PackageManager.java:2425`) answers
  only when the slot has push.

### Info.plist merge (superproject tooling)

- A checked-in fragment `apps/Dine/Resources/Info.plist` (XML): inside a root the install
  fingerprint hashes (`tools/py/dine/ios.py:318-322`); accord ignores it (it globs `*.icon` and
  `*.xcassets`, `build-ios-assets.sh:27-31`); not a SwiftPM resource dir (`Package.swift`).
- `ios.py` merges it into accord's partial plist (`out/ios/assets/Dine/Info.plist`) right after
  `build-ios-assets.sh` in `cmd_install` (`ios.py:423`), with `plistlib` (no plutil here). A key
  in both is an error; output XML. Unit tests in `tools/py/dine/test_ios.py`.
- `share.m:92-93`'s `excludedActivityTypes` goes with the photo key (:=general-todo::ATL-218=:).

### Tests

- `device` APK: a permission section (resets its grants through the hook, asks location, logs the
  answers) and a location section (providers, last fix, enabled, a scripted fix through the hooks
  on headless); manifest gains the location permissions. `ByHandActivity`: ask location, show
  fixes; pressure and step readouts.
- `system` APK: keystore (deletes its own aliases first; AES-256 GCM generate, encrypt, IV length
  12, decrypt; HMAC; aliases, delete; `getEncoded` null), wallpaper (allowed, `setBitmap`), push (a
  UnifiedPush MESSAGE receiver in the manifest, so `ATLLoadedApp.start` exports at start;
  `queryBroadcastReceivers(REGISTER)` empty off gtk; a `sendBroadcast(REGISTER)` that reaches the
  slot and gets no message). `ByHandActivity`: make a key under its own alias and store
  ciphertext; decrypt after a relaunch; a share-image button if the shell APK lacks one.
- Interpreter rows: `device:main` and `system:main` (headless graded on `none` plus hooks; gtk: no
  fault, `done`, under the test keystore), `device:main-ios` and `system:main-ios` (prompt-free:
  the permission section answers "Deny" with `activate`; location only without permission); a
  small target-22 APK row for the first-launch review on headless; the reset marker graded on
  headless.
- Framework suites: new `permissions` (targetSdk 29; scripted answers, host access through hooks,
  flags, rationale, background location denied, persistence through the registry, the reset
  marker), `system` gains `KeyStoreTest` (provider selection, key classes, transformations),
  `device-noperm` gains location's `SecurityException`s.
- Native tests: `device-none`, `device-hooks`, `system-none` (per-package separation of the
  store), `system-hooks`.
- `tools/dine test smoke launcher` keeps passing with the new toolbar menu.

## Rejected

- Once for Dine (iOS's prompt only): the user chose per app.
- AppOps split (grant apart from host access): `checkPermission` would read GRANTED while iOS
  denies, against item :=platform-features::5=:'s "answering `checkPermission` from iOS's answer".
- A launcher sheet with per-app toggles, no runtime ask: a first request is denied silently.
- AOSP's GrantPermissionsActivity port: an activity of a system package; an AlertDialog gives the
  same question and is answered by every target's existing verbs.
- Grants in the app's data dir: the app can write there, and PackageManager state belongs in the
  registry it already reads.
- The reset as a VM call from Swift: the VM may not be up, and UIKit's thread must not enter it.
- Keystore keys as registry rows, iOS Data Protection only: spec item :=platform-features::12=: names the Keychain, and
  the file goes into backups.
- Keys derived from one host root secret: one leak gives every app's keys; imports need storage
  anyway.
- AOSP keystore daemon layout with per-uid masters: two layers for no key type :=atl-port::M7c=: ships.
- Host-side crypto with handle-only keys: three C crypto engines and GCM gaps for AES/HMAC that BC
  already does.
- Extractable `SecretKeySpec` keys straight into BC: a 16-byte GCM IV where Android gives 12, and
  `getEncoded()` non-null.
- Merging the plist in `build-ios-assets.sh`: Python with `plistlib` is testable in `test unit`;
  the script has no tests.

## Facts from the code (checked 2026-12-07 by reading; the plan review rechecked the starred ones)

- Location: one native, `Java_android_location_LocationManager_nativeGetLocation`
  (`S/api-impl-jni/location/android_location_LocationManager.c:26`), libportal, env gate `:28`;
  `legacy_srcs` `meson.build:268`. Java classes in `J/android/location/` are ATL's own stubs;
  `LocationProvider` doesn't exist; `LocationListener` has only `onLocationChanged`;
  `removeUpdates` empty; `ContextImpl.java:198-199` makes a new `LocationManager` per call.
- Permissions*: `PackageManager.java:1864-1896` (env gates `:1877-1887`, "not handled" `:1895`);
  `Activity.java:864-900` answers synchronously and posts; `PermissionTest` asks CAMERA, which its
  manifest doesn't request, so it stays DENIED with no question
  (`tests/framework/basics/AndroidManifest.xml:4-5`); `shouldShowRequestPermissionRationale`
  false (`Activity.java:902`, `Fragment.java:39`); `AppOpsManager` always allows.
  `PlatformPermissions.java` has both location permissions and ACTIVITY_RECOGNITION (`:51`) as
  dangerous. No persisted grant anywhere.
- Registry*: tables `meta`, `packages`, `component_actions`, `authorities`, each `CREATE TABLE IF
  NOT EXISTS` at every open (`ATLRegistry.java:116-126`); the version check is plain equality
  (`:128-137`); `ATLInstaller.uninstall` holds its transaction under `synchronized (registry)`
  (`ATLInstaller.java:294-330`).
- Device slot: `S/slots/device.h` (no app in any call), delivery thread
  `S/shared/device_delivery.{h,c}`, hooks `S/shared/device_hooks.h`, upcalls
  `S/shared/upcall.h:82-87`, iOS sensors table `S/backends/device/ios/sensors.m:19-44` (8 kinds;
  `IOS_SENSORS` in `dine-atl/tests/interpreter/device.py:14`); `dispatch_async` to main in
  `vibrator.m:162-175`*, condvar with a deadline in `connectivity.m:10-86`*.
- Keystore: natives `nativeSetKey`/`nativeGetKey` (`AndroidKeyStore.java:27-28`), libsecret blob
  `[int32 len][algorithm][key bytes]` (`:65-71`), schema name the gtk app id (`--package`, else
  the package)*; provider registered in `Context.java:108-112` (KeyStore, KeyGenerator AES and
  HmacSHA512), added after BC, provider 2 after wolfSSL's JSSE-only provider*; `KeyGenerator`
  ignores the key size (`init(random)`); most `KeyStoreSpi` methods throw
  `UnsupportedOperationException`; `legacy_srcs` `meson.build:272`, `libsecret-1` `:294`*.
  Headless: `UnsatisfiedLinkError` at the first get/contains/generate.
- Wallpaper: `WallpaperManager.java` has `getInstance`, `setBitmap`, `set_bitmap`; no
  `isSetWallpaperAllowed`, no "wallpaper" service; `legacy_srcs` `meson.build:253`.
- Push: `android_content_Context.c:77,90`; callers `Context.exportUnifiedPush`
  (`Context.java:116-127`, from `ATLLoadedApp.start()` `:216`) and `Context.sendBroadcast`
  (`:457-459`); headless and iOS hit `UnsatisfiedLinkError` in `start()` for an app with a
  MESSAGE receiver and `exit(10)`.
- System slot: `S/slots/system.h` (clipboard), `S/backends/none_log.{h,c}`, meson option
  `meson_options.txt:15-16`, wiring `meson.build:64-69,373-375,411-425`; system APK
  `dine-atl/tests/interpreter/apks/system/`, rows `dine-atl/tests/interpreter/system.py:45-61`.
- AOSP 10's `getSensorList` doesn't filter by permission (SensorService.cpp at the tag)*.
- Info.plist: accord's partial plist is XML with 3 keys (`CFBundleIcons`, `CFBundleIcons~ipad`,
  `NSAccentColorName`); xtool adds its own (`CFBundleDevelopmentRegion` en, ids, versions,
  `UILaunchScreen`, orientations); `build-ios-assets.sh:19-20` deletes the output dir each run; it
  runs only from `cmd_install` (`ios.py:423`). No plutil; `.venv` Python 3.12 `plistlib` reads the
  built plist. The bundle check (`DEV_MARKERS`, `ios.py:350-363`) doesn't read Info.plist.
- Dine reaches ATL through artbridge's `dine_atl_*` (`native/artbridge/include/dineart.h`); the
  first `dine_atl_run` creates the VM.
- Frameworks: `apps/Dine/Sources/CArtBridge/module.modulemap:40-51`; Security is linked,
  CoreLocation isn't.
- Phone suites: the ios target launches a fresh Dine per row and has no relaunch or system-alert
  verb (`tests/harness/scenario.py:507-511`); uidrive sees only Dine's windows; SpringBoard's
  prompts are by hand (:=M7b::T1=: result).
- Stale cites the recon found: `notes/M7-base.md:231` (`PackageManager.java:1858-1896` now),
  `:411-413` (SensorManager no longer reads LocationManager), `:430` (`ATLLoadedApp.java:76`);
  `notes/M7b-shell-system.md:327` and `notes/multi-app-support/findings-hosting.md:62` (push at
  `android_content_Context.c:77,90`); `notes/M7b-shell-system.md:512` (`ATLLoadedApp.java:216`);
  `notes/multi-app-support/findings-runtime.md:39` (`Context.java:108-112`);
  `notes/platform-features.md:545` (`isSetWallpaperAllowed` doesn't exist yet), `:589` (the fake
  distributor); `dine-atl/meson_options.txt:16` (the `system` option's description).

## Unverified (the task that meets one checks it and records the answer)

- The Keychain under xtool's free-account signing (`-34018` without an access group?) and after a
  relaunch (:=M7c::T1=: probe; a failure stops and asks).
- libcore's delayed Cipher provider selection with `SupportedKeyClasses` on this ART (:=M7c::T3=:, first:
  `Cipher.getInstance("AES/GCM/NoPadding")` with no provider picks the workaround provider for a
  keystore key and BC for a `SecretKeySpec`).
- Whether the hidden sway has a Secret Service (and whether its collection is locked), a session
  bus where `g_bus_own_name` works (push export) and the location portal (:=M7c::T1=:); without them the
  gtk by-hand checks go to the user in :=M7c::T10=:.
- CLLocationManager created on the main queue: delegate callbacks there; the first
  `locationManagerDidChangeAuthorization` at creation (:=M7c::T5=:, status reads only, no prompt). What iOS
  does with a request while DENIED or in the background is moot: the backend answers those at once.
- Whether CMAltimeter and CMPedometer wait for the Motion prompt and what triggers it (:=M7c::T9=: reads
  their authorization status without starting anything; the first start is a :=M7c::T10=: hand check).
- Whether `CFBundleAllowMixedLocalizations` changes the share sheet's language (:=M7c::T10=:, by hand).
- `pymobiledevice3 developer dvt simulate-location` on this phone, to feed fixes after the hand
  grant (:=M7c::T10=:).
- xtool's precedence for a key in both plists (no overlap planned; :=M7c::T2=: checks the built plist).
- Whether dismissing iOS's prompt counts as become-active (extra clipboard upcalls,
  `clipboard.m:26-27`) (:=M7c::T10=: notes it).
- Whether AOSP 10's LocationManagerService keeps `passive` with no other provider (decides `none`'s
  provider list; :=M7c::T8=: fetches it).

## Rules every task follows

- `/static/projects/mine/dine/CLAUDE.md` in full, in particular:
  - Never build the two Linux ATL builds at once (`tools/dine linux build atl`, then
    `tools/dine linux build atl-headless`). `tools/dine ios build-atl` needs the Linux build first;
    a release `ios run` needs `DINE_RELEASE=1 tools/dine ios build-atl` first and the dev
    `build-atl` after.
  - Both forks keep building and passing on Linux; `tools/dine test runtime` shows no regressions;
    `tools/dine test apps --gtk -f '^gd$'` passes.
  - Phone and Linux-build debugging only through `dine-peek` and `dine-debugger`. Reinstall the
    app (`tools/dine ios run`) before phone runs.
  - After a fix makes tests pass or after adding tests: rerun with `--update-expectations`, with a
    reason per changed entry in the result file.
  - No commits in the forks without asking; the orchestrator commits per task.
- `notes/atl-port.md` "Backend slots", "Interface rules", "How the interface grows": backends hold
  no JNI (host backends excepted); shared JNI glue converts Java arguments and calls the slot; a
  slot function lands with an implementation in every backend; one backend per slot per build;
  the shared library includes no GTK, and no glib outside the desktop build. Headless links with
  `-Wl,--no-undefined`.
- UIKit's thread never waits for an Android thread; results reach an Android main thread through
  `loop_main_post`; uikit and ios entry points that make ObjC objects on an Android thread wrap
  themselves in `@autoreleasepool`. Posted code runs in the thread's base JNI frame: free local
  refs.
- A framework an `ios` backend uses goes into `apps/Dine/Sources/CArtBridge/module.modulemap` in
  the same task (CoreLocation in :=M7c::T5=:).
- A test or check counts only after a run where it fails without its change (mutate the guarded
  line, run, see it fail, restore); name that run in the result file.
- Comments state only what the code can't show (`~/.claude/rules/comments.md`); sweep every
  touched file. The temporary reset's comments are the exception the user asked for.
- No shims for replaced code: each legacy native and file goes in the task that proves its
  replacement. A renamed thing: grep its readers in both repos (code, notes, docs, tests, tools).
- A probe answer that breaks a decision above, or a new Info.plist key: stop and ask the
  orchestrator, which asks the user.
- AOSP ports cite `android-security-10.0.0_r75` (fetch: `curl -s
  "https://android.googlesource.com/platform/frameworks/base/+/refs/tags/android-security-10.0.0_r75/<path>?format=TEXT"
  | base64 -d`; PermissionController and SensorService from their repos at the same tag, else
  `android-10.0.0_r47`) and get rows in `dine-atl/doc/AOSP.md`.
- No task session triggers an iOS prompt: they are one-time answers SpringBoard draws, out of
  uidrive's reach, and :=M7c::T10=: needs them fresh. Location's can be reset (Settings > Dine > Location >
  Ask Next Time); Motion's only by resetting the phone's Location & Privacy or deleting Dine (which
  wipes the prefix). Phone rows stay prompt-free; prompts are :=M7c::T10=:'s hand checks.
- A task that changes what the iOS build runs ends with `tools/dine ios run` and its `-ios` rows
  on the phone (it holds the phone for that).

## Tasks

Order: :=M7c::T1=: to :=M7c::T11=:, one at a time (shared `meson.build`, `system.h`, `device.h`, `upcall.h`,
`ATLTestHooks`, the test APKs and rows). Every task that builds holds the Linux build slot; :=M7c::T1=:,
:=M7c::T2=: and :=M7c::T10=: hold the phone, and :=M7c::T3=: to :=M7c::T9=: hold it for their closing `-ios` rows and probes. Each
task starts by rereading the result files of the tasks before it and ends with both Linux builds
green, its checks run, and, when it touched an `ios` backend or anything the iOS build compiles,
`tools/dine ios build-atl` green.

### T0 (main session, before the run): this file becomes `notes/M7c-keystore-location.md`

Copy this plan to `notes/M7c-keystore-location.md`; `notes/steps.md`'s M7c line and the M7c row
and bullet of `notes/atl-port.md` point at it. Nothing committed. Then open an independent session
in a new tab of the current Windows Terminal window, with Remote Control on, and stop:
`wt.exe -w 0 new-tab --title "M7c" wsl.exe -d archlinux --cd /static/projects/mine/dine -- zsh -lic 'claude --remote-control m7c'`.
The user types `/orchestrate notes/M7c-keystore-location.md` there.

### T1: Baseline, probes, spec corrections

Repos: superproject (notes); no fork edits. Holds the Linux build slot and the phone.
1. Baseline with counts in the result file: `tools/dine test runtime`, `test framework`
   (+`--gtk`, `--one-vm`), `test interpreter` (+`--gtk`), `test native` (+`--gtk`), `test apps`
   (+`--gtk`), `test package`, `test unit`; on the phone `test interpreter --ios`,
   `test apps --ios`, `test runtime --ios`, `test smoke`. Name pre-existing failures.
2. Phone probe through `dine-debugger` on the installed dev build, lldb expressions only:
   `SecItemAdd` of a generic password (service `dine.keystore.probe`, decision 15's
   accessibility), `SecItemCopyMatching` back; kill and relaunch Dine (`tools/dine ios launch
   Dine`), read it again; delete it. A failure (`-34018` or a lost item) stops and asks.
3. On this machine: whether the hidden sway session has a Secret Service (locked or not), a session
   bus where `g_bus_own_name` works and the location portal.
4. Spec corrections: items :=platform-features::2=: (iPhone sensor list), :=platform-features::5=:, :=platform-features::12=:, :=platform-features::14=:, :=platform-features::17=: and
   the Slots/Rules lines on runtime permissions and on `system` calls naming a package;
   :=atl-port::M7c=: bullet (motion sensors, the temporary reset) and the `"xdgportal"`
   row; the stale cites in "Facts from the code".
Done when: the baseline and the probe answers are in the result file; a probe answer that breaks a
decision went to the orchestrator; the notes say what this file decided.

### T2: The Info.plist merge, :=bug-tracker::DINE-17=:, :=general-todo::ATL-218=:

Repos: superproject (`tools/py/dine/ios.py`, `test_ios.py`, `apps/Dine/Resources/Info.plist`,
`docs/first-run.md` if it names the plist), dine-atl (`S/backends/shell/ios/share.m`). Holds the
Linux build slot and the phone.
1. `apps/Dine/Resources/Info.plist` with decision 8's keys and texts; `ios.merge_info_plist(app)`
   called after `build-ios-assets.sh` in `cmd_install`; a conflict and malformed input fail the
   install.
2. Unit tests: keys merged, a shared key fails, no fragment leaves accord's plist as is; each
   fails on its mutation.
3. `share.m`: the exclusion goes.
4. `tools/dine ios run` (dev); `DINE_RELEASE=1 tools/dine ios build-atl` and
   `DINE_RELEASE=1 tools/dine ios run`; `tools/dine ios build-atl` and `ios run` again: a
   `plistlib` dump of `apps/Dine/xtool/Dine.app/Info.plist` shows the four keys each time.
Done when: both bundles carry the keys; `test unit` green; `test interpreter --ios -f shell`
green; Save Image and the Spanish share sheet are listed for :=M7c::T10=:.

### T3: Keystore

Repos: dine-atl, superproject (only if a build script or doc names libsecret).
1. First, on headless with the first Java code: the provider-selection item of "Unverified". If
   libcore doesn't skip BC for a keystore key, stop and ask.
2. `system.h` keystore calls; backends `desktop-linux` (libsecret moved, `libsecret-1` into its
   deps, `created` attribute), `none`, `ios` (`S/backends/system/ios/keystore.m`); shared glue;
   test keystore hook; the legacy native and its generated header go.
3. Java: AOSP 10's provider layout and key classes, ATL's Cipher and Mac SPIs over BC (12-byte GCM
   IV), `AndroidKeyStore` completed, `KeyGenerator` with key sizes and the HMAC family, AOSP 10
   ports (`KeyProperties`, `KeyGenParameterSpec`, `KeyProtection`, exceptions);
   `ATLInstaller.uninstall` and a row-less install clear the package's keys.
4. Tests: system APK keystore section and by-hand buttons; framework `system` `KeyStoreTest`;
   native `system-none` keystore cases (two packages don't see each other's aliases; clear).
Done when: headless generates an AES key and encrypts and decrypts with it; gtk row no fault under
the test keystore; `ios run` and `system:main-ios` green (the Keychain path); the relaunch check
listed for :=M7c::T10=:.

### T4: Wallpaper and push

Repos: dine-atl.
1. Wallpaper slot calls, three backends, shared glue with the PNG encode; Java additions with
   `SET_WALLPAPER`; the legacy native goes.
2. Push slot calls and upcalls; the D-Bus connector and its gdbus-codegen move to
   `S/backends/system/desktop-linux/`; deliveries post to the app's main thread;
   `queryBroadcastReceivers`' fake entry only with push; the legacy natives go (and the legacy
   `android_content_Context.c` if empty).
3. Tests: system APK sections, the MESSAGE receiver and the REGISTER broadcast; native
   `system-none` lines.
Done when: headless logs `none`'s answers, an app with a UnifiedPush receiver starts, and a
REGISTER broadcast gets no message; gtk row no fault (the D-Bus path by hand if :=M7c::T1=: found no
distributor: to :=M7c::T10=:); `system:main-ios` green.

### T5: Host access in the `device` slot

Repos: dine-atl, superproject (`module.modulemap`: CoreLocation).
1. `device.h` access calls and upcall; backends `none`, `desktop-linux`, `ios` (CLLocationManager
   on the main queue: authorization and accuracy authorization; MOTION from CMPedometer's
   authorization status; Dine's active state); hooks for scripted access and answers; native
   `device-none` and `device-hooks` cases.
2. On the phone through `dine-debugger`, with no request made: the CLLocationManager items of
   "Unverified" (main-queue delegate, the first callback, the status mirror on an Android thread).
Done when: native tests green with their mutation runs; `ios run` and `device:main-ios` green; the
probe answers in the result file.

### T6: Runtime permissions and the temporary reset

Repos: dine-atl, superproject (`native/artbridge`, `apps/Dine/Sources/Dine/LauncherView.swift`,
`tools/py/dine/smoke.py` if the launcher scenario needs it).
1. `ATLPermissions`, the registry table, `ATLInstaller` writes, uninstall and row-less install
   deletes, `checkPermission`, `requestPermissions` with the dialog and the host wait, rationale,
   the legacy first-launch review; the env branch for location goes from `PackageManager` (it
   stays as `desktop-linux`'s access).
2. The reset: marker, `atl_embedded_reset_permissions`, `dine_atl_reset_permissions`, the launcher
   menu item and confirmation; temporary comments naming the tracker code (:=M7c::T11=: files the code; this
   task takes the next free DINE number and records it).
3. Tests: framework `permissions` suite; `basics` `PermissionTest` unchanged and green; device APK
   permission section; the target-22 APK row; the reset marker; `test smoke launcher`.
Done when: headless grades ask, deny, don't-ask-again, rationale, persistence, the host wait and
the reset; `device:main-ios` answers "Deny" with no iOS prompt; `test smoke` green.

### T7: Location in the `device` slot

Repos: dine-atl.
1. `device.h` location calls and upcalls; `location_service.c`; backends: `desktop-linux` (the
   portal code moved, per provider), `none`, `ios` (updates, accuracy per provider, the host
   switch); hooks: a test provider and scripted fixes; native cases for the service (per-app
   requests, smallest interval, app end).
Done when: native tests green with mutation runs; both Linux builds and `ios build-atl` green.

### T8: Location in Java

Repos: dine-atl.
1. `LocationManager` per app with the AOSP 10 ports and API above; `SecurityException`s without
   the permission; GNSS status behind FINE; listeners removed with `removeUpdates` and at app end;
   the legacy native goes; `passive` per AOSP 10 (the Unverified item).
2. Tests: device APK location section, `device-noperm` additions, framework `device` location
   tests; `device:main-ios` stays prompt-free (no permission: answers and exceptions only).
Done when: headless logs no providers and passes the hook-driven fix delivery; gtk row no fault;
`ios run` and `device:main-ios` green; the phone's prompt-and-fix check listed for :=M7c::T10=:.

### T9: Motion sensors

Repos: dine-atl.
1. First, on the phone through `dine-debugger`: CMPedometer's and CMAltimeter's availability and
   authorization status, with nothing started.
2. `sensors.m`: pressure, step counter, step detector when available; the step sensors' required
   permission (decision 19); `IOS_SENSORS` and `phone_sensors` follow; the rows only list the new
   sensors, never start them; significant motion's code.
Done when: `test interpreter --ios -f device` passes with the new list; the readings listed for
:=M7c::T10=:.

### T10: Phone runs, by-hand checks, expectations

Repos: dine-atl (expectations), superproject (`apps/Dine/Resources/Info.plist` only for decision
6's fallback; notes of results). Holds the phone and the Linux build slot.
1. `tools/dine ios run`; `test interpreter --ios`, `test apps --ios`, `test smoke`,
   `test runtime --ios`; `--update-expectations` per `tests/harness/README.md` "Baselines".
2. By hand, through the orchestrator to the user, one list in this order (first prompts before
   anything that answers them): location ask in the device by-hand tile (Dine's question, iOS's
   prompt, a fix by walking or `simulate-location`); "Allow Once", then a request after Dine was in
   the background; Precise off gives COARSE only; a revoke in Settings reads denied; the step
   sensors' first start (iOS's Motion prompt), steps counting, pressure; the reset button, then the
   question shows again; keystore make, relaunch, decrypt; Save Image from the share sheet; the
   share sheet in Spanish (if English: add `CFBundleLocalizations` per decision 6, reinstall,
   recheck); gtk keystore (libsecret), location and push checks :=M7c::T1=: couldn't automate.
3. Release build: `DINE_RELEASE=1 tools/dine ios build-atl`, `DINE_RELEASE=1 tools/dine ios run`
   passes its bundle check, the launcher shows the reset item; then the dev build again.
Done when: every row and hand check is recorded with its answer.

### T11: Docs as built

Repos: superproject notes, dine-atl `doc/`.
`dine-atl/doc/AOSP.md` rows; items :=platform-features::2=:, :=platform-features::5=:, :=platform-features::12=:, :=platform-features::14=:, :=platform-features::17=: "as built"; :=atl-port::M7c=: status
(Built, Checks, Open) as :=atl-port::M7a=: and :=atl-port::M7b=:, naming the reset as temporary; `notes/multi-app-support/
design.md` Registry (the `permissions` table, a second kind of write, the reset marker);
`notes/decisions.md`; codes in `general-todo.md` and `bug-tracker.md` (the temporary reset and its
replacement, RSA/EC, KeyInfo, LocationFudger, background location, ending apps on revoke, purposes
not enforced, PendingIntent location requests, GNSS's fake status, significant motion, the dialog
not pausing); :=general-todo::ATL-218=: and :=bug-tracker::DINE-17=: closed; `notes/steps.md` :=atl-port::M7c=: done, :=atl-port::M7d=: next; the Unverified list
reread against the result files.

## Checks for the whole stage

- `tools/dine linux build atl`, then `atl-headless`; `tools/dine ios build-atl`, dev and
  `DINE_RELEASE=1`.
- No regressions against :=M7c::T1=:'s baseline: `test runtime`, `test framework` (+`--gtk`, `--one-vm`),
  `test interpreter` (+`--gtk`), `test native` (+`--gtk`), `test apps` (+`--gtk`), `test package`,
  `test unit`; on the phone `test interpreter --ios`, `test apps --ios`, `test smoke`,
  `test runtime --ios`.
- `nm` of the headless `.so` and the iOS `.a`: every keystore, wallpaper, push and location Java
  native has a definition; `meson.build`'s `legacy_srcs` lost the four files.
- Each new check's mutation run named in its task's result file.
- The release bundle check passes; the built Info.plist has the four keys in both builds.

## Review focus

- The async permission path: single-flight flag, one pending host request per kind, a request
  while DENIED or with Dine inactive, Dine resigning active while waiting, an app ending while
  waiting.
- No UIKit-thread wait in the ios location and access code, nor in the reset.
- Registry writes only through `ATLInstaller`; uninstall and row-less installs delete grants and
  keys.
- JCA provider selection: keystore keys reach ATL's SPIs, other keys never do.
- `none`'s answers against Android's with the feature absent.
- gtk's behaviour where the plan didn't change it (libsecret schema and blob, push, portal); no
  row touches the user's real keyring.

## State

- Frame HEADs: dine `c870522`, dine-atl `7db84e84`, dine-art `bd1d1f4a`; all three trees clean at
  the frame (no changes snapshot needed).
- Plan file: `/home/liava/.claude/plans/jiggly-herding-cook-of-c4f44127-88c7-401b-a1fb-fc95653935ed.md`;
  becomes `notes/M7c-keystore-location.md` in :=M7c::T0=:.

## Review notes

Reviewer round 1 (verdict: fix first, 2 major, 15 minor, pre-mortem): all applied.
- Prompts in the :=M7c::T5=: and :=M7c::T7=: probes: probes read status only; every first prompt is a :=M7c::T10=: hand
  check, in order, with the reset that each needs.
- The unreachable fallback Cipher: replaced by AOSP 10's provider layout (non-extractable keys,
  the BC workaround provider), after BC's 16-byte GCM IV was confirmed in its source.
- Keychain after Dine's deletion: dropped from :=M7c::T1=:; a row-less install clears keys and grants.
- Old gtk keys: the blob keeps today's layout; the creation date became slot metadata.
- "Allow Once", a host request never answered, `device_access_get`'s thread contract, the step
  sensors for targets up to 28, the keystore section's aliases, push REGISTER, :=M7c::T2=:'s phone hold
  and release order, the owner of the `CFBundleLocalizations` fallback, the undo path (asked:
  the temporary reset), GNSS status, `SET_WALLPAPER`, the phone baseline, `-ios` rows per task.
- Pre-mortem: :=M7c::T5=: split into host access (:=M7c::T5=:) and Java permissions (:=M7c::T6=:), location into slot (:=M7c::T7=:)
  and Java (:=M7c::T8=:); gtk rows use a test keystore instead of the user's keyring.
