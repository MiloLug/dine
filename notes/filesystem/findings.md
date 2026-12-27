<!-- SPDX-License-Identifier: MIT -->
# Findings: the filesystem today

Where Dine and dine-atl put an app's files, how apps reach them, and which code paths a mapping of
Android paths would have to cover. A snapshot read on 2026-11-02; line numbers drift. **C**: read
in code. **U**: unchecked (iOS knowledge or inference). The proposal built on it is `proposal.md`.

Gone with :=multi-app::MA1=: and the overhaul (each checked in the code): `ANDROID_APP_DATA_DIR`, `data_dir_base`,
`atl_set_app`'s `<base>/<APK file name>_/`, `get_app_data_dir`, `Environment.native_get_app_data_dir`
and `ATLPaths`'s `app_data_dir_base` and `_installed_apks_` no longer exist; nothing but the notes
names `ANDROID_APP_DATA_DIR`. An app's dir is the registry's: the prefix (`$DINE_PREFIX`, default
`~/.dine`) holds `registry.sqlite`, `apps/<pkg>/` and `data/<pkg>/`, `ATLRegistry.dataDir` names the
last, `ApplicationInfo.dataDir` carries it, and `Environment.getExternalStorageDirectory()` and
`Context`'s `files/`, `databases/` and `Android/obb/<pkg>` are built on it (external storage and the
private dir are still one dir). `openFileOutput` goes through `getFileStreamPath`, not
`getExternalStorageDirectory()`. On iOS artbridge passes `DINE_PREFIX` and sets `ANDROID_ROOT`,
`ANDROID_DATA`, `XDG_CACHE_HOME` and the temp dir to the Caches dir; the prefix is the
directory `Application Support/dine` (`Dev/AtlView.swift`), beside `dine.sqlite`. The tests and
tools set `DINE_PREFIX`, not `ANDROID_APP_DATA_DIR`. The rows below stay as the snapshot.

## Where the paths come from

- No slot owns paths. The data base is computed in `dine-atl/src/shared/startup.c:91-114`
  (`data_dir_base`): `$ANDROID_APP_DATA_DIR`, else `$XDG_DATA_HOME/android_translation_layer`, else
  `~/.local/share/android_translation_layer`. `atl_set_app` (`:116-151`) makes the app's dir
  `<base>/<APK file name>_/` and `lib/` in it; `get_app_data_dir` (`:43`) hands it to C. The `host`
  row of the slot table in `notes/atl-port.md` lists "data dirs", but no host backend computes
  them. C
- `ATLPaths.java` repeats the same env logic in Java (its comment: "Mirror how main.c calculates
  app_data_dir_base") for `app_data_dir_base` and `_installed_apks_`, which
  `ATLLoadedAppManager.java:86,121-122` uses for installed APKs and their libs. C
- Java gets the app's dir through one native, `Environment.native_get_app_data_dir`
  (`api-impl-jni/android_os_Environment.c`). `Environment.getExternalStorageDirectory()` returns
  it (`Environment.java:328-333`), and `Context` builds every app path on top of
  `getExternalStorageDirectory()`: `ApplicationInfo.dataDir` and `nativeLibraryDir`
  (`Context.java:119-120`), `getDataDir` (`:229-237`), `files/`, `shared_prefs/`, `databases/`,
  `no_backup/<pkg>`, `Android/obb/<pkg>`. External storage and the app's private dir are one dir:
  each app has its own sdcard. C
- `getExternalFilesDir(type)` returns `getFilesDir()` and ignores the type; `getExternalCacheDir`
  returns `getCacheDir()` (`Context.java:257-308`). `openFileOutput` builds its path from
  `getExternalStorageDirectory()` directly instead of `getFilesDir()` (`:393`). C
- `getCacheDir` is `<data dir>/cache` on every build, as AOSP (`Context.java:264-272`). C
- `Environment.getDataDirectory()` is `$ANDROID_DATA`, else `/data` (`Environment.java:255`);
  `/data/media` and `/data/secure` are hardcoded defaults (`:62,260`). C
- `android_app_NotificationManager.c:125` builds an icon path from `get_app_data_dir()`. C
- `StorageManager` reports one volume and gets the cache quota from `StatFs` of
  `Environment.getDataDirectory()` (`os/storage/StorageManager.java`). C

## Dine on iOS

- artbridge sets `ANDROID_APP_DATA_DIR=<data_dir>/atl` (`native/artbridge/artbridge.cpp:174-177`),
  and `ANDROID_ROOT`, `ANDROID_DATA=<data_dir>`, `XDG_CACHE_HOME=<data_dir>`,
  `-Djava.io.tmpdir=<data_dir>` (`:104-117`). `data_dir` is Caches (`Dev/AtlView.swift:46`,
  `Dev/ArtView.swift:39`), which iOS may purge (U, iOS knowledge). C
- Application Support holds only `dine.sqlite` (`AppLibrary.swift:25`). Documents is unused. C
- `apps/Dine/xtool.yml`'s `infoPath` is accord's generated plist; it has neither
  `UIFileSharingEnabled` nor `LSSupportsOpeningDocumentsInPlace`, the two keys that show an app's
  Documents in the Files app as "On My iPhone > Dine" and let other apps open files there in place
  (the keys: U, iOS knowledge). Extra keys go in Dine's fragment,
  `apps/Dine/Resources/Info.plist`, merged since :=atl-port::M7c=: (location, :=platform-features::5=:). C
- Whether an app's data container path (`/var/mobile/Containers/Data/Application/<UUID>/`) stays
  the same across a reinstall or an update by xtool: U. Apple's guidance is to never store
  absolute container paths (iOS knowledge). A free account's profile expires after 7 days (iOS
  knowledge, U). Whether `tools/dine ios run` or a re-sign moves the data container is what the
  probe answers: log `NSHomeDirectory()`, run `tools/dine ios run`, compare.
