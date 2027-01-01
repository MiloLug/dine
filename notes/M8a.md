<!-- SPDX-License-Identifier: MIT -->
# M8a: APK import and launch

Status: updated and reviewed 2027-01-01; no task starts before the user's word. First version 2026-12-28 (`.orchestrator/m8a-plan/M8a.md`).
It takes in what changed since: an ended app starts again in the same Dine, the test rework, the user's answers of 2026-12-29 and 2027-01-01, and that
:=multi-app::MA4=: and :=multi-app::B1=: don't follow soon.
Paths: `S/` = `dine-atl/src/`, `J/` = `dine-atl/src/api-impl/`, `T/` = `dine-atl/tests/`, `H/` = `tests/harness/`, `D/` = `apps/Dine/Sources/Dine/`,
`O/` = `.orchestrator/main-ma3-b1/`.

## What this stage gives

Dine's launcher installs an APK from Files, shows a tile per launcher entry and every installed app in "All apps", starts, closes, updates, deletes and resets apps, in dev and release builds. The check of an
APK's signature becomes the one Android does. An install needs no running app. Apps can install others: each install asks, and is silent where the person allowed it for good or the app lists the permission for silent updates.

It is two stages (the user, 2027-01-01: "let's create M8a1 M8a2"). Each ends with the whole round of suites and a release build, and is pushed by itself:
- **:=atl-port::M8a1=:**: signatures, install, update, delete, Clear data, the launcher, import, Close, the running apps list, installs that apps ask for, :=bug-tracker::ATL-516=:.
- **:=atl-port::M8a2=:**: a second copy of the list of apps, "All apps", the list of add-ons when an app is deleted, a look at many real apps, docs.

## The user's words

`O/answers.md` wins over this plan; its latest entry wins over the earlier ones. In short:
- `+` opens the file picker for one `.apk`; "Open in Dine" too, and its question shows on top of a running app. The original file stays.
- Confirmation with icon, name, version, and a warning for native code (install still allowed). An older version and a minSdk above ATL's device level install after a warning, in Dine's own
  import only. Dine's own folder stays hidden in Files. Another signature is refused; the error offers "Delete the old app and its data, then install", with one more confirmation.
- Updates keep the data. After an install or an update "Open" is offered.
- **Installs that apps ask for: the install window**, "<app> wants to install <app>", with "Cancel" and "Install", each time, however the app asks. No permission window of its own. For an app that lists `INSTALL_PACKAGES` and uses the `PackageInstaller` API the same window has a third button, "Always allow": from then on that app's installs and updates through the API are silent (2027-01-01). An install by an intent always shows the window.
- **Silent updates by default** for an app that lists `UPDATE_PACKAGES_WITHOUT_USER_ACTION`: it updates itself and what it installed itself, through the API, without a question (2027-01-01).
- **Installing is supported in general** (2027-01-01: "don't make any special cases in docs or plans"): permissions, the API used and the registry's `installer` decide, never a package name or a kind of app.
- **Newer Android is the goal, Android 10 isn't** (2027-01-01: "we DO NOT TARGET android 10"): rules come from the newest release; older behaviour is a branch for older apps, by their targetSdk, where they need it.
- **A fake signature is a permission of the app that has it**, not of the one that installs it. Dine's import asks it after the check that the app can be installed; an app that another app installed is asked about at its first opening, and its real signature counts until then. An update with another fake signature asks again.
- **An update of the app on screen doesn't close it**: a message with "Restart" (it closes, is updated and opens again) and "Later" (the update goes in once the app has left the screen). An update that gets lost because Dine ended counts as any other error, so the user is told (2027-01-01).
- **Delete and Clear data close the app by force** and go on even if it doesn't end in time.
- **A simple Close now** (2027-01-01: "simple close in m8a for now, no isolation, optimizations etc."). :=multi-app::MA4=: reworks it.
- A tile per launcher entry. An app without one has none ("apps like that shouldn't be in the launcher"): "All apps" in the launcher's "…" menu lists every installed app with its own icon, name and version, and Delete and Clear data. After the import of an app without an entry the "Installed" window says where to find it. A second tile of a running app opens that entry on top; Back returns to the earlier screen. Deleting names the other tiles when there are several.
- Icons: iOS's rounded square, old icons on a plate; the stored picture is unmasked. Tiles are in the order of installation.
- Names too long for a tile fade out at their end, no "…".
- A long press lifts the tile as on iPhone's home screen ("I really want it"), with the whole name, the version in small grey text under it, and the options **Delete** and **Clear data**, each confirmed, and **Close** while the app runs, not confirmed. Clear data: as freshly installed (files, caches, permission answers); the APK and the crash reports stay.
- Deleting an app that installed others: one closed row in the question, opened like the Details of an error window ("a list with sub-selections, that we can open"), with checkboxes: "Add-ons" (installed by it, without a launcher entry), ticked at first; "Other apps" (installed by it, with an entry), not ticked. "don't make it app specific": the registry's `installer` and the launcher entries decide, never a package name.
- The running apps list: a row per app with icon, name and state, the one used last on top; a tap switches. A running tile has a dot; a tap on an ended one starts the app again.
- Back leaves the launcher as it was. Home resets it (main screen, scrolled to the top) when the gesture begins, also when the gesture is then cancelled (:=general-todo::DINE-16=:).
- Every window looks like iOS's own dialogs: a system alert where its parts suffice, else the parts of `DineWindows`. New windows in English and Spanish.
- Crash windows and install questions share one queue, one at a time.
- An APK with no or a broken signature is refused with an own message.
- A second copy of the list of installed apps, from which a damaged one is restored.
- **Backups of the phone: nothing now, one ticket** (2027-01-01: "no backup tests for now. Add a general ticket for backups"): :=general-todo::DINE-28=:. What leaves this plan for it is in "Moved out".
- **Split packages (`.apks`, `.xapk`) aren't important now**, but the installer has to be modular enough to take new formats later (2027-01-01).
- No compatibility with older Dine data: Dine's data on the phone may be wiped until the run ends, no migration code.

### Questions settled earlier

1. A v1-only APK with targetSdk 30 or higher installs without a warning (the user). Android 11 and newer refuse it (`getMinimumSignatureSchemeVersionForTargetSdk`); Dine is more lenient on purpose, since real apps are signed so.
2. Clear data keeps the app's crash reports (the user): a person clears data mostly because the app crashes, and the reports say why.
3. "Open" after an install that an app asked for: yes, as Android's own installer does, but not when the app hears the result itself (`EXTRA_RETURN_RESULT`, a session). So a silent install, always a session, shows no window.
4. Unsigned APKs stay allowed from the CLI hosts, a path start and Dine's dev screens: they are the developer's own. Dine's import and installs by apps refuse them.
5. MD5-only signatures are refused, since two files with the same MD5 can be made. SHA-1 stays: five real APKs in `third_party/apks` need it. No limit on key sizes, as Android.

### Readings and numbers this plan chose

- An older version: an app may not install one, as on Android (a fixed fault must not come back unseen); a person may, after a warning, since it is their own data (the user). It keeps the data; the warning says that the older version may not be able to read it.
- A minSdk above ATL's device level (`SDK_INT`, 29 today) installs after a warning (the user), since many such apps run all the same. The warning says that, not that the app won't work.
- An app signed by someone else is never an update: it would get the old app's data.
- "Open" after an install of an app with several entries opens the first one, as Android's installer does.
- The plate under an old icon is white, in dark mode too: old icons are drawn for any background and many are dark.
- The source of a package is whoever installed or updated it last (the user). So an add-on that another app or Dine's import installed or updated since doesn't count as the first app's any more, and stays in "All apps" when that one is deleted. Dine's import clears the source, over an app whose APK is missing too: who imports a package by hand takes it over, and no other app updates it silently any more, except one with "Always allow". An install by an intent makes the asking app the source as well; Android does that only when the app names itself (`EXTRA_INSTALLER_PACKAGE_NAME`), a difference on purpose.
- "All apps" has no page per app (the user): a tap on a row opens a menu. It is sorted by name, since here a person looks for one app among all.
- The closed row of the removal question names up to three apps and gives the number from four on (the user). When nothing is ticked, it says what stays.
- A list that changed while the question was open is asked again and says so. Every app that was in the list keeps the user's tick; a new one gets its group's first tick.
- Whether progress shows depends on the kind of install alone, never on its size or how long it takes (the user, 2027-01-01: "we should not make exceptions depending on the app size"). Dine's import and an install by an intent: always, as on Android. A session: none of Dine's, since the asking app shows its own; a silent one has no window at all. No Cancel once the running copy is being closed.
- 20 s for the running copy's end before an update gives up: ATL's own end takes up to 17 s (`S/slots/host.h`). Delete and Clear data don't give up: they go on.
- **`canRequestPackageInstalls()` answers true for every app that may ask** (it declares `REQUEST_INSTALL_PACKAGES` and targets 26 or higher). On Android it is false until the person turned on "Install unknown apps" for the app. That switch only lets an app ask, and here every install asks anyway, so it would be a second window for nothing. Written down as a difference on purpose.
- "Cancel" is for this one install and isn't stored: a stored no would shut the app out, and only this window could undo it.
- "Always allow" stands for the permission `INSTALL_PACKAGES`, which Android gives only to apps that come with the system. An app that doesn't list it gets no such button. A silent install or update shows no warning about native code or a newer minSdk either; what can't be installed is still refused. Given in one window, it also answers the app's other sessions that wait for an answer.
- A silent update needs three things: a session; the asking app lists `UPDATE_PACKAGES_WITHOUT_USER_ACTION`; it is the package's `installer` or the package itself. Android asks for more, which Dine leaves out on purpose. The app has to call `setRequireUserAction(USER_ACTION_NOT_REQUIRED)`: apps do that from API 31 on, and ATL's device level is 29 today, so they wouldn't. And the updated app's targetSdk has to be recent (35 on Android 17): Dine runs older apps too. "Install unknown apps" has to be on for the app: here every app that may ask counts as allowed, so one that a person imported can update itself at once. And two silent updates of one app in quick succession aren't let through: nothing here needs that. An app that asks for a question (`USER_ACTION_REQUIRED`) gets one.
- "Always allow" is taken back by "Reset app permissions", by Clear data of that app and by its removal. No switch per app in Dine: the user's tile menu has Delete, Clear data and Close alone.
- An app's failed install shows a window only when the app doesn't hear the result itself: one that updates twenty others silently would otherwise leave twenty windows. For the same reason the next start names all that Dine's end cut off in one window.
- Dine leaving the front doesn't count as the app leaving the screen: the user comes back to that app and would find it closed, and iOS may stop Dine in the middle. Opening the running apps list doesn't either; switching to another app there does.

## Moved out of this stage

- To :=general-todo::DINE-28=: (backups): which directories are marked as out of the phone's backup, each app's cache and `no_backup` directories, `android:allowBackup="false"`, `AccountManager`'s passwords in a database outside the backup, an import over an app that a restore brought back without its APK. Until then everything of Dine's is in the backup if iOS makes one, as today, accounts with their passwords in plain text too.
- To tickets made at T0: import of `.xapk`, `.apks`, `.apkm`; dragging tiles; getting apps back when both copies of their list are damaged.
- To :=multi-app::MA4=:: each app's memory in the running apps list, "Open again" in the crash window, closing by itself when memory runs short, what an ended app leaves behind.
- Gone for good: the repair of a damaged index (`REINDEX`), since the second copy does its work; "opens after Dine is restarted", since an app starts again; "nothing is deleted when the app doesn't close" (the user).

## Approach


### Signatures

- **v2, v3 and v3.1 in C** over BoringSSL, a port of AOSP 17's verifiers, asked for ATL's `SDK_INT` (29 today) or the APK's higher minSdk: `S/shared/apk_signature.{h,c}`, no JNI, no VM, reads a descriptor. No Java, so nothing an app replaces
  reaches it, in both process modes, and headless tests grade the code Dine runs.
- **v1 stays in Java** on the path :=MA3::T16=: hardened, now with every entry and the stripping check. BoringSSL has no verifier for PKCS#7 signatures (`pkcs7.h:46-51` gives certificates only), so v1 in C would be a
  parser of our own.
- Order: structure of the file, then v3 (v3.1 where its SDK range has that SDK), v2, v1. A block that is there and fails never falls through to a lower scheme. v1 is refused when its `.SF` names a scheme (`X-Android-APK-Signed`) whose block is gone.
- **One archive for every reader.** `java.util.zip` (the v1 check) finds the directory from the file's end, `libziparchive` (manifest, resources, dex) by its stored offset, so one file can hold a genuine archive for the first and another for the second. AOSP has one reader for both. A check in C refuses every file in which the two could differ: on the directory's place, the count and ZIP64 values.
- **The checked bytes are the installed and the shown bytes**: on receipt, or when a session is sealed, the files are copied into new files of the installer (`FICLONE`/`clonefile` where the file system has it, else a copy). That copy is checked, parsed, asked about and renamed into place. A descriptor an app kept points to its old file.
  What stays: an app can write any file of the prefix by its path (:=general-todo::ATL-32=:); apps are trusted in that (`notes/multi-app-support/design.md` "Trust").
- All APKs of an install are checked and must have the base's signers, package name and version code. Signers are stored by themselves, and nothing but an install changes them.
- Rotation (v3's past signers) becomes part of a package's identity: stored, and used by the update rule as in the newest Android (`PackageManagerServiceUtils.verifySignatures`, tag android-17.0.0_r2: `checkCapability` with `INSTALLED_DATA`, or `ROLLBACK` the other way).

### One place knows the file format

What a person picks or an app hands over is a file; what the installer works on is a list of APKs in a staging directory, the base first.
One class, `ATLPackageFile`, turns the first into the second: it gets the descriptors of one install and an empty directory, recognises the format by content, writes the APKs and answers their names, the base first, or says why not.
Today it knows one format: each descriptor is one APK (a session with splits has several). Everything after it takes several APKs already: the signature check of every split, one commit for all, sessions with splits (rows test that).
So a later format is one more branch in this class, its type in Dine's file picker, and a choice of the splits that fit the device. Only a ZIP without a manifest at its top is told apart now: its message says that split packages can't be imported yet.
No plug-in interface is built: there is one format.

### Installing without an app

- One flow class in Java, `ATLInstallFlow`, runs stage, checks, questions, end of the old copy, commit and broadcasts as straight code, one thread per request. In the one-process mode the threads are started by a thread
  of no app made at the VM's start, so no app's end stops them. An exception fails that request only.
- It asks through a new host slot function, `host_ask` (blocks the request's thread, never UIKit's). The embedded host sends a listener event and Dine answers by a call; gtk and cli show today's `AlertDialog`
  in the asking app. A question without an app is answered by the cli host itself from `ATL_DIALOG_ANSWERS`.
- A package is held while its files change, so no tap starts it in between.
- No code of an app runs on such a thread: an app reads its own files and hears its own results on threads of its own.
- Dine's import, delete and clear data are requests without an app; installs by apps are the same requests with one.
- In the one-process mode the running copy is ended and waited for before the files change; in the per-process mode an app that replaces itself is the process, so it ends after the commit, as today.

### What belongs to an installation

Every installation has its own data directory, keys and accounts under a random id that never comes back. One commit in the registry gives a package other data or none; nothing is moved to or from a trash, and only what is written down as given up is ever deleted.
So an old copy that still runs can't reach the new data. That is why Delete and Clear data may go on without waiting for its end; an update keeps the data, so there the old copy has to be gone first.

### Close

`atl_app_close` gives an app no chance to save. Close therefore sends the app to the back first, if it is in front, waits until `onPause` and `onStop` have run, at most 3 s (the user's number), and then ends it as today. A post to the app's main loop after the one of `atl_nav_home` tells that they have run, for an app in the back too. "Restart" of an update uses the same call.

### Tiles

- The registry gets a table `launcher_entries` (package, component, position, label, picture as PNG, plate flag), one row per launcher entry, and a table `app_looks` (package, label, picture, plate flag), one row per installed app: the application's own label and icon, which "All apps" and the windows show. Java writes both in the install's transaction.
- Dine reads it through C in dine-atl (`S/shared/launcher.{h,c}`), over the SQLite library dine-atl links. So tiles show before the VM is up, and there is one source of truth. Dine's own `import SQLite3` and `dine.sqlite` go.
- An app without a launcher entry has no row in `launcher_entries`: that is how Dine and the removal question tell it apart.
- After every change of the registry the listener gets `packages_changed`, and Dine reads again.

### Deleting an app with others

- The question carries a list of choices: every package whose `installer` is the app, without the app itself and without Dine's stand-ins; not what those installed. The answer names the packages to delete. A host that can't show the list names none, and then nothing but the app is deleted.
- iOS's own alert holds no list. `DineWindows` can: its `NoticeCard` already opens a `DisclosureGroup` for Details. The list is a second such part, with SwiftUI's `Toggle` in it.
- All packages of one answer are held together, then removed one after another, the app itself last. So whatever stops it in between, each app is wholly there or wholly gone, and the app is still there to be deleted again with the rest.

### The second copy of the registry

`registry.copy.sqlite` beside `registry.sqlite` is one finished file, made by `VACUUM INTO` a new name, synced, then renamed over the old copy. So there is never half a copy.
It is made after a change is committed and **before the files that the change gave up are deleted**. So an older copy never names files that are gone: at worst a restore brings back an app that was just deleted, or an update's old version, whole.

## Rejected

- Finishing the removals at the next start after a kill: a deletion that goes on when nobody sees it can't be called off; the app is still there and its question lists the rest.
- One transaction for all removals: one app that can't be removed would keep them all.
- v2/v3 in Java over Conscrypt's `NativeCrypto`: every helper class on the way needs the audit of `notes/apk-check.md` again.
- The verifier inside dine-art's Conscrypt library: two repos for one function, and its tests far from the installer's.
- Digesting while copying: two routes to test (sessions, host paths) to save one read of at most some ten MB.
- A trash that app directories are moved into and back from (as today, `.trash`): reviews found ways to lose data in it, by a kill, a failing rename or two trashes of one app.
- Installing a waiting update at Dine's next start: the user wants it told as an error, and the asking app that would hear of it is gone.
- A permission window before the install window, as Android's "Install unknown apps": both would ask about the same install.
- "Always allow" for every app that uses the `PackageInstaller` API: without `INSTALL_PACKAGES` Android asks for each new app, whichever way the app takes.
- Keeping the "always" answer with the installed package or its signer: it is the asking app's permission and goes with that app.
- Dine drives the flow in Swift: a second copy of the rules, ungraded by the headless suites.
- Every request a `PackageInstaller` session: sessions of the system would show in apps' `getAllSessions`; removal doesn't fit one.
- An index file or a cache in Swift for the tiles: a second store that can disagree with the registry.
- `-export_dynamic` for the release build: it would keep every symbol of a dev archive that got in by mistake.

## Facts (read 2026-12-28, checked again 2027-01-01 at dine 5eb9d65, dine-atl 41ad3a94, dine-art 49410e98; nothing was run)

**Signatures**
- `PackageParser.collectCertificates` `J/android/content/pm/PackageParser.java:617-719`: only `AndroidManifest.xml` unless env `ATL_VALIDATE_CERTS` is set (also in `dine-atl/doc/Envs.md:29`). `ATLInstaller.stageDir` parses `names[0]` only.
- What the every-entry loop lets through that AOSP refuses (AOSP: `out/aosp/android-13.0.0_r84/core/java/android/util/jar/StrictJar{File,Verifier}.java`): a stripped v2/v3; a manifest entry without a file; MD5 digests; a jar with one good and
  one that can't be read (`JarVerifier.processEntry` drops that signer; one that doesn't verify throws); more than 10 signers; names as `./x` and `/x`. Refused by both: a file missing from the manifest, signers that differ per entry, duplicate names
  (`dine-art/libcore/ojluni/src/main/native/zip_util.c:731`, `dine-art/libziparchive/zip_cd_entry_map.cc:60`). Skipped by both: `META-INF/`. The `.SF` can be read by `jarFile.getInputStream`.
- The two ZIP readers: `dine-art/libcore/ojluni/src/main/native/zip_util.c:591` `cenpos = endpos - cenlen` (a stub in front is allowed); `dine-art/libziparchive/zip_archive.cc:343` takes the stored offset and refuses only offset + size > end record, so a gap is allowed. Modelled in Python by a reviewer: one file, two contents; not run with the real libraries.
- A PKCS#7 block with attached content is checked against that and not the `.SF` (`SignatureFileVerifier.needSignatureFileBytes`, `JarVerifier.java:300`). `PackageManager.getPackageArchiveInfo` (`:5258`) calls the check too. `ATLRegistry.parseAgain` (`:469`) takes signers anew from the base alone. `commit` looks at signers and version only when `byApp` (`ATLInstaller.java:257`).
- AOSP's block verifiers: `out/aosp/android-17.0.0_r2/core/java/android/util/apk/` `ApkSignatureVerifier`, `ApkSignatureSchemeV2Verifier`, `ApkSignatureSchemeV3Verifier`, `ApkSigningBlockUtils`, `VerityBuilder`, `ZipUtils`.
- **Rules of the blocks.** Ids: v2 `0x7109871a`, v3 `0xf05368c0`, v3.1 `0x1b93ad61`, v3.2 `0x70e1c89f` (post-quantum hybrid, Android 17; ignored).
  Container: the directory ends at the end record, the block ends at the directory; its two sizes are equal; the first pair of an id counts; no ZIP64 (AOSP 17 reads it; ours refuses it, a present limit with a ticket, T0).
  Algorithms: `0x0101`-`0x0104` RSA-PSS and PKCS#1 with SHA-256 or SHA-512, `0x0201`, `0x0202` ECDSA, `0x0301` DSA, `0x0421`, `0x0423`, `0x0425` the same over a verity tree. Unknown ones are skipped, none known is an error; the best goes by its content digest's strength (SHA-512, then verity, then SHA-256; among equals the first), and that one's digest must be there.
  Each signer: the algorithm lists of digests and signatures are equal, the signature covers the signed data, the public key is the first certificate's, compared as that key encoded again and not by the raw bytes in the certificate.
  Content digest: three sections, what stands before the block, the directory and the end record, each in 1 MB chunks of its own; the end record's directory offset is taken as the block's offset. Verity: 40 bytes, the length in it is the file's without the block; the block starts at a multiple of 4096 and is one long.
  v2: 1 to 10 signers, all verified, all digests of one kind equal; attribute `0xbeeff00d` with 3: v3 was stripped.
  v3: signers whose SDK range lacks `sdk` are skipped before anything else of them is checked; none left is an error for v3.0 and "go to v3.0" for v3.1; exactly one may be left; range signed and unsigned equal; rotation attribute `0x3ba06f8c` at most once, each level signed by the one before with the algorithm that one named, no certificate twice, the last is the signer's;
  `0x559f8b02` in v3.0: a v3.1 block with that lowest SDK must be there; `0xc2a6b3ba` in v3.1: for a development release, skipped on ours.
- BoringSSL: `out/linux/prefix/boringssl`, `out/ios/boringssl` (`tools/libexec/build-boringssl.sh`). EVP verifies RSA, RSA-PSS and EC; DSA only by `DSA_check_signature` (`dsa.h:241`). On Linux it is inside `libjavacrypto.so`, hidden by
  `--exclude-libs,ALL` (`dine-art/external/conscrypt/Android.mk:53-55`). The gtk process also has the system's OpenSSL, so our copy in `libtranslation_layer_main.so` must be hidden too. `apps/Dine/Package.swift` links `crypto` already.
- Readers of `mSignatures`: `PackageParser:448`, `PackageManager:5901`, `ATLInstaller:358`, `ATLAccounts:175`, `PackageCodec:149,221`; writers `PackageParser:586,618,688`, `ATLSigHelper:40`. `PackageCodec` stores current signers only and skips `Signature.mFlags`. `mSigningKeys` has no reader.
- `third_party/apks`: v2 only AdaptiveIconDemo; v1+v2 OpenStreetMapViewer, accelerometerdemo, gd_29; v1+v2+v3 vanilla, bouncy, forecastie, chromadoze, currency, uhabits, opensudoku, newpipe; v1 only glTron, multitouch, replicaisland, pixeldungeon,
  demo_app, notepad, flower_finder. Native code: bouncy, OpenStreetMapViewer, newpipe. Largest: newpipe, 16 MB. Most entries: forecastie, 1358 in 4 MB. No v3.1.
- The harness signs v1 only (`H/apk.py:95-98`). Rows that install forged or unsigned APKs and expect success: `session_forged_*` (`H/package.py:488`), `forged-*` (`T/app-ui/installer/installer.py:25-27`), `session_provider_conflict`, `intent_provider_conflict`; `QueryTest.java:91,98`.

**Install**
- `ATLInstallerUi`: `Request` needs `app.main_looper`; `installed()` broadcasts, then `endOld` posts `app::end`, after the commit. `ATLInstaller` needs no app (by reading).
- Sessions: `J/android/atl/ATLInstallSession.java`, `commit` seals, `stage()` renames the session's own files; `setRequireUserAction` is stored and never read.
- Cleared today by an uninstall besides the directories: `removeState` (permissions, accounts), `clearKeys` (keychain service `dine.keystore.<pkg>`). An app's external storage, cache and `java.io.tmpdir` are inside `data/<pkg>`. No WebView store in the iOS backends; gtk's is unchecked.
- `ActivityManager.clearApplicationUserData` returns false (`:858`).
- `ATLLoadedAppManager.claim` (`:58-80`) throws "runs already" while the package runs and waits for a run that is ending, up to 20 s, then A11. A package starts again any number of times (`notes/multi-app-support/design.md` "A package's next run").
- An install commits first and ends the old copy after it (`ATLInstallerUi.endOld`, `:300`), which waits for nothing. Nothing ends a running copy before the files change.
- `ACTION_VIEW` of an APK reaches no installer: the host's file viewer takes it, or nobody (`J/android/atl/ATLShell.java:110`). `canRequestPackageInstalls` answers false (`PackageManager.java:5729`); `ACTION_MANAGE_UNKNOWN_APP_SOURCES` has no handler; `REQUEST_INSTALL_PACKAGES` is never looked at.
- **Android's rules for installs by apps** (android-17.0.0_r2, in `out/aosp`; `services/core/.../pm/` and `packages/PackageInstaller/`):
  - An app that targets 26 or higher and doesn't list `REQUEST_INSTALL_PACKAGES` gets `RESULT_CANCELED` and no window (`InstallStart.java:186`); a session of one that holds `INSTALL_PACKAGES` passes. `canRequestPackageInstalls`: false below 26, a `SecurityException` without the permission in the manifest (`ComputerEngine.java:4056`).
  - Every install by `ACTION_VIEW` or `ACTION_INSTALL_PACKAGE` is confirmed, also for an app that holds `INSTALL_PACKAGES` (`InstallRepository.kt`, `isTrustedSource` and `maybeDeferUserConfirmation`). Afterwards progress, then "installed" with Open and Done, or the result alone with `EXTRA_RETURN_RESULT`.
  - `Session.commit` installs at once when `computeUserActionRequirement` (`PackageInstallerSession.java`) says so: the app holds `INSTALL_PACKAGES`, or the rule for updates holds ("Readings and numbers"). Else the app gets `STATUS_PENDING_USER_ACTION` with an intent for the same window and opens it itself; until then nothing is installed. Afterwards the app hears the status, and no other window comes.
  - `INSTALL_PACKAGES` is `signature|privileged`, `UPDATE_PACKAGES_WITHOUT_USER_ACTION` is `normal` (`core/res/AndroidManifest.xml`).
  - "Update ownership" (Android 14: another installer's update asks once more) isn't built, a present limit with a ticket (T0).
- Several APKs of one package are taken already, the base first (`ATLInstaller.stage`, sessions). One single file is assumed in `ATLInstaller.stage`, `ATLInstallerUi.stage` and `ATLInstallSession.stage`, where each input is one APK, and in `ATLRegistry.holds`, which compares inputs with the stored APKs.
- `isSplitRequired` and `requiredSplitTypes` are read nowhere in `J/`. Android 11 refuses such a base without its splits (`ApkLiteParseUtils.java:350`; `INSTALL_FAILED_MISSING_SPLIT`, -28).
- A minSdk above `SDK_INT` (29 today) is let in by the parser (`PackageParser.java:1152`).

**Tiles and start**
- `Activity.createMainActivity` `J/android/app/Activity.java:204`: takes a class name without looking at the manifest; the default answers an alias with its `targetActivity`; none: `ActivityNotFoundException`. 
- Pictures without an app: no Looper, Handler or app on the drawing path; `AdaptiveIconDrawable:164` falls back to `Resources.getSystem()`; `PackageManager:5212` makes Resources of an APK with framework-res. `PackageManager.getDrawable` passes no theme, so `?attr` in an
  icon fails: load with the application's theme. The record backend decodes PNG and WebP only. An `AssetManager` is freed at a collection (:=bug-tracker::ATL-82=: names what stays); one per install and never per tile all the same.
- `Navigator.run` `D/Navigation.swift:213` finds a running app by its APK path (`:219`, `:243`, `:252`, `:495`), which changes with each version. It doesn't send the app in front to the back. Window ids go by run (`RunningApp.id`).
- Closing: `atl_app_close` runs no callback (`S/shared/nav.h:42`). `atl_nav_home` posts `host_to_back` to the app's main loop, where `onPause` and `onStop` run one after the other (`S/shared/activity.c` `move_task`). Nothing tells a caller that they are done when the app is in the back already; posts run in order, so a post made after it runs after them.
- The running apps list is a placeholder (`AppsListController`, `D/Navigation.swift:802`).
- `WindowQueue` appends in order; only the stuck window goes first.
- `installer` (`packages`) is the asking app at each install and update (`ATLInstallerUi.java:175`, `ATLInstallSession.java:392`); an app can change only its own (`PackageManager.setInstallerPackageName`) and `generation` doesn't change with that. `ATLInstaller.uninstall` leaves the name of a removed installer in the other rows; Android clears it (`Settings.removeInstallerPackageStatus`, android-17.0.0_r2).
- Registry: `ATLRegistry.java:35-60`, `SCHEMA_VERSION` 1, another version throws. Its sweep at opening puts trash back while the package has a row (`:605-619`); `.trash` is in the prefix, `.staging` in `apps/` (`:542`).

**Release**
- xtool links with `ld64.lld`; both builds `-dead_strip`, only debug `-rdynamic`. Exported `Java_*`: debug 713, release 0. ART resolves by `dlsym` within the names of `libjnisymbols.a` (`tools/libexec/jni-symbols.sh`).
- The dev markers for `D/Dev/` and artbridge's `dev.cpp` are `DINE_TEST_PREFIX`, `DINE_HOLD_VM` and `DINE_FAIL_VM` since :=MA3::T20=: (`DEV_MARKERS` in `tools/py/dine/ios.py`).
- `apps/Dine/Resources/Info.plist` has no document types; `merge_info_plist` fails on a key accord sets too.

## Unverified (the task that meets one checks it first and records the answer)

- Which type identifier iOS 27 gives a `.apk` file, with and without our own imported type (:=M8a::T9=:).
- That an adaptive icon draws on a thread of no app and no Looper, on the phone too (:=M8a::T5=:).
- That `--exclude-libs,libcrypto.a` keeps two BoringSSL and one OpenSSL apart in the gtk process: one https request in the private copy worked (:=M8a::T1=:).
- That the forgeries of :=M8a::T2=: step 1 work on today's code, by reading only so far.
- That `-exported_symbols_list` in the release link keeps the natives under `-dead_strip` (:=M8a::T3=:).
- The time and memory of the whole-file check on the phone, and of v1 with every entry (:=M8a::T1=:, :=M8a::T2=:).
- That a navigation change at the Home gesture's begin isn't dropped by UIKit (:=M8a::T8=:).
- That xtool installs the document types so that Files offers Dine (:=M8a::T9=:).
- The time of `VACUUM INTO` and of `integrity_check` on the phone with fifty apps' pictures in the registry (:=M8a::T18=:).
- That SwiftUI's `Toggle(sources:isOn:)` shows and speaks a mixed state on iOS 27 with a style of our own (:=M8a::T19=:).

## Rules every task follows

- `CLAUDE.md` in full, `O/common.md` "Deciding" and "Checkout, builds, phone", `O/answers.md`, which wins over this plan where they differ (tell the orchestrator).
- One checkout, no git writes. The orchestrator hands out the locks: Linux ATL builds, the ART build and its install, the phone. After a Linux ATL build `tools/dine ios build-atl`; before phone work `tools/dine ios run`. Never two Linux ATL builds at once, nothing heavy beside a phone suite.
- After phone work: `tools/dine dbg start-server; tools/dine dbg fresh; bash .orchestrator/main-ma3-b1/blank.sh`. The screen is black in every gap between tests. Never lock the phone, never change its brightness. A certificate prompt is answered no and reported.
- Tests: `tests/README.md` "Where a test goes". While a task develops: `tools/dine test phone installer launcher windows`; the whole pack at its end when it touches the phone. Expected values come from Android's source, its docs or CTS; a difference is an expected failure with a ticket, a difference on purpose is named in `notes/decisions.md`.
- What only the one-process mode needs costs the per-process mode nothing. The mode is asked for (`ATL_ONE_PROCESS`, `isOneProcess()`), never "iOS".
- New state kept by package is dropped in `ATLLoadedAppManager.prepare` or keyed by run. A service in `S/shared` that keeps something for an app asks `atl_app_services_over(app)` under its own lock before it takes it on.
- License: AOSP (Apache), MIT, BSD, public domain. Ported AOSP code gets its row in `dine-atl/licensing/AOSP.md`. Never open upstream ATL's GPL code or pre-rewrite versions in git history. No third-party APK is committed.
- C calls Java only through `jc_*` (`S/jni_calls/jni_calls.list`). UIKit's thread never waits for Java. After a changed C header `tools/dine ios run` (it renews the module maps).
- A present limit is written as a limit with its owner, never as a design; its ticket exists before a push. Nothing is built, stored or left out because :=multi-app::MA4=: or :=multi-app::B1=: might need it. A workaround is not taken: ask.
- A test counts only after a run where it fails without the change; the result file names that run. `--update-expectations` with a reason per changed entry.
- A defect outside the task gets a ticket text for the orchestrator. Comments: `~/.claude/rules/comments.md`. IDs in notes as `notes/README.md` says.
- The PC's `~/.dine` is moved aside under a new name each time; nothing that lies there is overwritten or deleted. Dine's data on the phone may be wiped (the user, 2026-12-28).
- A patch is saved in the task's directory after each step that builds.
- A task that meets its second compaction stops at a working state and is launched again from its result file.

## Tasks

:=atl-port::M8a1=:, one after another unless it says otherwise: :=M8a::T0=:, :=M8a::T1=:, :=M8a::T2=:, :=M8a::T15=:, the two reviews of the signature part; :=M8a::T3=: and :=M8a::T4=: beside them (superproject; the phone at their end); then :=M8a::T5=:, :=M8a::T6=:, :=M8a::T21=:, :=M8a::T17=:, :=M8a::T14=:,
the review on data loss, :=M8a::T7=:, :=M8a::T20=:, :=M8a::T8=:, :=M8a::T9=:, :=M8a::T10=:, :=M8a::T22=:, :=M8a::T12=:.
:=atl-port::M8a2=:: :=M8a::T18=:, :=M8a::T16=:, :=M8a::T19=:, :=M8a::T11=:, :=M8a::T13=:, :=M8a::T12=: again.
No APK from outside can be imported before the signature part is reviewed. Nothing is pushed between :=M8a::T21=: and the review after :=M8a::T14=:: until then a Delete that goes on past a hung app still shares its data directory with the next install. Limits until :=atl-port::M8a2=:: an app without a launcher entry can't be found or deleted in Dine, add-ons that stay behind when their app is deleted among them (and :=M8a::T19=:'s list won't group those later, since their `installer` is cleared); a damaged registry leaves every app out of reach, its files kept.

### T0 (orchestrator, before the run)

`notes/README.md` gets the namespace `M8a`. Tickets: import of `.xapk`, `.apks`, `.apkm`; dragging tiles; getting apps back when both copies of their list are damaged, with a way to delete what lies aside; the fake signature of an app without a launcher entry (:=M8a::T20=: step 4); APKs with ZIP64 records; update ownership; `Session.transfer`; the note at :=general-todo::DINE-18=: that the reset goes to Dine's settings.
Owner lines: :=bug-tracker::ATL-35=:, :=general-todo::DINE-15=:, :=general-todo::TOOL-41=: get M8a. Baseline: the recorded round of the test rework (`O/tests-report.md`). HEADs, trees and the phone's build are checked, not taken from here.
Of the two faults proposed for this stage :=bug-tracker::ATL-516=: joins it (:=M8a::T22=:) and :=bug-tracker::ATL-520=: doesn't (the user, 2027-01-01).

### T1: Signature blocks and the file's structure, in C

Repos: dine-atl (`S/shared/apk_signature.{h,c}`, `meson.build`, `tests/shared/apk_signature_test.c`, `licensing/AOSP.md`), superproject (`H/apk.py`). Locks: Linux ATL; the phone for step 5.
1. First: link `libcrypto.a` into `libtranslation_layer_main.so` with `-Wl,--exclude-libs,libcrypto.a`; `nm -D` shows none of its symbols, the gtk build starts an app that opens https. Fails: stop and report.
2. `atl_apk_signature_read(int fd, int sdk, struct atl_apk_signature *out)`: "none" (no v2, v3 or v3.1 pair, also when a block holds only other pairs), "signed" (scheme, current certificates in DER, past ones with their flags) or "broken" with a one-line reason. A port of the rules in Facts "Rules of the blocks", without v3.2.
   `sdk` is the greater of ATL's `SDK_INT` (29 today) and the APK's minSdk: `apksigner` gives a rotated APK with minSdk 33 a v3.0 signer for 33 and up only, and such an APK installs after a warning.
   Once the block's magic stands before the directory, a malformation up to the wanted pair is "broken": stricter than AOSP, which reads on with v1 after some; what follows that pair isn't judged. Sizes and counts from the file are checked before use; the file is read by `pread` in 1 MB chunks, never mapped (a file that shrinks under a mapping kills the process).
3. `atl_apk_structure_check(int fd, bool entries)`: both ZIP readers must see one and the same archive. Always: the last end record's comment ends the file; directory offset + size = the end record's offset; no ZIP64 locator, record or marker value, in entries too; the number of records is the number of entries in the directory; the first bytes are a local header; no name twice. With `entries`, for v1 only (no block signs the headers there):
   each entry's local header has its name, and its sizes and CRC unless its descriptor flag is set, as `zip_archive.cc` `FindEntry` asks. Allowed, and all in the corpus: gaps between entries, padding before the block, descriptors with sizes filled in too. A valid v2 or v3 file isn't refused for an odd local header. Else "broken".
4. Tests. The harness signs with chosen schemes, lineage, rotation SDK and verity (this `apksigner`, 0.9, has the options). **A small block writer** in the harness signs any signed data with a test key: `apksigner` can't write a correctly signed block that is wrong inside, and changed bytes break the signature first, so such a test would stay green without its rule. v3.1 is tested through `sdk` 33 (for 32 and less `apksigner` writes v3.0).
   The native test has per rule one APK that breaks only it. A script compares our answer with `apksigner verify`, with `--min-sdk-version` and `--max-sdk-version` both at `SDK_INT` (29 today) and then both at 35, so that v3.1 is compared too, over `third_party/apks` and the test APKs of AOSP's `platform/tools/apksig` (Apache; fetched at a pinned tag into a gitignored directory, never committed), each difference explained. A run with random changed bytes under the address sanitizer.
   A row on the headless build reads each APK of the corpus, and changed files that pass step 3, with both readers and compares names and contents; it names the files that are missing instead of passing.
5. On the phone: time and peak memory for the largest APK (16 MB). Threads for the chunk digests only if that shows a need.
Steps 1 to 4 are written and reviewed twice: `.orchestrator/m8a/tasks/01-block-verifier/result.md`, patches beside it. What is left is the port and step 5.
At the port (dry run of 2027-01-01): `wip-dine-atl.patch` applies; of `wip-tests.patch` `H/apk.py`, `H/package.py` and `tests/README.md` don't, and `H/test_apk.py` exists since the test rework with other tests: these are merged by hand, and the patch's old suite names follow `out/handoff/phone-tests/renamed.tsv`. Then the iOS build of ATL and the app-ui, apps and app-code suites with BoringSSL and zlib linked, all before its commit. Two of them in any case:
- The old framework suite `platform` on gtk hit its 120 s limit twice in the copy, once in an X509 test, and this task links a crypto library: load alone isn't taken as the cause. The app-code suites that hold its tests now (`renamed.tsv`) run in turn on the unchanged and the changed tree, at least three times each at the same load, and the times are compared. Is the changed tree slower, or does it hang: the cause is found; the limit isn't raised.
- `crashes:beside-pre-draw` passes 20 of 20 (:=bug-tracker::ATL-501=: is fixed). If not, that ticket wasn't its cause, and the cause is looked for.
Done when: every rule in Facts has a test that fails with the rule removed; no unexplained difference; the numbers are in the result.

### T2: The signers of an install

Repos: dine-atl (`PackageParser`, `ATLInstaller`, `ATLInstallSession`, `ATLInstallerUi`, `ATLRegistry`, `PackageCodec`, `SigningInfo`, `Signature`, `PackageManager`, `ATLAccounts`, JNI, `T/package`, `T/app-ui/installer/installer.py`, `doc/Envs.md`), superproject (`H/package.py`, `notes/apk-check.md`); dine-art's jar verifier for step 2. Locks: Linux ATL, ART if libcore changes, phone for step 8.
1. First: the two forgeries below as rows on the unchanged code, so that they are known to work: (a) an evil archive in front of a genuine v1 APK, both directories with the same offset, size and count: Java's reader takes the genuine one, `libziparchive` the evil one; (b) a v1+v2 APK without its block, the `.SF` moved into the PKCS#7 block as attached content and `META-INF/X.SF` changed.
2. `collectCertificates`: structure, blocks, then v1 with the structure's entries. v1 runs on :=MA3::T16=:'s path as it is, over every entry. What AOSP's `StrictJarVerifier` does, listed apart; where libcore's verifier refuses what AOSP skips, it is changed:
   - *skipped, the signer doesn't count:* a signature block without its external `.SF`; a `.SF` that can't be parsed or has no `Signature-Version`; a `.SF` with entries that the manifest lacks and whose manifest digest doesn't fit (left over from a library's jar; libcore throws "no manifest section"). No signer left: broken.
   - *broken:* a block whose signature doesn't verify, beside a good one too; more than 10 blocks; a manifest entry without a file; an entry without a digest or with other signers than the rest; a name twice in the manifest (`StrictJarManifestReader.java:76`; here `ManifestDigester` keeps the last section and `Manifest` merges them, which opens a forgery).
   - *digests*, of entries and of the `.SF` for the manifest, its main attributes and its sections: all that are present must fit, as now, and at least one of SHA-512, SHA-384, SHA-256, SHA1 must be there.
   - of a block's `SignerInfo`s the first that verifies counts.
   - *stripping:* `X-Android-APK-Signed` of each `.SF` whose block verified; the ids 2 and 3 count, others don't.
   A base that needs splits which aren't there (`isSplitRequired`, `requiredSplitTypes` not empty) is refused as Android does, `INSTALL_FAILED_MISSING_SPLIT`.
   Stricter than AOSP on purpose, and noted in `notes/apk-check.md`: attached content that isn't byte for byte the external `.SF`; signature files or `MANIFEST.MF` whose names are equal but for case; names as `./x` or `/x`. `ATL_VALIDATE_CERTS` and its line in `Envs.md` go.
   :=bug-tracker::ART-84=: is closed by this and by question 5: `jdk.jar.disabledAlgorithms` isn't set, since it doesn't look at entry digests and would refuse MD5withRSA signatures, which AOSP takes.
3. **"Unsigned" is only**: "none" from the block reader and no name under `META-INF/` that ends in `.SF`, `.RSA`, `.DSA` or `.EC`, in any case. All else that doesn't verify is broken, for every caller. `PackageManager.getPackageArchiveInfo` answers null for a broken one.
4. What is copied when: on receipt (an intent, Dine's import) or at a session's seal the files are copied into new files in a staging directory with a random name (Approach); that copy is checked, parsed and shown in the question, and that directory is renamed into place. All ways in go through the one reader of the format (Approach, "One place knows the file format"), which this step makes; from there on everything works on a list of APKs, the base first. Splits: same signers, package and version; unique split names; the base is no split itself (`PackageParser` has no reader of `split`: add one).
5. `byApp` becomes separate permissions of the caller: unsigned, older version, other signers. Hosts have all three, Dine's import the second, apps none. The rules of signers, version and authorities always run in the commit's transaction, against the row and not a cached object. What was confirmed is tied to what the person was told (installed or not, version, signers, warnings), read again from the row: changed meanwhile, the flow begins again. A Clear data meanwhile changes none of it.
   The host-only calls refuse a thread of an app; the path start with an unsigned APK isn't in a release build. An import for a row whose APK is missing is an update as any other.
6. Identity: signers, past signers with flags, and the scheme get their own columns (registry version 2, no migration: `~/.dine` of the PC is moved aside, never deleted; Dine's data on the phone may be wiped). A reparse reads the manifest only and never changes them. Apps get copies of `Signature` objects, whose flags they can set.
   `SigningInfo.getSigningCertificateHistory`, `hasSigningCertificate`, `checkSignatures`, `ATLAccounts`; `GET_SIGNATURES` answers the oldest certificate of a rotated package, as Android does. The update rule is `PackageManagerServiceUtils.verifySignatures` of android-17.0.0_r2 (in `out/aosp`); an old package with several signers needs the same set. A past signer counts only with the flag for that use: INSTALLED_DATA for an update, AUTH for accounts (read AOSP's account service in `out/aosp` first).
7. Rows, on headless and headless-one: the two of step 1; a dex in front of the ZIP; other code under a good manifest; a changed split, a second base as a split; a file changed by a kept descriptor after the seal; each way of a stripped v2 or v3; v1+v2 with only one broken; a manifest section twice with another digest kind; MD5 only in the entries, and only in the `.SF`; a library's left-over `.SF` (installs); a rotated APK with minSdk 33 (installs); unsigned and broken for an app and for a host; rotation forward, back, to a stranger. The `forged-*`, `session_forged_*` and unsigned rows now expect the
   refusal; `session_provider_conflict` and `intent_provider_conflict` get signed APKs; :=MA3::T16=:'s rows stay as tests of the v1 path, so they need APKs that reach it.
8. Time of an install on the phone: v1 with 1358 entries (forecastie's content signed v1 only) and v2 with 16 MB. Both numbers go into the result; from about 3 s on tell the orchestrator before going on.
   The file that is checked is the private copy that is then installed, never the one the user or an app handed over: both calls of :=M8a::T1=: read it several times. :=M8a::T6=: keeps to the same.
9. `notes/apk-check.md` gets the list "where ours differs from a device on purpose" from :=M8a::T1=:'s result, each with its reason and what it could cost a real app. The v1 path stays, so the file stays; its lines on this stage, on the digests and on the file are corrected, and it says what is a limit: apps are trusted (`notes/multi-app-support/design.md` "Trust"), and one that writes other apps' files by path, uses private fields or calls the installer's own classes isn't held off (:=general-todo::ATL-32=:).
Done when: :=bug-tracker::ATL-495=:, :=bug-tracker::ATL-35=: and :=bug-tracker::ART-84=: are closed by rows that fail on the old code; the suites pass.

### T15: Identity and rotation (after T2, before its reviews)

:=M8a::T2=: is steps 1 to 5 and 7 to 9 above without the rotation rows: who signed what is installed. This task is its step 6 with the rotation rows (forward, back, to a stranger, minSdk 33, `GET_SIGNATURES`, the history, accounts) and the registry's columns. Repos and locks as there, without dine-art. Until it is done past signers are read and not stored.

**After T2 and T15:** two independent reviews (opus, medium) of both together, each given the code, `.orchestrator/ma3/tasks/16-tls-providers/ways.md` of :=MA3::T16=: and this section, one asked to have a forged package accepted, one to compare rule by rule with AOSP. Their majors are fixed and reviewed again before :=M8a::T5=: starts.
They are asked by name about what no reviewer has seen, the plan's last fixes: `sdk` as the greater of `SDK_INT` and minSdk; "skipped" against "broken" in v1; a name twice in the manifest; the digest rule for the `.SF` too; the per-entry structure for v1 only; "none" for a block without v2, v3 or v3.1; the first `SignerInfo` that verifies; attached content equal to the `.SF`; the ids 2 and 3 of the stripping check; flags per use of a past signer; and of :=M8a::T1=:'s structure check: a deflated entry without a byte passes, a name ending in "/" with data is refused, the sum against overlapping entries.
A question of its own for both: is the file that was checked always the very private copy that is installed, on every way in (session, intent, Dine's import, splits, the reader of the format), with no moment in which someone else can write to it?

### T3: A release build keeps its natives

Repos: superproject (`tools/libexec/jni-symbols.sh`, `apps/Dine/Package.swift`, `tools/py/dine/ios.py`). Lock: phone, late.
1. `jni-symbols.sh` also writes an exported-symbols list (`_Java_*`, `_JNI_OnLoad_*` of the archives it lists); the release link gets `-exported_symbols_list`.
2. `release_problems` compares the binary's exported `Java_*` with the list: a missing one, and one of a dev archive, fail. Unit test with a binary that lacks one.
3. The release bundle itself needs pushed fork commits, so the full run is at the end of a stage; here the link is tried with the published commits.
Done when: `llvm-nm` counts as many `Java_*` as the list, no dev name among them.

### T4: What the early VM leaves to this stage

Repos: superproject (`native/artbridge`, `D/Navigation.swift`, `D/Dev/`, `notes/dev-reference.md`). Lock: phone.
The VM is made when Dine opens (`Navigator.openVM`, `dine_atl_open`); every app waits for it on a thread of its own (`AtlAppThread`, `artbridge.cpp:276`).
1. That wait becomes one function in artbridge that says ready or failed, for the threads of :=M8a::T6=:'s requests too. A request made before `dine_atl_open` is an error at once, so Dine calls `openVM()` first, as `run()` does, and keeps a request while there is no window to open the VM with (an "Open in" at a cold start, :=M8a::T9=:). The VM failed: the request ends and Dine shows `noVM` again; nothing waits for ever.
2. `DINE_TEST_PREFIX=keep` uses the temporary prefix as the last launch left it, for rows that relaunch Dine; any other value empties it as today. `notes/dev-reference.md` names it.
3. `startBundledApk` sets `DINE_TEST_SCENARIO` and `DINE_TEST_FIXTURES` while the VM's threads may read the environment (`D/Dev/AtlStart.swift:22-26`). The tile passes them another way, or goes.
Tests: a dine-ui row of area `startup` that installs something, relaunches with `keep` and finds it; every phone suite. Step 1's failed and waiting requests get their rows in :=M8a::T6=:.

### T5: Launcher entries in the registry

Repos: dine-atl (`ATLRegistry`, `ATLInstaller`, new `ATLLauncherEntries.java`, `S/shared/launcher.{h,c}`, `S/slots/host.h`, the three hosts, `nav.h`, `S/backends/host/cli/main.c`, `T/package`), superproject (`H/package.py`, `D/Navigation.swift` for the event). Locks: Linux ATL, phone for step 1.
1. First: draw an adaptive, a vector, a PNG and a `?attr` icon on a thread of no app, headless and phone.
2. In the registry's version 2 of :=M8a::T2=:, no migration: `launcher_entries(pkg, position, component, label, icon BLOB, plate, PRIMARY KEY (pkg, position))`; entries are the enabled activities and aliases with MAIN and LAUNCHER, in manifest order; an app with none has no row. `app_looks(pkg PRIMARY KEY, label, icon BLOB, plate)`: one row per installed app, from the application's label and icon. A generated package (`packages.generated`, `ATLGStub`) is Dine's stand-in: no row in either. Label of an entry: its own, else the application's, else the package name; its picture likewise.
   Picture: 192 px square PNG; adaptive: background and foreground over the 72 dp that show, unmasked, `plate` 0; others as they are, `plate` 1; one that can't be drawn: NULL, logged. All are made before the registry's write lock is taken.
3. Labels are in the device's language: the language they were read in is stored, and at the VM's start they are read again when it changed, without the signature check; an app whose APK is missing keeps what is stored. A new `PARSE_VERSION` writes the entries again; `parseAgain` (`ATLRegistry.java:469`) leaves the stored signers.
   The manager of each reading is freed at a collection; checked with a hundred readings, no ticket unless they grow.
4. `launcher.h`: two reads of a prefix, each with its free. The entries, ordered by first installation and position: package, component, label, picture, plate, and the package row's `version_name` (NULL: the APK names none). The apps: package, label, picture (NULL: none that can be drawn), plate, `version_name`, whether it has an entry; no order, Dine sorts by name in the user's language. Needs no VM. Opens without creating, with a busy timeout, closes after each read (Java's switch to WAL fails while another connection holds a new file), and never checkpoints at its close (`SQLITE_DBCONFIG_NO_CKPT_ON_CLOSE`): it can be the first to open a damaged file. No file, an empty one and one without tables are "no apps yet"; another schema or a damaged file is an error of its own, never "no apps".
   `host_packages_changed()` in the slot, listener event `packages_changed`, after the commit, from every path.
5. cli `--launcher` prints both lists (component, label, version, plate, size and digest of the picture); package rows grade them for apps with an alias, several entries, none (in the apps only; an update that adds or drops the only entry changes it), an app whose icon can't be drawn, a generated package (in neither), no version name, labels in two languages, and for the start without `-l`.
6. Version 2 changes for the last time here, so what later tasks store gets its place now: the column `packages.data_id`; the table `pending(what, pkg, id, label, is_update, process)` of :=M8a::T17=: and :=M8a::T21=: (for `asked`, `id` is the staging directory's name; `process` tells a living process from one that is gone, in both modes: a random id per run of the process beside its pid, since a pid comes back); in `meta` a number that every writing transaction raises (:=M8a::T18=:). The column `fake_signature` goes: today's question stores its answer in `permissions` as `FAKE_PACKAGE_SIGNATURE` from here on, and :=M8a::T20=: changes only when it is asked. A task that finds it needs another column raises the version. Registries made since :=M8a::T2=: don't open any more: on the PC `~/.dine` is moved aside under a new name, on the phone Dine's prefix is emptied; the result names the commands.
Tests: the rows above; a reader in the writing process and one in a second process while an install writes; a reader before the first VM of a new prefix.

### T6: Requests without an app: the flow, the questions, the calls

Repos: dine-atl (`ATLInstallFlow.java` new, `ATLInstallerUi`, `ATLLoadedAppManager`, `ATLInstallSession`, `PackageInstaller`, `S/slots/host.h`, the three hosts, `S/shared/{install_text,test_hooks,watchdog,app_end}.{h,c}`, `atl_embedded.h`, `nav.h`, `T/app-ui/installer/installer.py`), superproject (`native/artbridge`, `D/Navigation.swift`, `D/WindowQueue.swift`, `D/DineWindows.swift`, dev control, `H/package.py`).
Locks: Linux ATL, phone.
1. `ATLInstallFlow` as in the Approach, for install and uninstall. Its starter thread is attached with `atl_no_app_group`, as `deliver` in `S/shared/device_delivery.c` does. **No code of an app runs on a flow thread:**
   - bytes of a `content:` URI are copied into staging by a thread of the asking app (as `ATLInstallerUi.stage` today) and handed over closed; if that app ends before, the request is gone;
   - every status to an `IntentSender` is posted to its app's main looper and dropped once that app has ended (today `ATLInstallSession.send`, `sendUninstallStatus` and `sendNotInstalled` end in `onReceive` on the calling thread). Order there: status, broadcasts, end.
   A session's `commit` hands over too and returns; the check no longer runs on the caller's thread.
2. `host_ask(app or NULL, question)` returns the chosen button and the chosen packages. A question holds kind, title, message, the app's version, a list of warnings, up to three buttons, the picture and the choices of a removal (here always empty; :=M8a::T19=: fills it). Its texts are in C in English and Spanish, one table for all hosts, as `failure.c` has them; the launcher's own texts are in it too. A question says whether its app has a launcher entry. Embedded: listener `ask`, call `atl_answer(id, button, packages, count)`;
   `ask`, `packages_changed` and `request_ended` belong to the listener of the VM (`struct atl_embedded_vm_listener`), not to one app's. A request's thread waits for the VM with the function of :=M8a::T4=: step 1.
   A question can be taken back by its id (a second listener event): its window goes, also from the queue, and a late answer to an id that is gone does nothing. "Always allow" and the end of a start need it (:=M8a::T20=:).
   One-process mode, every host: a question lives on when the asking app ends, since a person may be reading it, and the result is dropped. A question without a living app is answered by the cli host itself: from `ATL_DIALOG_ANSWERS`, whose position is kept per request (today per thread, `S/shared/test_hooks.c`), or by a `-c` verb; with neither the request is refused at once. Per-process mode: gtk's and the cli host's dialog goes with the process, a present limit in the ticket of step 5.
3. Order of an install: copy, signature, parse; refusals, each with a window of its own: no APK, no or a broken signature, other signers, provider conflict, splits missing, an older version when an app asks, no space left, a file that can't be read. Each says that nothing was changed. Then the confirmation with its warnings; today's question about a fake signature, until :=M8a::T20=: moves it; hold the package; end of the running copy; commit; release; status, broadcasts, result. The hold and the end are built in :=M8a::T21=:; until then the order around them is today's.
   A question can stay open for hours, so the commit repeats the checks of signers, version, authority and of what the user was told under the lock; changed: the flow starts again at the refusals. **An update whose package was deleted meanwhile ends as failed**; it never becomes a first install, or a silent install would bring back an app the user has just deleted. The registry's lock is never held during a question or the wait for an end; the hold is taken before it.
4. Calls for Dine: install from a descriptor, uninstall, Clear data (:=M8a::T14=:), each with an id; progress events for every request, with the phase (copying and checking, or closing and changing files) and the way in, from which Dine knows whether to show them; `atl_request_cancel(id)`, valid until the hold begins; one event `request_ended` for every request, an app's too: who asked, package, status, a sentence for the user, whether the asking app hears it itself, and a list of packages that weren't deleted, each with its reason (filled by :=M8a::T19=:).
   Dine shows questions with today's `Notice` and `WindowQueue.Key.question(id)`, and the dev control can answer them, so that the phone rows (`installer:app-context`) go on; the final look is :=M8a::T9=:'s.
5. The cli host gets a mode without an app, with verbs for install and uninstall that go through the flow, and it waits for running requests before it exits. Ticket, a present limit: in the per-process mode nothing ends, holds or asks across processes.
Tests: headless-one with no app loaded (install, replace, remove); two requests at once, also for one package; the asking app ended while its question is open; an app that updates itself and one that removes itself; a receiver of the status that blocks and one that throws; a provider that hangs; an exception in the parse gives no D02; an authority taken while the question is open; a request before the VM is ready, and one when the VM failed; a question taken back while it is shown and while it is queued; cancel at each step; each refusal of step 3.
Done when: the rows pass in both modes, gtk's too, and on the phone; each new one seen failing.

### T21: Holding a package, Close, and what Dine's end cuts off

Repos: dine-atl (`ATLInstallFlow`, `ATLLoadedAppManager`, `ATLInstallerUi`, `S/shared/{app_end,watchdog,activity,install_text}.{h,c}`, `nav.h`), superproject (`native/artbridge`, `D/Navigation.swift`, `D/WindowQueue.swift`, `H/package.py`). Locks: Linux ATL, phone.
1. **Holding a package**: from before the end until after the commit no start of it gets through. A start then waits without holding `ATLLoadedAppManager`'s lock (else every app's start stops) and with its start watch paused; a second request for it waits too.
   `claim`'s record per package (today the native handle of its last run alone) gets a second field, the hold. The hold never replaces the last run: after a Delete that went on, the next start still waits for the left-over one.
   The running copy is taken from that handle, not from `peekAppFromPackageName`, which doesn't see an app that is between its claim and the end of `prepare`. "Ended" means `atl_app_is_over`, as `claim` asks it: the event `ended` comes while a start can still go on. Left-over threads after that: go on; they run no code of the app.
2. **Close**: `atl_app_close_saving(app)` as in the Approach, in C, for every caller: the list and the tile, "Restart", an update of a running copy. It returns at once, since UIKit's thread calls it too; a thread of no app waits for the app's post, and stops waiting when the app has an outcome, since an end drops posts. An app that hasn't started yet or is hung is ended at once.
   `onPause` and `onStop` take longer than 3 s: it is ended all the same, without a hang's report. A crash in them is that app's crash, with its window: Dine's `closed`, which hides an app's failure, is set only when the end by force begins. The time in which Dine was suspended doesn't count (`atl_app_end_wait` does this already).
   From its begin the app is *closing*, a state set on UIKit's thread: it can't come to the front any more (`atl_nav_front`), and a tap on its tile is a new start that waits. Else the user types into an app that is ended a second later.
   So `claim` waits for a closing run and for a held package, where today it throws "runs already" (A10) for any run without an outcome. For an update the hold is registered before the app is set to closing, so that a tap in between can't claim the package first. The 20 s of a waiting start count from the begin of the end by force: ATL's own end takes up to 17 s of them, and the 3 s of saving would use up the rest.
   An update waits up to 20 s for the end. Not ended: the request fails, nothing was changed, and the window says what helps: "%s didn't close" / "%s no se ha cerrado"; "Nothing was installed. Close Dine, open it again and install the app then." / "No se ha instalado nada. Cierra Dine, vuelve a abrirlo e instala la aplicación entonces."
   Delete and Clear data end the app by `atl_app_close`, without saving, and wait too, so that the usual case leaves nothing running; after the 20 s they go on.
3. **What Dine's end cuts off is told.** An install or update has a record in `pending` (`what` = asked; fields in :=M8a::T5=: step 6) from the confirmation, or from the end of the checks when nobody is asked, until its commit or failure; "Restart" or "Later" (:=M8a::T20=: step 5) comes after that, so a waiting update has one. At the next opening the staging directories of such records are deleted, and **one window** names them all: "Some installs weren't done" / "Algunas instalaciones no se han completado", with each app's name on its line; for a single one "%s wasn't installed" / "%s no se ha instalado" or "%s wasn't updated" / "%s no se ha actualizado". Text: "Dine closed before it was done. Install it again." / "Dine se cerró antes de terminar. Vuelve a instalarla.", for several "Dine closed before they were done. Install them again." / "Dine se cerró antes de terminar. Vuelve a instalarlas."
   The window's answer removes the records it named and no others, so a second kill loses nothing. In both modes only records of a process that is gone count: the clean-up runs beside new requests, and two processes can share a prefix. A Delete or Clear data that is cut off before its commit isn't told: the app is simply still there.
Tests: a hung running copy; a start in the held time; an update while the app is between its claim and its load; a start after a Delete whose old run goes on; Dine killed at each step after the confirmation, then the next opening, and killed again before the window is answered; twenty at once.
Close: an app in front writes a file in `onStop`, and it is there after Close; the same for one in the back whose `onStop` still runs; one that blocks in `onStop` is gone after 3 s; one that crashes there shows its window; one that is still starting; a tap on its tile while it closes: a new run comes, and the old one has saved; the same while an update closes it: the new run is the new version.
Done when: the rows pass, each new one seen failing, and on the phone.

### T17: What belongs to an installation: its id and what is given up

Repos: dine-atl (`ATLInstaller`, `ATLRegistry`, `ATLAccountStore`, `ATLAccounts`, `ATLKeystore` and `AndroidKeyStoreSpi`, `ATLLoadedApp`, `Context` and `ContextImpl`, `S/shared/startup`, `T/package`), superproject (`H/package.py`). Locks: Linux ATL, then `tools/dine ios build-atl` and `ios run`, phone.
Tests that expect the old paths and change here: `H/package.py` (`data/<pkg>` in several rows; the row `sweep` tests the trash and the delete of versions without a row: the first goes, the second turns round to "stays") and `T/package`'s `QueryTest.java`.
1. **Identity.** `packages.data_id`: a random id of 128 bits (32 hex digits) for the data of one installation. New at a first install (over a stand-in of Dine's too, and for the stand-in that comes back), at a delete and install and at Clear data; an update keeps it.
   - The data directory is `data/<data_id>/<pkg>` (its last part stays the package name, as on Android), built in one place, `ATLRegistry.dataDir`, from the row.
   - Keys and accounts are stored under package and `data_id` (the keystore's service becomes `dine.keystore.<pkg>.<data_id>`), so nobody but the installation that wrote them ever finds them again.
   - A row of `permissions` is written only in a transaction that finds the package's row with the `data_id` of the app the question was about; else the answer is dropped. An answer given inside an install, before its commit, travels with the request, and the commit writes it. A question can outlive its app, and another signer's app of the same name must not get the answer.
   - A running app carries the id it was loaded with: its data directory, `ATLAccounts.self()`, `ATLAccountStore.isOwner` and the keystore go by that, not by the uid and not by the row of the moment. So an old copy that still runs beside its successor reads and writes nothing of it. Not the uid: it stays the same over a stand-in and a delete and install, and `next_uid` starts anew with a new registry.
   - One function makes a data directory. The start calls it (`S/shared/startup.c` today) and `Context`'s private directories do, for another package's context too; an install makes none. It makes nothing for an id that no row names (another app may still hold the old context of a package that was cleared or removed), logged. A path that an app builds by itself can still bring such a directory back, which then stays: a present limit, in T0's ticket.
2. **What is given up is written down, then deleted.** The table `pending` of the registry's version 2 (:=M8a::T5=: step 6), `what` = data, keys, accounts, apk (`id`: the version's directory), new (the same for an install that hasn't finished) or asked (:=M8a::T21=: step 3). Before a delete, `pkg` and `id` must each be one whole path component of the expected form, else nothing is deleted and it is logged.
   - A version's directory is `apps/<pkg>/<versionCode>-<32 random hex digits>`, made up before its record is written; `next_serial` stays for `generation` alone. With today's serial a new registry would start at 1 again and meet the old names.
   - An uninstall is one commit: the row, its permission answers and lookups out, four records in. An update writes `apk` for the old version. `.trash`, `putBack`, `restore` and `strayVersions` go, and so do `clearKeys` before the commit and the accounts in `removeState`. A commit that is killed or fails has changed nothing. A COMMIT that throws can be stored all the same: the row is read again under the lock, as `commitStored` does today; if it can't be read, the window says that Dine can't tell whether it was deleted / "Dine no puede saber si se ha eliminado", never that nothing was.
   - An install first commits a `new` record with its directory's name, then under one write lock looks whether that record still stands (else it gives the lock back, commits the record again and starts over), moves the APKs there, syncs as today, and commits the row and the record's end together.
   - After its commit a request carries out its records before it releases the package (one whose own app asked for its data or itself to go: after that app's end), and at every opening a thread of its own does what is left, after `ATLRegistry.get()` returned, so neither a start nor the opening waits for it. First it looks whether a row names the id or the directory: then the record is dropped and nothing deleted. `new` is read again, carried out and taken out in one transaction under the write lock, since an install may be at it; the others without, since their id never comes back. A failure is one line in the log, never one of the request, and is tried at the next opening. `apps/<pkg>` goes by `rmdir` when it is empty.
   - Where the old copy didn't end in time (Delete, Clear data), its directory is deleted all the same; files it still has open live on until it ends, and what it writes into the removed directory fails.
   - Nothing else in `apps/` or `data/` is ever deleted: what has neither row nor record stays. Only the staging directory is swept by age, as today.
3. **A damaged registry deletes nothing.** Today SQLite's own handler deletes the file (`DefaultDatabaseErrorHandler`), the sweep at the next opening deletes every APK as a stray, and the first package installed under a name takes over its data, whoever signed it. Steps 1 and 2 end the last two. Here the registry gets an error handler of its own that deletes nothing: the request fails with "Close Dine and open it again.", and an opening that fails shows its reason, never an empty launcher. :=M8a::T18=: adds the restore.
Tests: a kill at each step of an install, an update and an uninstall, then the next opening: wholly the old or wholly the new, and no directory left that neither a row nor a record names; a record with an empty id or one with `/`: nothing deleted; another app that holds the context of a cleared, removed or newly installed package asks for its files: no directory comes back; an uninstall whose files can't be deleted succeeds, and they go at a later opening; two installs of one package at once, and an opening while an install is at its files; a removal of `gms.apk` (a stand-in comes back), then a package of the same name with other signers: it reads no file, account, password, token, visibility or key of the old one, also when the delete fails again at the next opening;
in the per-process mode a copy that runs through a removal and a new install sees nothing of the new app, and the reverse; an account with the name of one that was given up can be added; an app is removed and a stranger of its name installed while its permission question is open: the answer is stored nowhere; a registry of garbage: every byte of it and everything in `apps/` and `data/` is still there.
Done when: these pass, each new one seen failing, and no row deletes a file of an app that wasn't given up.

### T14: Uninstall, delete and install, Clear data

Repos: dine-atl (`ATLInstaller`, `ATLRegistry`, `ATLInstallFlow`, `ATLInstallerUi`, `ATLLoadedAppManager`, `ActivityManager`, `T/package`), superproject (`native/artbridge`, `H/package.py`, `D/Dev/DevControl.swift`). Locks: Linux ATL, then `tools/dine ios build-atl` and `ios run`, and the phone for the installer rows.
Every change here is one commit by :=M8a::T17=:: before it nothing has changed, after it the old data is out of reach, whether its delete works or not.
1. **Delete and install** (other signers, Dine's import only): the error offers "Delete the old app and its data, then install", a second confirmation, then an install whose commit takes the old row and its permission answers out, puts the new row in with a new `data_id`, and writes the old one's four records.
2. **Clear data**: one commit: the permission answers go, "Always allow" among them, the row gets a new `data_id` and a new `generation`, the records data, keys and accounts of the old id come. `ACTION_PACKAGE_DATA_CLEARED` to running apps. `clearApplicationUserData()` does it for the caller, whose process or app then ends.
3. **Uninstall.** In its transaction every row whose `installer` is the removed app loses that name, as on Android, by an UPDATE of that column alone, `generation` stays; step 1 does the same, since the new app has other signers. Else a stranger under the old name would count as their source. For the same reason a commit stores the asking app as installer only while that app's row is there with the `data_id` and the signers it had when it asked; else none.
4. The running copy is ended first, by force (:=M8a::T21=: step 2); after 20 s the request goes on. Such a left-over run has no entry in the running apps list any more. A new installation of the same package starts when the old run is over, as any next run (`design.md`), else A11.
5. The dev control's `reset` is Clear data for every installed package, then it empties `reports` itself: Clear data keeps those, and the suites count on none.
Tests: a kill before and after each commit, then the next opening; a commit that fails: the app starts with its data, keys and accounts; two processes, one opening the registry while the other clears; after a clear and after a delete and install no old file, key or account can be read, also when their delete fails twice, by the app, a new one of that name, or a copy that runs through it in another process, and the new data survives every later opening; an app that took the rights from its own directory can be deleted and cleared;
an app whose main thread is blocked, and one with a thread that never ends, are deleted and cleared, and what the old copy writes afterwards is found nowhere; an installer removed while its install question is open.

**After T14 a review of its own reads the code of :=M8a::T21=:, :=M8a::T17=: and of this task together**, with one question, "how can a user's data be lost"; that reviewer doesn't get these lists of steps. :=M8a::T18=: and :=M8a::T19=: get the same review in :=atl-port::M8a2=:.

### T20: Installs that apps ask for

Repos: dine-atl (`ATLInstallFlow`, `ATLInstallerUi`, `ATLInstallSession`, `PackageManager`, `ATLPermissions`, `ATLInstaller`, `S/shared/install_text`, `T/app-ui/installer`, `T/app-code` `installer`), superproject (`D/`, `notes/decisions.md`). Locks: Linux ATL, phone.
1. The rules are Facts "Android's rules for installs by apps". Read first at the same tag, not read yet: what the asking app hears after a cancel and a failure by each way in, and the rules of an uninstall (`PackageInstallerService.uninstall`, the uninstall part of `PackageInstaller`). What differs from the steps below goes to the orchestrator.
2. **The install window**: "%s wants to install %s" / "%s quiere instalar %s" ("... to update ..."), with the new app's icon, version and warnings, "Cancel" / "Cancelar" and "Install" / "Instalar" ("Update" / "Actualizar"). It comes for `ACTION_INSTALL_PACKAGE`, for `ACTION_VIEW` of an APK (by its MIME type or a `.apk` name; today no installer gets it) and for the confirmation of a session. By an intent, progress before and after the question as in :=M8a::T9=: step 3, then "Installed", unless the app hears the result itself. By a session neither: the app hears the status.
   For a session of an app that lists `INSTALL_PACKAGES` there is a third button, "Always allow" / "Permitir siempre": this one is installed and the answer stored.
   One function decides whether a request asks; the flow calls it, and nobody else judges:

   | Way in | The asking app | New app | Update of itself or of what it installed | Any other update |
   |---|---|---|---|---|
   | intent | any | asks | asks | asks |
   | session | neither permission | asks | asks | asks |
   | session | lists `UPDATE_PACKAGES_WITHOUT_USER_ACTION` | asks | silent | asks |
   | session | "Always allow" stored | silent | silent | silent |

   A session that set `USER_ACTION_REQUIRED` asks in every row. The last row needs both, the permission in the asking app's manifest and the stored answer; a commit of a version that doesn't list it deletes the answer.
   Every commit of a session goes to the flow, since only the checks tell the package. Then it installs, or sends `STATUS_PENDING_USER_ACTION` and gives its thread back; the window comes when the app starts that intent, and the request is judged anew then. A silent session has no window at all.
   **The session's owner is judged, never who starts the intent**: today `ATLInstallerUi.askSession` takes the starter, and a starter that isn't the owner gets `RESULT_CANCELED`, the session staying as it was, as on Android (`InstallRepository.kt`, `isCallerSessionOwner`). A session is bound to its owner's `data_id`, not to its name (`ATLInstallSession.owner` today), and is abandoned, its window taken back, at the owner's removal and at its Clear data, which gives a new `data_id`. A commit by a run whose `data_id` no row has is refused. Else a later app of the same name with "Always allow" would carry it out.
   The answer is a row of the table `permissions`, pkg = the asking app, name `android.permission.INSTALL_PACKAGES`, so `checkSelfPermission` answers granted from then on, as it would on Android. `requestPermissions` can't ask for it. It goes with "Reset app permissions", Clear data and the app's removal. It doesn't cover uninstalls: a person always answers those.
   It also answers the app's other sessions whose window is open or queued, except those with `USER_ACTION_REQUIRED`. Whether a request is silent is judged once more in the commit: an app that lost the right meanwhile, or is no longer the package's `installer`, asks. So it is judged before the hold as well, and in the commit again. Found only there: the hold is released, the `pending` record dropped, `STATUS_PENDING_USER_ACTION` sent and the thread given back; an app that "Restart" had closed opens again.
   Two calls that only look at this permission change with it: `PackageInstaller.installExistingPackage` (`:580`) would return without a word, so it reports a failure by its status; `ATLInstallSession.transfer` stays refused, with a true message, a present limit with a ticket (T0).
   `SessionInfo` and `SessionParams` keep what an app sets by `setRequireUserAction`; only `USER_ACTION_REQUIRED` changes something.
3. An app that targets 26 or higher is refused (`RESULT_CANCELED` for an intent, a final failure status for a session, which one by step 1's reading; no window, one line in the log) when it asks by an intent without `REQUEST_INSTALL_PACKAGES`, and by a session when it lists neither that nor `INSTALL_PACKAGES`. `canRequestPackageInstalls()` as in "Readings and numbers"; else Android's answers (false, `SecurityException`).
   `ACTION_MANAGE_UNKNOWN_APP_SOURCES` answers `RESULT_OK` without a window for an app that may ask: there is no switch to show.
4. **Fake signature.** The answer is a row of `permissions` of the app that has it (`FAKE_PACKAGE_SIGNATURE`: allowed or denied; no row: not asked). An answer given outside an install is stored only if the row's `generation` is still the one that was asked about; the import's is written by its commit. Dine's import asks right after its confirmation, once it is known that the app can be installed. Else it is asked at the app's first opening by a person, before any code of it runs, on the start's own thread with the start watch paused; the question names the app alone. Until then its real signature counts. A commit whose version names another fake signature removes the row. A start that ends takes its open question with it. A package's code that another app loads starts nothing and asks nothing: so an app without a launcher entry that another app installed keeps its real signature, a present limit with a ticket (T0).
5. **An update of the app on screen**, whoever asks, Dine's import too: after all checks, before the hold, the question "An update for %s is ready" / "Hay una actualización de %s lista", "Restart" and "Later" / "Reiniciar", "Más tarde". Restart: :=M8a::T21=:'s saving close, the update, and the app opens again. The update fails after the app was closed: the old version opens again if it has ended, and the error shows over it. Later: `host_ask` stays unanswered, and the host answers it as soon as the app has left the screen or has ended ("Readings and numbers" says what counts); then it is closed and updated without being opened. That it isn't on screen and that it is closing are found and set in one step on UIKit's thread. The app was deleted meanwhile: the update ends (:=M8a::T6=: step 3), without a window.
   An app that updates itself gets the same question; it doesn't run any more when the status comes, so nobody hears it. A second update of the same app waits behind the first and is then checked anew. Dine ends while it waits: :=M8a::T21=: step 3 tells it. An app in the back is closed and updated at once.
   The per-process hosts have no such question: there an app's process ends after its update, as today.
Tests (headless-one, the phone for the windows): each cell of the table, `ACTION_VIEW` and `ACTION_INSTALL_PACKAGE` both; the third button only where the table's last row can come from; a silent update of an app that the asker installed, then the same after somebody else updated it (asks); an update of the asking app itself; `USER_ACTION_REQUIRED` under "Always allow" (asks); a silent request for an older version and one with other signers (refused, no window, the status says it); "Always allow" taken back by the reset and by Clear data, also between a request's checks and its commit, and not inherited by a new app of the same name; `checkSelfPermission` before and after; `canRequestPackageInstalls` and the refusal by targetSdk 25 and 26, with neither permission, with each alone, by both ways in; an app that starts the confirmation of another app's session (refused); the asking app deleted with a session waiting, a stranger of its name with "Always allow" installed: that session is gone; an update that drops `INSTALL_PACKAGES`, then one that lists it again (asks); a session update of an app that the asker had installed by an intent (silent), and after a person imported it over (asks); a silent session shows no window; its owner's data cleared while its window is open (the window goes, the session too); the right lost between the hold and the commit (it asks, the app can start meanwhile, and a kill then reports nothing); "Later", then a crash window and another app's install both show; twenty silent updates at once: no window; twenty new apps at once, "Always allow" in the first window: no second one, all twenty are in; the asking app deleted and a stranger of its name installed while its question is open, then "Always allow": the stranger has nothing; the fake signature at the import, at the first opening, denied, after an update with another and after one with the same; the update of the app on screen: Restart (its `onStop` has written, it is open again in the new version), Later then Home, then another app, then the apps list and back (not yet), a crash of it while it waits, Dine killed while it waits, the app deleted while it waits (it stays deleted), its data cleared while it waits (the update goes in), an update that fails after Restart.

### T7: Start by package and entry

Repos: dine-atl (`atl_embedded_config`, `Activity.createMainActivity`, `S/shared/startup.c`, `nav.h`, cli), superproject (`artbridge`, `D/Navigation.swift`, `D/Dev/{AtlStart,DevControl,AtlView}.swift`, `tools/py/dine/{dineui,iosdrive}.py`). Locks: Linux ATL, phone.
1. `package` and `component` in place of `apk` and `activity`, in `dine_atl_run` and `atl_embedded_config` (`atl_embedded_open` takes the same struct for the screen alone). Dine's tiles pass a launcher entry of the package; anything else is refused. An alias resolves to its target, and the Intent keeps the alias's component and gets MAIN and LAUNCHER, as Android's launcher sends. A dev build's start may name any activity, by a field that only `test_hooks` builds have.
2. `atl_nav_open(app, component)`: brings the app to the front. If the entry is on top, or is the one at the task's root, nothing else happens; else it starts on top, on the app's main thread, so Back returns. While the app is still starting the wish is kept and carried out after its first activity is there; a later wish replaces it. (So A, B, Back, B opens B again; A, B, A fronts the app with B on top.)
   Opening an app while another one is in front ("Open" in the "Installed" window over a running app) sends that one to the back first and replaces its container: today `run()` doesn't send it back and `showContainer` returns while a container is up, so the new app would run unseen and the old one never hear that it left.
3. Answers the caller can tell apart: runs already (it comes to the front), is ending (the start waits, as `claim` does; A11 after 20 s), not installed, APK missing ("%s has to be imported again": its tile stays, an import over it is an update, and other apps don't see it as installed).
4. What is keyed by APK path today goes by package: the look-up in `run()`, the entries of ended runs, the control's verbs (`DevControl.swift:155-169,214,288,416`), `dineui.py`, `iosdrive.py`. Window ids stay by run. A dev start installs or finds its bundled APK off the main thread and creates the `RunningApp` when the package is known; until then the control names it by the bundled path, which it maps from then on.
5. The dev screen's tiles and suites keep what they do; an app started there uses the real prefix, so it has a tile from :=M8a::T8=: on; suites keep the temporary prefix.
6. `Navigator.close` uses :=M8a::T21=:'s saving close and removes a stopped entry at once.
Tests: package and app-ui rows with an app of two entries and an alias, with the sequences above and a tap during the start; a phone row that opens one app while another is in front; an update between two starts. Done when they and all phone suites pass on headless-one and the phone.

### T8: The launcher

Repos: superproject (`D/LauncherView`, `AppIconView`, `AppLibrary`, `Navigation`, `EdgeGestures`, `Dev/`, `tools/py/dine/dineui.py`, unit tests). Lock: phone.
1. First, on the phone, with a pushed screen under an app: does UIKit take a change of the path and the scroll position when the Home gesture begins, with an alert, a menu or the keyboard up, and in a fast flick (:=general-todo::DINE-16=: "Trap")? What it drops is corrected after the dismissal: the shown root is compared with the path.
   In the same probe, for the long press of :=M8a::T9=: step 5: a lifted tile while its package goes (`packages_changed`), while a window of `WindowQueue` comes up, and while the app is left or Dine goes to the back; a window that UIKit doesn't show then is shown after the menu has closed, never lost.
2. Tiles from `launcher.h`, read off the main thread, again at `packages_changed`. `AppLibrary` keeps the list only: `dine.sqlite`, its dialog and `import SQLite3` go. No app: a short text that says how to import. A list that can't be read: its reason, never the empty launcher's text. A stopped entry whose package has no row any more goes. The "…" menu with "Reset app permissions" stays (:=general-todo::DINE-18=:) and uses the process's prefix.
3. Tile: rounded square, white plate for old icons, today's `DefaultApp` glyph for an app whose icon can't be drawn, the same one in every window and list; a dot while the app runs; pictures decoded once. Names of 40 characters, large text sizes, dark mode, English and Spanish.
   The name is one line. One that doesn't fit fades out over its last part by a gradient mask, without "…"; one that fits has no mask. The fade is at the end of the name's own direction: a right-to-left name starts at the right and fades at the left, whatever Dine's language is. VoiceOver reads the whole name.
4. A tap starts or fronts by package and component; an ended app's tile starts it again.
5. :=general-todo::DINE-16=:: a task moved back by the app dismisses the container alone. The Home gesture's begin resets path and scroll position; Home without a gesture (accessibility action, dev control, `home()`) resets when it runs. Row: begin, cancel, Back, the launcher at its root and top. `notes/nav-gestures.md` follows.
6. dine-ui: the launcher is known by a fixed accessibility identifier; dev control verbs to import a file of the dev payload and to list tiles. :=general-todo::DINE-15=:: an app imported, shown again after a relaunch that keeps the prefix.
Done when: dine-ui passes, with its mutation runs; screenshots in the result: light, dark, large text, a faded name in both directions.

### T9: Import and its windows

Repos: superproject (`D/`: a new `Imports.swift`, `DineWindows`, `WindowQueue`, `LauncherView`; `Info.plist`), dine-atl (texts, the marker of step 6). Locks: phone, Linux ATL.
1. First: what type iOS gives a `.apk`, alone and with our imported type (`UTImportedTypeDeclarations`, extension `apk`, MIME `application/vnd.android.package-archive`, conforms to `public.data`). The picker allows every type registered for the extension. The list of types stands in one place, beside what `ATLPackageFile` reads.
2. `+` opens `fileImporter`; `CFBundleDocumentTypes` and `LSSupportsOpeningDocumentsInPlace` = true, so no copy is left in an inbox; `UIFileSharingEnabled` isn't set: Dine's folder stays hidden. Both ways: a coordinated read off the main thread (a file in iCloud is loaded first), the descriptor opened inside the security scope and handed to :=M8a::T6=:. An "Open in" at a cold start can come before Dine has its window: the request is kept until `openVM()` has run, then waits for the VM on its own thread (:=M8a::T4=: step 1).
3. `WindowQueue.Key.question(id)`, `Notice` with a picture and rows of warnings. One window per request, from its begin to its end, whose content changes, so that a quick one doesn't flash several: progress with Cancel while the file is copied and checked (`atl_request_cancel`), the question, progress without Cancel while the running copy ends and the files change, then the result. Deletes and Clear data: the question, then progress until they are done. **A request that waits has no window and gives up its place in the queue**: after "Later" (:=M8a::T20=: step 5), behind another request, for a held package. It queues again when it goes on; else one waiting update would hold back every crash window and question for hours. Which installs show progress: "Readings and numbers".
4. "Installed" with Open and Done; for an app without a launcher entry Done alone, and the sentence "It has no screen of its own." / "No tiene pantalla propia." (:=M8a::T16=: adds where it is). Several entries: the first one opens. For an app's request it comes from `request_ended`, by question 3 of "Questions settled earlier"; its error when the app doesn't hear the result itself.
5. **A long press** lifts the tile by the system's component, no imitation: SwiftUI's `contextMenu(menuItems:preview:)`, its corner given by `contentShape(.contextMenuPreview, ...)`; `UIContextMenuInteraction` where that can't do it. What :=M8a::T8=:'s probe found about it holds here.
   The preview shows the picture, the whole name (in as many lines as it needs) and the version name in small grey text under it, or no such line when the APK names none. The menu has Close while the app runs or starts, Clear data, and Delete (names the other tiles, if there are any), and nothing else. VoiceOver reaches the options without the long press.
   The confirmations of Delete and Clear data go through `WindowQueue` too: a system alert beside it could be covered by a crash window. They say that the app closes, when it runs.
6. :=bug-tracker::DINE-24=:: with the report of a lost VM service ATL writes a marker with the reason and the report's name (:=atl-port::M8b=: adds reasons of its own to the same one); the next start shows it once, with Details and Copy, and removes the marker at the answer.
7. Every window in both languages, large text, dark, over an app and over the launcher; VoiceOver labels.
Tests: the window with given values in area `windows`, one real import per connection in area `launcher`, never both in one scenario: the lifted tile by a real press (whole name, version, options, Close only while it runs); install, update, older version, other signature with delete and install, no signature, fake signature, delete, clear data, two at once, a crash window behind a question, a request that Dine's kill cut off. The picker and Files are by hand, or by the UI agent where it reaches them.
Done when: dine-ui passes; a screenshot of each window and of a lifted tile in the result; an APK opened from Files installs.

### T10: Running apps list and Close

Repos: superproject (`D/Navigation.swift`, a new `RunningAppsView.swift`, `notes/nav-gestures.md`), dine-atl (the time of last use). Locks: Linux ATL, phone.
1. **The time of last use** is one value per run of an app, in ATL's record of it (`struct atl_app`), on the monotonic clock, atomic, read in C without the VM. It is set in four places:
   - when the host makes the app (a first start calls neither of the next two);
   - in `want_task` (`S/shared/activity.c`), for front and back by Dine; not in `move_task`, which runs on the app's main thread, so late, or never for a hung app;
   - in `app_to_back`, for the app's own move;
   - when its end begins, only if it was in front: an app that ended in the back keeps the time it was left.
2. A row per app, the one used last on top (the order of the moment the list opens): picture, name, state (starting, running, not responding, closing, stopped with its code). A tap on a running one switches to it; on a stopped one starts it again. It opens and closes as `notes/nav-gestures.md` "Actions" says; the placeholder goes. `notes/nav-gestures.md` "Running apps list" says "used last on top" instead of "newest first". A single app's name comes from the tile it was started by.
3. **Close**: a button in each row, for a stopped one too (it removes the entry). No confirmation (the user). The row says "closing" until the app has ended, then it goes. Closing the app that the list was opened from: dismissing the list then shows the launcher. No memory numbers: :=multi-app::MA4=:.
Done when: dine-ui `gestures` and a new row with three apps pass: started A, B, C, then A again from its tile; the list says A, C, B; B is closed, and the list and the launcher's dots follow. An app whose main thread is blocked, left and passed by another, stands below it and can be closed; one that crashes in the back doesn't move up.

### T18: The second copy of the registry

Repos: dine-atl (`ATLRegistry`, `S/shared/registry_check.c` new, `S/shared/{failure,launcher}`, `nav.h`, the hosts, `T/package`), superproject (`D/Navigation.swift`, `D/DineWindows.swift`, `H/package.py`, dine-ui). Locks: Linux ATL, phone.
1. **The copy** (Approach). A request writes it itself after its commit and before it carries out its `pending` records. Every other change of the registry (permission answers, accounts) is followed by one within a few seconds, several together. Snapshot and rename are made under a lock of their own that holds between threads and processes, so that an older copy never replaces a newer one. The new file is made empty with mode 0600 before `VACUUM INTO` fills it, as the registry holds passwords; the directory is synced after the rename and before anything is deleted.
   No space for the copy: with no record waiting, the old copy stays, since it names no file that is gone. With records waiting, the old copy is deleted and the new one tried at once in the room it left; if that fails too, the records are carried out without one and the copy is tried again after them. Else deleting apps would free nothing on a full phone. Another failure: the records wait.
   **At every opening**, before any record is carried out, the copy is written anew when it is missing or its number in `meta` isn't the registry's: a kill between a commit and its copy would otherwise leave an old copy for good, which names files that are deleted by then.
2. **The check at each opening**, in C, before Java opens the file, with `SQLITE_DBCONFIG_NO_CKPT_ON_CLOSE` (else SQLite writes the `-wal` into the damaged file and deletes it). Damaged is: missing or 0 bytes while a copy or a package in `apps/` is there; `SQLITE_CORRUPT` or `SQLITE_NOTADB`; an `integrity_check` that doesn't say ok; no table `meta` beside packages. Busy, no space, no permission, an I/O error or another schema: reported, nothing is changed. Its time on the phone is measured first; above 20 ms the orchestrator gets the numbers.
3. **The restore**, in this order: the copy is checked the same way, copied to `registry.new` and synced; the damaged `registry.sqlite` and then its `-wal` and `-shm` are moved (in this order: the main file alone could pass the check without its last commits) into the next free number of `<prefix>/aside/`, never over anything; `registry.new` is renamed into place. A kill at any point is the same case again at the next opening: the registry is missing and the copy is there; a `-wal` or `-shm` that still lies there goes aside before the rename. Logged, no window: nothing the user has is lost.
4. **Both bad**: the three files and the copy go aside, a file `damaged` with SQLite's message is written, then a new registry is made. The window "The list of apps was damaged" / "Import your apps again. Their old data was kept, but it isn't used."; "La lista de aplicaciones estaba dañada" / "Vuelve a importar tus aplicaciones. Sus datos anteriores se han conservado, pero no se usan.", code D04, Details and Close, comes at each opening while `damaged` is there; Close removes it. gtk shows it in its failure window; the cli host prints it once.
5. Several processes on one prefix (Linux): each holds a shared `flock` on `<prefix>/registry.lock` while it has the registry open. Who finds damage tries for the exclusive one for up to 2 s and looks again under it; without it the opening is refused with the reason and changes nothing. The launcher's read takes the shared one; while a restore is under way it says "not yet" and reads again at `packages_changed`, which every opening sends when it ends.
Tests: a registry of garbage, one with a damaged page that only a later query meets, one cut to nothing and one deleted, each beside two apps with data and a good copy: both apps start with their data, answers, accounts and keys, and the damaged file lies in `aside/`; a kill after each step of the copy and of the restore; a kill between the commit of an install, an update, an uninstall and a Clear data and the copy, then a damaged registry: each app is whole, old or new, and starts; the same kills, then a healthy opening in which the app writes data, then a damaged registry: that data is there; the same with both bad: window D04 in both languages, again after a kill, not after Close, `apps/` and `data/` unchanged, an install of an old name with other signers finds no old file; no space for the copy (the delete of an app frees its space); two processes that write copies at once; a second process while one restores.
Done when: these pass, each new one seen failing.

### T16: All apps

Repos: superproject (`D/`: a new `AllAppsView.swift`, `LauncherView`, `AppLibrary`; `tools/py/dine/dineui.py`), dine-atl (texts). Locks: phone, Linux ATL.
1. An entry of the launcher's "…" menu; a screen pushed in the launcher's own `NavigationStack`, so Back leaves it as it was and Home resets it. A system `List` of every installed app from `launcher.h`, Dine's stand-ins not among them, sorted by name as the user's language sorts: the app's own icon as on a tile (the `DefaultApp` glyph only when it has none that can be drawn), name, version name in small grey text under it (no line when the APK names none).
   A tap on a row opens the system's menu (`Menu`) with Clear data and Delete; no page of its own, and nothing that starts the app. The whole name stands in the row, in as many lines as it needs. The confirmations are :=M8a::T9=:'s, the same requests and windows. No app: the launcher's short text.
2. "Installed" for an app without a launcher entry says: "It has no screen of its own. You find it in All apps, in the launcher's … menu." / "No tiene pantalla propia. Está en Todas las aplicaciones, en el menú … de la pantalla de aplicaciones." The name of the entry comes from the same text, so that they can't differ.
Tests: dine-ui: an app that has an entry, one without, one whose APK is missing; delete and clear data from there; "Installed" of an app without an entry.

### T19: Deleting an app with the apps it installed

Repos: dine-atl (`ATLInstallFlow`, `ATLInstallerUi`, `S/shared/{install_text,test_hooks}`, the three hosts, `T/package`), superproject (`D/`: `DineWindows`, `WindowQueue`, `Navigation`; `H/package.py`, `tools/py/dine/dineui.py`). Locks: Linux ATL, phone.
1. The removal question, Dine's own and one an app asks for, carries the choices: each package whose `installer` is the app, without itself and the generated ones, with its label and its group: add-on (no launcher entry) or other app. An app that installed nothing that is still there: no choices. The delete-and-install question has none: that app is replaced, not removed.
2. After the answer (every hold is released on every way out, an exception too):
   - *Hold* the app and the chosen packages in one step: wait until none of them is held, then hold them all. Never one while waiting for the next: two requests over the same packages would wait for each other.
   - *Compare*, under the registry's lock: the app's own row and the choices, now and as shown, by package, `generation`, `installer` and group. Anything differs: release, and the question comes again with the new list, and says that the list has changed; the ticks as in "Readings and numbers". So nothing goes that the user hasn't seen as it is.
   - *End* the running copies, all at once, by force, 20 s together at most; then it goes on.
   - *Remove* one after another, each by a transaction of its own as in :=M8a::T14=: step 3, first the chosen ones in the shown order, the app itself last. Each transaction compares that package's `generation` once more; another one: not removed, and named. A removal that fails is noted and stops no other. Each has its hold released and its broadcast and `packages_changed` sent after its own commit.
   - *Answer*: one `request_ended`, with the names of those that were not deleted and their reasons; none: no window. An app that asked hears the status of the package it asked for; the others it hears of by broadcast.
   *A kill of Dine in between:* what was reached is gone, with its data, as the user confirmed; the rest and the app itself are untouched, and its question lists what is left. Nothing goes on at the next start.
   In the per-process mode the asking app's process carries the answer out, so it ends only after all of it. gtk shows the list, open, in its `AlertDialog`. The cli host takes it from the answer in `ATL_DIALOG_ANSWERS`: a plain yes keeps the ticks as they are at first, a form of its own changes them.
3. **The list in the window**, only when there are choices. `NoticeCard` gets a second part beside the report: one closed `DisclosureGroup` row whose text says what will go and follows the ticks. Up to three ticked in both groups together: their names, "Also deletes Widget Pack and Plug-in X". From four on the numbers by group: "Also deletes 10 add-ons", "Also deletes 4 other apps", "Also deletes 10 add-ons and 2 other apps". None ticked: "Keeps Widget Pack and Plug-in X, which it installed", from four on "Keeps the 4 apps it installed".
   Names that need more than two lines give way to the numbers, at the largest text sizes too. The names are joined as the window's language does it, by the system's list format; the rest of the texts, one and several, comes from ATL's text table in both languages.
   Opened: first the sentence that each deleted app loses its data; then up to two groups, "Add-ons" and "Other apps", each with a checkbox of its own (on, off, mixed) and one per app under it. A group without apps isn't shown; none stands above the two.
   A `Toggle` with a `ToggleStyle` of ours for the box, since iOS has no checkbox style: SF Symbols `checkmark.circle.fill`, `circle`, `minus.circle.fill`, no accent colour; `Toggle(sources:isOn:)` for a group. A row is 44 points high; the list scrolls inside the card as the report does, and with all of the card at the largest text sizes; the buttons keep their room. VoiceOver says name and state, the mixed one too.
   **The ticks live with the question's entry in `WindowQueue`, not in the card's `@State`**: the stuck window goes in front of an open question, `DineWindows.update` then builds the card anew, and an app the user had unticked would be deleted.
   Some couldn't be deleted: a window of its own names them with the reason.
Tests: an app with two add-ons and one other app: the first ticks, changed ticks, none; an app that updated itself (not in its own list); what an add-on installed (not in the list); an add-on updated by the same app (stays in the list), by another app and by Dine's import (leaves it); a commit that fails for one add-on, and one for the app itself; a running copy that doesn't end, the app's and an add-on's (both go all the same); an add-on installed, updated or removed while the question is open, one of them unticked and then updated (it stays unticked and installed); a throw between the hold and the first removal (the app starts afterwards); an add-on that is the installer of the app itself; two requests at once over the same packages in opposite order; an app that asks for its own removal; an add-on that asks for the removal of its app and is ticked; a host that shows no list deletes the app alone; a kill between two removals.
dine-ui: closed text with two, three and no names, opened list, a group's box, one box, the stuck window opened and closed over it (the ticks are as before), delete, and what is left; each window in both languages, dark, large text, thirty add-ons.
**A review of its own** (opus, medium) for the two points that can delete something nobody saw: the ticks that survive a card built anew, and the compare before the removal.
Done when: no package that wasn't chosen has changed in any row; screenshots of the question closed, open and with thirty add-ons.

### T11: Suites on the phone, real apps

Repos: superproject (`H/`, `docs/first-run.md`), dine-atl (`T/package`). Lock: phone.
1. :=general-todo::TOOL-41=:: `tools/dine test package --ios`: the rows that make sense in one process, through the dev control's import and `launcher.h`; the others listed with the reason.
2. Real apps through the import: all of `third_party/apks` and about ten open-source ones from F-Droid (none of them may be hit by a refusal of the list "where ours differs from a device on purpose": a hit reopens that rule; from F-Droid only, each checked against the index's checksum or signer, into a directory of their own; no name of the project or the user in a request; APKs stay out of git, rows in `docs/first-run.md` §8), chosen for v3 rotation, several launcher entries, aliases, none at all, one app that installs others and its add-ons, large size, native code. Per app: signature, tile, its row in All apps, start, close, second start, delete. Defects get tickets, blockers are fixed.
Done when: a table of these apps in the result.

### T22: An exception while drawing ends the app

Repos: dine-atl (`J/android/view/View.java`, `T/app-ui/crashes`, `T/app-ui/expectations`). Locks: Linux ATL, phone. It can run earlier, whenever both are free.
1. The `catch` of `IllegalArgumentException` in `View.draw` (`:7167`) goes, so that it ends the app with its crash window as any other exception does (`crashes:draw`).
2. It was added for some apps' views, and no note says which. So every app in `third_party/apks` is started and used for a minute on gtk before the change, with a look for "draw of ... failed" in the log. An app that throws here and not on Android meets a fault of ours: that one is fixed at its cause. The `catch` doesn't come back.
Tests: `crashes:draw-argument` passes on every build that has it, and its expected failures go; `test apps` at its baseline.

### T12: Release build and whole-stage runs, at the end of each stage

Repos: superproject. Locks: all. First every suite on every build and on the phone against the baseline (only what passes is pushed). Then MAIN pushes the forks' commits, and the release build is made, with its bundle check, the count of natives, its launch and a screenshot of its launcher (the import in it is the user's check); then the dev build is put back.
At the end of :=atl-port::M8a1=: what it made false is corrected in the notes, `CLAUDE.md` and `README.md` (data paths, the trash, "a release build can't start an app"), and they say what :=atl-port::M8a2=: still has to bring; `--fresh` runs once, at the end of :=atl-port::M8a2=:.

### T13: Docs as built

Repos: all. `notes/atl-port.md` (both stages to done), `notes/multi-app-support/{design,todo}.md` (`design.md` gets "Deleting an app with others" and "What belongs to an installation" with their reasons, once they are built and tested; its "Registry" and "Prefix" get `data/<data_id>/<pkg>` and `pending` instead of `data/<pkg>` and the trash; `todo.md` "MA4" what the simple Close leaves), `notes/nav-gestures.md`, `notes/icons.md`, `notes/filesystem/` (`proposal.md`: the same path with the same reason), `notes/decisions.md` (`canRequestPackageInstalls`, "Always allow", the rule for silent updates, v1-only APKs, no tile for an app without an entry, where Android shows one for some), `notes/apk-check.md`, trackers, `README.md`, `CLAUDE.md`, `docs/first-run.md`, `tests/README.md`, `dine-atl/doc/`. This plan goes to `notes/done/`.

## Checks for the whole stage

- A package whose bytes differ from what was signed never gets a row by an install of an app or of Dine's import, in both modes, within the trust limit of :=general-todo::ATL-32=:.
- With no app started since Dine opened: import, update, delete, clear data and start work, each also right after a cold start; in the one-process mode no start gets through while a package's files change.
- A kill of Dine at any step leaves the old or the new state, no half package, no lost data of another app; an install or update that was confirmed and not done is told; nothing is deleted that the user didn't see ticked.
- An app that is closed has run `onPause` and `onStop`, unless it took longer than 3 s.
- Start time of an app and of Dine not slower than MA3's last numbers.
- The per-process builds: every suite at its baseline.

## Review focus

- Any way in that skips the check or checks other bytes than it installs; any answer "unsigned" that should be "broken".
- Any install without a window outside the silent cells of :=M8a::T20=:'s table.
- Any wait of UIKit's thread; a question that no one can answer any more; a lock held while one is open.
- Data loss: clear data, delete and install, several removals in one confirmation, the records of what is given up, a restore from the second copy, a left-over copy that goes on writing.
- The release build: a dev part or a missing native.

## What the user will notice

After :=atl-port::M8a1=::
- The launcher is empty at first (old data is not taken over), `+` opens Files, and `.apk` files offer "Open in Dine".
- Tiles with real icons and names, long names fading out, a lifted tile with name, version and options on a long press, a dot on running apps, a real list of running apps with the one used last on top, each with Close.
- Apps with a broken, stripped or missing signature are refused; ones signed only the newer way (v2, v3) are now accepted and recognised as signed.
- An install that an app asks for shows one window, "Cancel" and "Install". Apps that list the permission for silent installs get "Always allow" in it. An app that lists the permission for silent updates updates itself and what it installed without a question.
- An update of the app on screen asks "Restart" or "Later", also a silent one; so an update that asks has two windows in that case. After "Later" and then leaving Dine for the iPhone's home screen the update still waits; if iOS ends Dine there, the next start says that it wasn't done.
- Delete and Clear data always work, also for an app that hangs. Opening such an app again can wait up to 20 s, and fails until Dine is restarted if its old run never ends.
- If Dine ends in the middle of an install, the next start says so.
- Home resets the launcher at once, Back leaves it.
- Apps with native code install with a warning; what needs that code fails with its window (:=general-todo::DINE-12=:). Split packages are refused with a message that says so.
- An app without a launcher entry has no tile, and can't be found or deleted until :=atl-port::M8a2=:; that goes for add-ons whose app was deleted too.

After :=atl-port::M8a2=::
- "All apps" in the "…" menu lists every installed app and deletes it or clears its data.
- Deleting an app that installed others offers a list: its add-ons go with it unless unticked, other apps stay unless ticked.
- A damaged list of apps is restored by itself. Only if its copy is damaged too, a window says so, and the old apps and data are kept, unused.