- The iOS build loads no APK `.so` files (`notes/meta.md`, code signing), so guest native code
  doesn't touch files there. C

## Who reads `ANDROID_APP_DATA_DIR`

Code: `dine-atl/src/shared/startup.c`, `startup.h`, `ATLPaths.java`, `main-executable/main.c:415`
(passed on by `--install`), `backends/host/embedded/atl_embedded.h` (contract line),
`native/artbridge/artbridge.cpp`. Tests and tools: `tests/harness/apps.py:66`,
`tests/harness/framework.py:113`, `tools/py/dine/dbg/targets/gtk.py:99`, nine
`dine-atl/tests/headless/run-*.sh`. Docs: `README.md`, `dine-atl/README.md`, `dine-atl/doc/Envs.md`,
`notes/dev-reference.md`, `notes/multi-app-support/design.md`, `findings-hosting.md`. C

## Path rewriting

- `main-executable/libc_bio_path_overrides.c` rewrites `/storage/emulated/0/` into the app's dir,
  maps `/system/etc/fonts.xml` and `/system/fonts/*` through fontconfig, and logs `/system/` and
  `/data/` access. It uses glib. C
- It runs only for guest native code: bionic_translation calls it from `bionic_open` and
  `bionic_fopen` (`third_party/bionic_translation/libc/libc-open-overrides.c`), and only the gtk executable
  registers it (`main.c:562-572`; `meson.build:368` builds it into the gtk executable only).
  Java file I/O, the headless build and iOS never see it. C
- `/sdcard`, `/mnt/sdcard`, `/storage/self/primary`, `/data/data/<pkg>`, `/data/user/0/<pkg>`:
  nothing maps them. C

## Path entry points

The places a mapping between Android paths and host paths would have to cover, by layer. C unless
marked.

| Layer | Where | Count or form |
|---|---|---|
| `java.io.File` | `libcore/ojluni/src/main/native/UnixFileSystem_md.c` | 15 natives; paths through `WITH_PLATFORM_STRING` / `WITH_FIELD_PLATFORM_STRING` (`io_util.h:87`), 16 uses |
| `FileInputStream`, `FileOutputStream` | native `open0`, `io_util_md.c` `fileOpen` | one `WITH_PLATFORM_STRING` use |
| `RandomAccessFile`, `android.system.Os` | `IoBridge.open`, then `Libcore.os` | `Libcore.os` is a non-final static (`Libcore.java:32`), already wrapped by `BlockGuardOs`; `ForwardingOs` exists. Natives in `libcore_io_Linux.cpp` (38 `ScopedUtfChars`, not all paths) |
| `java.nio.file` | `UnixNativeDispatcher.c` | works on iOS in part: opening and checking files does, Linux-only natives are missing (:=bug-tracker::ART-11=:) |
| `ZipFile` | native `open(String name, ...)` (`ZipFile.java:838`) | one |
| dex loading (`DexClassLoader`, `DexFile`) | `art/runtime/native/dalvik_system_DexFile.cc` | U: count not taken |
| SQLite | `android_database_SQLiteConnection.c:133` `sqlite3_open_v2(path)` | one, plus sqlite's own journal and WAL files next to it |
| guest native code | bionic_translation `bionic_open`, `bionic_fopen` | gtk only; `stat`, `opendir` and the rest unhooked |
| NDK `ANativeActivity` | `internalDataPath`, `externalDataPath` filled from Java's dirs (`android_app_NativeActivity.c:345-349`) | native code opens them through libc |
| paths returned to apps | `canonicalize0`, `realpath`, `readlink`, `getcwd` (`user.dir`, `System.c`) | would need the reverse mapping (U: full list) |

## Picker and URIs

- `ACTION_OPEN_DOCUMENT`, `GET_CONTENT`, `CREATE_DOCUMENT` and `OPEN_DOCUMENT_TREE` resolve to the
  host's `atl.picker` and reach the `shell` slot's `shell_pick` (`ATLShell.pick`); the app gets
  `content://atl.picked/<grant>/<display name>` URIs that `ATLPickedFiles` opens for that app only,
  on the host path the picker gave (`src/shared/picked_files.c`). Apps get no host paths. C
- No `DocumentsProvider` exists. `DocumentsContract`'s tree helpers build `content://` tree URIs
  from the tree URI's authority (`DocumentsContract.java:101-121`); `OPEN_DOCUMENT_TREE` answers
  `RESULT_CANCELED` on every build, so no tree URI reaches an app. `createDocument` and
  `copyDocument` throw. C
- `ContentResolver` opens `file://` URIs directly; their `query` answers null, as AOSP's.
  `content://` goes to an in-process provider by authority, else null. C
- `ATLMediaContentProvider` picks one file through the same `shell_pick` and answers a null cursor
  when the pick is cancelled; it waits for the pick on the calling thread
  (:=bug-tracker::ATL-213=:). C

## Permissions

- `READ_EXTERNAL_STORAGE` and `WRITE_EXTERNAL_STORAGE` are always granted
  (`content/pm/PackageManager.java` `checkPermission`), with upstream's comment: "we shouldn't just
  automatically grant these once we have bubblewrap set up; for now, the app can access anything it
  wants". `requestPermissions` answers through `onRequestPermissionsResult` from
  `checkSelfPermission`, with no prompt (`Activity.requestPermissions`, :=atl-port::M6b1=:). C
- At ATL's level, 29, both are runtime permissions: Android asks the user (Android
  knowledge). Isolation between apps and from the host is
  :=general-todo::ATL-32=:, later. C for the note.
