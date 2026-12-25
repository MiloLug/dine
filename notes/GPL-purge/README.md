<!-- SPDX-License-Identifier: MIT -->
# GPL purge: inventory

What moved the GPL code Dine builds and ships to MIT: what was GPL, how much of it is left, and what was decided
(:=general-todo::DINE-20=:). The App Store side and the table of shipped libraries are in `licensing/app-store.md`.

Counted 2026-12-25, after the last lane (:=GPL-parallel::P12=:): dine `c2dfd4a`, dine-atl `6127cd3a`
(`upstream/master` `2db81583`, last merge `d658957d`), dine-art `e9c730ba`. Nobody with
legal training has reviewed it. dine-atl's license is MIT since the commit that added its `licensing/`; the user approved
it on 2026-12-25. Earlier commits keep the GPL.

Upstream lines not found in AOSP that are left in dine-atl's code and build files (docs, tests,
resources, generated and license files not counted):

| Counted at | Lines | Files |
|---|---|---|
| 2026-12-14, dine-atl `527df9a4` | 23,640 | 837 |
| 2026-12-17, dine-atl `c0805798`, before the clean-room run | 19,454 | 690 |
| 2026-12-23, dine-atl `09b1145c` | 15,026 | 650 |
| 2026-12-24, dine-atl `06389e3f`, before the parallel run | 14,687 | 649 |
| 2026-12-24, dine-atl `7cf3d677`, after AOSP's own files (:=GPL-parallel::P5=:) | 14,123 | 568 |
| 2026-12-25, dine-atl `cd90e535`, after the parallel run's lanes (:=GPL-parallel::P8=:) | 1,801 | 226 |
| 2026-12-25, dine-atl `6127cd3a`, after the last lane (:=GPL-parallel::P12=:) | 1,579 | 216 |

The 216 files are written anew or AOSP's, three are ours with 12 single equal lines: `git blame` gives a new line that equals an old one to its old author. `doc/`
has 4 more such lines (Markdown syntax), the framework's `AndroidManifest.xml` 140, all of them AOSP's from older releases. What the
1,583 with `doc/` and without the manifest are:

| Class | Lines |
|---|---|
| in an AOSP file of another path or release | 412 |
| declarations: the public API, names that the lanes' specs fixed | 378 |
| other one-line statements | 266 |
| `#include`, header guards | 229 |
| syntax only, or under 12 characters | 165 |
| GLib and GTK calls | 60 |
| JNI signatures and calls | 56 |
| NDK, GL and library calls; a published D-Bus interface | 17 |

- **They were read, not only counted.** The audit of its lane judged each file. For :=GPL-parallel::P12=: a reader who wrote none of it judged
  the 673 places in the classes that a script can't settle, and 91 runs of equal lines in a row: 531 forced, chance or a frozen name, 122
  derived, 20 unsure. The 142 were rewritten or put in another order (lanes Z and S), except three calls in
  `android_app_NotificationManager.c`; the reader didn't read the result again, a script compared it with upstream's order.
- **Beside the text:** no binary of upstream's is left (images and resources equal AOSP's files), and a search for
  renamed copies (same shape with other names) and for copied comments, tests included, found nothing derived from upstream.
- **Files from our normal sessions** were written with upstream's code at hand. Readers compared the 270 under `src/` and
  `build-aux/` with it (:=GPL-parallel::P11=:): 9 had derived functions, 10 were unsure, all rewritten. Of the 669 marked tests
  the 526 code files had the script only.
- **What a clean author could see:** not the files it replaced, but other lanes' old files. One idea crossed that way: lane L6's author read
  the old record canvas, and the gsk canvas counts clips like it. Lane S's author rewrote the record canvas with another idea and could read the gsk one.

- Before the run: `src/api-impl` files replaced by AOSP's own (`dine-atl/licensing/AOSP.md`), the
  clean-room files of 2026-12-17 ("Clean room", below), and dead code deleted. dine-art lost
  `build/tools/droiddoc`, `external/libunwind/aux` and `art/dt_fd_forward` (but its Apache `export/`).
- The run: 88 files rewritten, 26,311 upstream lines before AOSP's are taken out.

## Scope

- GPL code becomes MIT through a clean rewrite. Asking copyright holders for consent is not the
  route.
- Files that hold only our own lines are relicensed as they stand.
- AOSP code and other permissive code keep their licenses.
- Code under the GPL-2.0 with the Classpath exception (OpenJDK code in libcore and ART) stays as it is,
  not rewritten and not relicensed (decided 2026-12-17: using it carries no risk we take).
- Lines Lia Va wrote are MIT in every file, OpenJDK's included; the file as a whole keeps its license
  (decided 2026-12-23).
- Upstream's edits inside AOSP and OpenJDK files in dine-art state no license and ship in the app. They stay
  (decided 2026-12-23); this is an open risk, not a clearance ("dine-art", below). Files that are upstream's own are
  rewritten (decided 2026-12-24), except the makefiles named there.
- Tests under a GPL license stay as they are (decided 2026-12-17: no build we distribute ships them).
  `core-ojtests-hostdex`, which would build the ojluni tests, appears only in
  `dine-art/libcore/JavaLibrary.mk` (grep of Makefiles, `.mk`, `.py`, `.sh`, `.md`).

## Files

| File | Contents |
|---|---|
| `components.tsv` | every component with a license question: path, license, in the iOS app, work |
| `dine-atl-files.tsv` | one row per tracked dine-atl file |
| `dine-atl-summary.tsv` | the same, summed by area and category |
| `java-hotspots.tsv` | `src/api-impl` Java files with over 100 ATL lines not found in AOSP |
| `lanes.py`, `lanes.tsv` | which lane of the parallel run rewrites each file; reads `rewritten.txt`, the files the finished run wrote |
| `dine-art-gpl.tsv` | dine-art files whose header names the GPL or LGPL, by folder and license |
| `inventory.py` | regenerates the four generated TSVs (all but `components.tsv`) |
| `future-dirty-ATL-upstream-spec.md` | what to build for the upstream ATL updates, for a clean-room implementer; built by the run `../done/ATL-clean-18-12-26.md` |
| `clean-room-run.md` | how that run (done 2026-12-23) was started and operated: drift check, room build, guard probe, hand-over, the dirty operator's steps |
| `parallel-run.md` | the plan and results of the rest: parallel rooms, lanes, TLS, tasks :=GPL-parallel::P2=: to :=GPL-parallel::P12=: |
| `licensing/reimplementation-logs/gpl-purge-1/` (repo root) | the record of the purge: the authors' session logs without personal data, and copies of these notes as of 2026-12-25 |
| `spec-brief.md` | the brief for the agents that write a lane's interface spec |
| `author-brief.md` | the first message of a lane's author session |
| `rewrite/L<n>.md`, `A.md`, `D.md`, `P11.md`, `S.md`, `T.md`, `W.md`, `Z.md` | the parallel run's interface spec of each lane, for its clean-room authors |
| `rewrite/`, the rest | the finished run's rewrite targets: `areas.md` (the rule, the 73 files, their areas), `<area>.md` (each area's interface spec) |
| `jni-calls-spec.md` | the generator of typed C wrappers for calls into Java (:=general-todo::ATL-268=:), for its clean-room author; done 2026-12-17 |
| `java-jar-spec.md` | the builder of the Java jars and the five `meson.build` files around it, as its clean-room author got it; done 2026-12-17 |
| `session-17-12-26-findings-4-5-clean-room.md` | interfaces, spec sources and tests for rewriting six small natives and three NDK stubs (442 lines); not for the implementer as it stands; done 2026-12-17 |
| `natives-spec.md` | Log, SystemClock, Process, SQLiteGlobal, SQLiteCommon, XmlBlock and StringBlock as C ports of AOSP's, as their clean-room author got it; done 2026-12-17 |
| `ndk-stubs-spec.md` | libandroid's trace, configuration and sensor functions, as their clean-room author got it; done 2026-12-17 |

## Summary

| Part | License | Work |
|---|---|---|
| superproject | MIT (`LICENSE`) | none |
| dine-atl (ATL) | our files MIT, AOSP parts Apache-2.0, Skia parts BSD-3-Clause | code, docs and resource build rewritten, our own files reviewed |
| wolfSSL, wolfssljni | GPL-3.0; GPL-2.0 or later | none: replaced by Conscrypt over BoringSSL, Apache-2.0 (2026-12-25) |
| OpenJDK code in libcore and ART | GPL-2.0 with the Classpath exception | none, stays (decided 2026-12-17) |
| art_standalone's own code | no license stated | its own files rewritten (lanes A, D and Z), its edits in others' files left alone |
| libopensles-standalone, Wayland protocol XML | Apache-2.0, permissive | keep |
| bionic_translation (Linux) | no top-level `LICENSE` | out (decided 2026-12-23); its header copied into dine-art is replaced (lane Z) |

The app still links OpenJDK's code, under the GPL version 2 with the Classpath exception; the exception lets the rest keep its own
license. A copy of the app given to somebody else has to say where to get that code's source (:=general-todo::DINE-22=:).

## Terms

- **Upstream line:** a line `git blame -M -C -C` gives to an author other than `Lia Va`.
- **Not in AOSP:** an upstream line found in none of the compared AOSP releases' file of the same
  path. Blank and very short lines, comments, `import` and `package` lines are left out.

## dine-atl

### Categories

All 5009 tracked files of `6127cd3a`. Summed from `dine-atl-files.tsv`.

| Category | Meaning | Files | Lines | Upstream lines | Not in AOSP |
|---|---|---|---|---|---|
| `aosp_identical` | same blob as a file in a compared AOSP release | 2579 | 78,804 | 78,796 | 0 |
| `aosp_clean` | AOSP header; every counted upstream line is in AOSP | 978 | 431,510 | 53,663 | 0 |
| `aosp_with_upstream_lines` | AOSP header; upstream lines of its own | 53 | 52,064 | 9,033 | 634 |
| `aosp_unmatched` | AOSP header; no file of that path found | 15 | 3,940 | 659 | 49 |
| `upstream_file_aosp_original` | upstream lines, no AOSP header; AOSP has that path | 55 | 7,723 | 4,131 | 57 |
| `upstream_only` | upstream lines, no AOSP file of that path | 157 | 34,675 | 3,854 | 979 |
| `generated` | JNI headers | 96 | 23,040 | 11,357 | not used |
| `upstream_doc` | `doc/` | 3 | 483 | 83 | 4 |
| `upstream_test` | `tests/` with upstream lines | 402 | 55,002 | 2,425 | 1,163 |
| `third_party_permissive` | Wayland protocol XML | 2 | 603 | 603 | not used |
| `license_text` | `LICENSE*`, `NOTICE*` | 6 | 998 | 876 | not used |
| `ours_no_signal` | our source, no sign of upstream ancestry | 75 | 15,047 | 0 | 0 |
| `ours_review_cut` | our source, added by a commit that cut upstream code | 201 | 31,133 | 0 | 0 |
| `ours_review_jni` | our source, defines a JNI symbol upstream defines | 10 | 2,061 | 0 | 0 |
| `ours_aosp` | TagSoup, added whole under Apache-2.0 | 11 | 6,009 | 0 | 0 |
| `ours` | our other files, mostly tests | 366 | 34,028 | 0 | 0 |

A category says what `blame` sees, not who wrote the file: a rewritten file with one line equal to an old one stays in an `upstream_*` row.

`upstream_only` includes the upstream natives. AOSP's natives are C++ files under other names and
were not compared.

### `android.*` Java (`src/api-impl`)

1112 files. 1009 hold no line that equals upstream's outside AOSP's file of that path. The other 103:

| Lines not in AOSP, per file | Files | Lines |
|---|---|---|
| 0 to 10 | 57 | 160 |
| 11 to 100 | 16 | 391 |
| over 100 (`java-hotspots.tsv`) | 0 | 0 |
| no AOSP counterpart | 30 | 202 |
| **total** | **103** | **753** |

The most have `Context.java` (68), `PopupMenu.java` (55), `ATLCanvas.java` (48) and `View.java` (35): signatures of the
public API.

### Natives and other files

- **Natives:** 767 lines in 101 C, Objective-C and header files.
- **Generated:** the JNI headers come out of the build. `R.java` and `Manifest.java` are made by the build too and aren't tracked any more.
- **Resources:** 2574 files under `res/` equal AOSP's. `meson.build` there and `build-aux/framework_res.py`, which make the package, are
  written anew.
- **Tests:** 2,425 lines that equal upstream's, in 402 files. All of them are ours: none of upstream's own
  tests is left.

## Our own code

Each file that is wholly ours says so: `SPDX-License-Identifier: MIT` in its first lines, where its format has comments (1,145 files in
dine-atl, 64 in dine-art, 268 in the superproject; :=GPL-parallel::P12=:). What has no such line and why is in the list the user gets.

- Both forks' READMEs ("License") put the code Lia Va wrote, or that was written for the forks in clean rooms, under MIT.
- In a file with a "Portions Copyright" header our lines are MIT; the marked AOSP blocks stay Apache-2.0.
- `ours_review_cut` and `ours_review_jni` are screens, not findings: a commit that cut 20 or more lines from an upstream file
  flags every source it added, the lanes' own new files too.
- Neither screen sees renamed or translated code. :=GPL-parallel::P11=: read 270 of our files for it: 224 clean, 27 with parts of
  AOSP or Skia, 9 with functions derived from upstream, 10 unsure. Lane W wrote the derived parts and four of the unsure
  files anew, lane S the other six.
- `../decisions.md` records the upstream commits whose behaviour was ported by hand.

### Mixed files

1,556 files hold both our lines and lines that blame gives to upstream's authors. 975 of them have an AOSP header, and most of our lines in those
are AOSP code that we ported: they keep AOSP's license.

## dine-art

Counted by header (`dine-art-gpl.tsv`); the folders include test sources.

| Code | License in header | Files | Lines | Note |
|---|---|---|---|---|
| `libcore/ojluni/src` | GPL, Classpath exception | 1917 | 710,221 | |
| `libcore/ojluni/src` | GPL-2, no exception | 233 | 75,696 | all under `src/test/`; stay (decided 2026-12-17) |
| `art/openjdkjvm`, `openjdkjvmti` | GPL, Classpath exception | 63 | 20,730 | |
| `system/core/include` | Apache-2.0 or GPL-2 | 2 | 126 | Apache applies |

- **art_standalone has no top-level `LICENSE`.** Its own files are written anew: lane A (C API of androidfw, `LambdaProxy`, `Makefile`), lane D
  (the README), lane Z (`dlfcn.h`, the time zones); `.gitlab-ci.yml` is deleted.
- **Its edits in others' files state no terms.** 4,571 files that ship or build were changed by its authors after they
  were added: `libcore` 2,187, `art` 1,366, `external` 660, `build` 128, `system` 107, others 123. Much of it is AOSP's or OpenJDK's
  later text; which lines are their own is not counted. They stay (decided 2026-12-23).
- **Files its authors added:** 17,432, imports of AOSP and of libraries: 10,893 with a notice, 4,064 binary, 2,475 text files without one
  (bouncycastle 1,038, libunwind 304, junit 173, libcore's luni 156, `build/core` 113). The makefiles `art/**/Android.mk` among them were
  made from AOSP's `Android.bp` by a script.

## TLS

Conscrypt over BoringSSL, both Apache-2.0, replaced wolfSSL and wolfssljni on 2026-12-25 (:=GPL-parallel::P9=:, dine-art
`1d92f2b7`). Nothing builds, links or ships wolfSSL any more; `licensing/app-store.md` has the licenses of the new parts.

## Clean room

- Whoever has read ATL's code cannot write its replacement.
- Specs and implementation need separate agents. The implementing agent works on a tree without
  the files it replaces and without git history; until 2026-12-17 without any of ATL's sources, later with other lanes' old files.
- The behaviour oracle is the test suites (`tests/README.md`).
- A model's training data may contain ATL; this can't be controlled.

Done in the clean room:

| What | Spec | Replaces | Done |
|---|---|---|---|
| `build-aux/jni_calls.py`, `src/jni_calls/jni_calls_rt.{h,c}` (dine-atl), `tools/py/dine/test_jni_calls.py`; MIT | `jni-calls-spec.md` | `handle_cache.{c,h}`, the lookup macros of `defines.h` | 2026-12-17, dine-atl 566bb558; accepted as clean room by the user (`../decisions.md` has the author's isolation) |
| `build-aux/java_jar.py`, `src/{api-impl,ghax,gstub,test-runner}/meson.build`, `protocol/meson.build` (dine-atl), `tools/py/dine/test_java_jar.py`; MIT | `java-jar-spec.md` | the old files of the same names, the four `build.xml` | 2026-12-17, dine-atl 3e3dcbc4 |
| `src/api-impl-jni/` `android_util_Log.c`, `android_os_SystemClock.c`, `os/android_os_Process.c`, `database/android_database_SQLiteCommon.{c,h}`, `database/android_database_SQLiteGlobal.c`, `content/android_content_res_{XmlBlock,StringBlock}.c` (dine-atl); Apache-2.0, ports of AOSP | `natives-spec.md` | the old files of the same names; `StringBlock.c` is new | 2026-12-17, dine-atl c0805798 |
| `src/libandroid/{trace,configuration,sensor}.c`, `tests/libandroid/` (dine-atl); Apache-2.0, ports of AOSP, the tests MIT | `ndk-stubs-spec.md` | the old files of the same names | 2026-12-17, dine-atl c0805798 |
| ATL-clean-18-12-26 C2: `meson.build` (dine-atl) | `rewrite/C2.md` | the old file, 20 upstream lines | 2026-12-20, dine-atl 13b2b8e2; 196 lines equal old ones (paths, option and target names, meson idioms), kept by the user |
| ATL-clean-18-12-26 C3: `Context.java`, `ContextImpl.java`, `ATLLoadedApp.java` and their JNI headers (dine-atl) | `rewrite/C3.md` | the old files, 1124 upstream lines | 2026-12-20, dine-atl 5ccdae2f; lines equal old ones: imports, signatures C3.md fixes, one AOSP line, one log line a test asserts, statements of C3.md's names; kept by the user |
| ATL-clean-18-12-26 C4: `Geocoder`, `BitmapDrawable` and its JNI header, `Debug`, `CheckedTextView`, `Icon`, `PowerManager`, `Typeface`, `DateUtils`, `Environment`, `SizeF`, `Transition`, `Animation` (dine-atl) | `rewrite/C4.md` | the old files, 1467 upstream lines | 2026-12-20, dine-atl f9eab1e1; lines equal old ones: `doc/AOSP.md`'s per-member AOSP marks, SDK signatures, the javah header, field and statement lines over C4.md's and AOSP's names; kept by the user |
| ATL-clean-18-12-26 C5: `AssetManager` (Java, C), `Bitmap` (Java, C), `MediaCodec`, `MediaSession`, their four JNI headers, `libandroid/looper.{c,h}`, `native_window.c`, the glib loop backend (dine-atl) | `rewrite/C5.md` | the old files, 3301 upstream lines | 2026-12-21, dine-atl 491c8544, dine-art 896d77e9 (a `shared_ptr` fix in `androidfw_c_api.cpp`); lines equal old ones: `doc/AOSP.md`'s per-member AOSP marks, SDK and NDK signatures, C5.md's names, AOSP strings, calls to helpers outside the targets, JNI and GLib idioms, javah output; kept by the user |
| ATL-clean-18-12-26 C5a: `Application.java` (dine-atl) | `rewrite/C5a.md` | the old file, 116 upstream lines | 2026-12-21, dine-atl 1d8622dd; AOSP's file adapted; lines equal old ones: signatures C5a.md fixes, AOSP's component-callback dispatch; kept by the user |
| ATL-clean-18-12-26 C6: `Parcel`, `Binder`, `IBinder`, `Messenger`, `IMessenger`, `ContentProvider`, `ContentResolver`, `ContentProviderClient`, `ContentValues`, `Uri`, `AbstractThreadedSyncAdapter`, `ATLSigHelper` (dine-atl) | `rewrite/C6.md` | the old files, 4305 upstream lines | 2026-12-21, dine-atl 7d1632dd; AOSP's `ContentProviderOperation`, `ContentProviderResult`, `SyncResult` and `SyncStats` added; the GMS certificate's bytes came from the dirty side as data; lines equal old ones: `ContentResolver` 17, `ContentProvider` 14, `Parcel` 12, `ContentProviderClient` 5, `Uri` 4, `ATLSigHelper` 3, `Binder` and `IMessenger` 1; the 6 that are upstream's use C6.md's names; the check at placement read `ATLSigHelper` only; kept by the user |
| ATL-clean-18-12-26 C7: `View`, `ViewGroup`, `Drawable`, `LayoutTransition`, `ViewConfiguration`, their three JNI headers, `AndroidLayout.c`, `android_view_View.c`, the ui slot's `ui.h` and gtk `view.c` (dine-atl) | `rewrite/C7.md` | the old files, 4659 upstream lines | 2026-12-21, dine-atl 47aec72e; `View` and `ViewGroup` mostly AOSP r75's; the later area's `android_widget_{ImageView,TextView}.h` as built; lines equal old ones: `ui.h` 178 (the slot declarations C7.md fixes), `View.java` 115 (16 upstream), `android_view_View.c` 36, `view.c` 32 (1), `Drawable.java` 29 (3), `ViewGroup.java` 26 (2), `AndroidLayout.c` 17 (2), `LayoutTransition.java` 2 (1), and the javah headers; the upstream ones are AOSP lines, C7.md's names or one-line idioms; the check at placement read `ui.h` only; kept by the user; the SDK members still missing are ATL-322 |
| ATL-clean-18-12-26 C8: `TextView`, `ImageView`, `AbsListView`, `Gallery` and two JNI headers (dine-atl) | `rewrite/C8.md` | the old files, 8685 upstream lines | 2026-12-22, dine-atl 71d065e7; `AbsListView`, `Gallery` and `ImageView` ported from AOSP by script; `ViewGroup.LayoutParams` lost `gravity` and `weight`; lines equal old ones: `TextView.java` 101 (32 upstream, 25 of them the AOSP copyright comment), `AbsListView.java` 11 (10), `Gallery.java` 11 (5), `ImageView.java` 5 (2), and the javah headers; the upstream ones are AOSP lines, C8.md's names or one-line idioms; kept by the user |
| ATL-clean-18-12-26 C9: `Activity`, `ListActivity`, `Fragment`, `FragmentManager`, `FragmentTransaction`, `LayoutInflater`, `TextUtils`, `PropertyValuesHolder` and `Activity`'s JNI header (dine-atl) | `rewrite/C9.md` | the old files, 2132 upstream lines | 2026-12-22, dine-atl c0b350fe; all but `Activity` ported from AOSP r75 by script, with the 21 AOSP files they need; `Activity` written by hand on AOSP's method bodies; lines equal old ones: `Activity.java` 53 (3 upstream: an AOSP line and two one-line idioms), `PropertyValuesHolder.java` 15 (0), `Fragment.java` 1 (0), and the javah header 57 (27); the field name `requested_orientation` is also upstream's and not in C9.md, and the author's transcript shows it first in the author's own text; kept by the user |
| ATL-clean-18-12-26 C10: `Preference`, `PreferenceActivity`, `ListPreference`, `PreferenceManager`, `AudioManager`, `NotificationManager`, `Ringtone`, `RingtoneManager` and two JNI headers (dine-atl) | `rewrite/C10.md` | the old files, 417 upstream lines | 2026-12-22, dine-atl beb6cc9b; AOSP's whole `android.preference` ported by script (r75, `SeekBarVolumizer` from 8.1) with the two AOSP classes and the layout it needs; the audio, notification and ringtone classes written by hand; lines equal old ones: `AudioManager.java` 50 (11 upstream), `NotificationManager.java` 12 (6), `Ringtone.java` 2 (0), `RingtoneManager.java` 1 (1), and the javah headers 110 (44) and 34 (23); the upstream ones are AOSP lines and copyright lines, C10.md's names or a one-line idiom; kept by the user |
| ATL-clean-18-12-26 C11: `AccountManager`, `Account` and `slots/system.h` (dine-atl) | `rewrite/C11.md` | the old files, 43 upstream lines | 2026-12-22, dine-atl b4e74d98; `AccountManager`, `Account` and eleven more `android.accounts` classes ported from AOSP r75 by script; the account store, three binder interfaces and the header written by hand; lines equal old ones: `system.h` 27, all but `#include <stdbool.h>` our own (prototypes, enum members and the include guard); the two Java targets 0; kept by the user |
| ATL-clean-18-12-26 C12: `TextToSpeech` and `shared/app.c` (dine-atl) | `rewrite/C12.md` | the old files, 42 upstream lines | 2026-12-22, dine-atl fe18ccd8; `TextToSpeech`'s constants, `Engine` and `EngineInfo` and the whole `Voice` from AOSP r75 by script; the rest, the speech service, its three backends and `app.c` written by hand; lines equal old ones: `app.c` 71 (1 upstream, a one-line `ExceptionDescribe` call), `TextToSpeech.java` 1 (1, a return of an AOSP constant); `app.c`'s own ones are includes, signatures, one-line bodies and the service calls C12.md lists; kept by the user |
| Parallel run L0: `src/api-impl-jni/{defines.h,util.h,util.c,gtk_util.h,gtk_util.c}` (dine-atl) | `rewrite/L0.md` | the old files, 167 upstream lines | 2026-12-24, dine-atl 6a3768c2; `get_nio_buffer` ported from AOSP; 17 lines of one JNI, GTK or pointer-cast expression equal old ones, kept by the user |
| Parallel run L1: OpenGL and EGL, Java and C, 15 files (dine-atl) | `rewrite/L1.md` | the old files, 1231 upstream lines | 2026-12-25, dine-atl 5d1cf350; the Java and the JNI ported from AOSP 17, `src/libandroid/egl.c` new; lines equal old ones: `egl.c` 11, `com_google_android_gles_jni_EGLImpl.c` 1: GLib macros, `gdk_display_get_default()`, the prototype of `eglCreateWindowSurface` and AOSP's copyright line; kept by the rule the user agreed to |
| Parallel run L2: `NativeActivity`, the rest of `libandroid`, `SurfaceView`, `GLSurfaceView`, `GLUtils`, `InputMethodService`, 20 files (dine-atl) | `rewrite/L2.md` | the old files, 1241 upstream lines | 2026-12-25, dine-atl d4441af0; the activity, the GL view and the NDK's assets, sensors and configuration ported from AOSP 17, `SurfaceView`'s callbacks from 4.4.4; lines equal old ones: `native_activity.h` 103 (AOSP's header), `android_view_SurfaceView.{c,h}` 14, `input.c` 7, `bitmap.c` 5, `InputMethodService.c` 4, six files 1 each: GObject and GDK boilerplate, NDK result codes, the seam's struct; kept by the rule the user agreed to |
| Parallel run L3: `android.media` with its C, `libandroid/media.c`, `android.hardware`, the media backends' extractors and players, 42 files (dine-atl) | `rewrite/L3.md` | the old files, 717 upstream lines | 2026-12-25, dine-atl 6b52213a; `AudioAttributes`, `AudioFocusRequest`, `PlaybackState`, `MediaMetadata` and `MediaDescription` ported from AOSP; lines equal old ones: `android_media_MediaCodec.c` 13, `android_media_session_MediaSession.c` 2, three files 1 each, and AOSP's copyright line 14 times: GLib, FFmpeg and dmabuf calls, `get_jni_env()`, one-line bodies; kept by the rule the user agreed to |
| Parallel run L4: `android.database` and `android.provider` with their C, 23 files (dine-atl) | `rewrite/L4.md` | the old files, 835 upstream lines | 2026-12-25, dine-atl b6e5839f; the Java ported from AOSP (7.1.2 to 17), rows of a cursor window in plain Java, the collations over ICU; lines equal old ones: `android_database_SQLiteConnection.c` 9, `android_database_SQLiteCommon.c` 2, `android_database_SQLiteGlobal.c` 1, `SQLiteConnection.java` 1: `ExceptionCheck` and `get_jni_env()` lines, AOSP's copyright line and two forced lines; kept by the rule the user agreed to |
| Parallel run L5: `android.content.res`, `AssetInputStream`, `public-final.xml`, 13 files (dine-atl) | `rewrite/L5.md` | the old files, 651 upstream lines | 2026-12-25, dine-atl 60258d97; `Resources`, `ResourcesImpl`, `TypedArray`, `Configuration` and the color classes ported from AOSP 17, the caches from 13, the rest from r75; lines equal old ones: `android_content_res_XmlBlock.c` 2 case labels, `AssetInputStream.c` 2; kept by the rule the user agreed to |
| Parallel run L6: `Canvas`, `Paint`, `Path`, `Matrix`, `Region`, shaders, filters, `BitmapFactory`, `RenderNode`, the gsk backend's bitmap, canvas, paint and text, 46 files (dine-atl) | `rewrite/L6.md` | the old files, 1079 upstream lines | 2026-12-25, dine-atl 239b25b3; most classes ported whole from AOSP 10, `Matrix`, `BlendModeColorFilter` and `FontStyle` from 17; lines equal old ones: `Region.java` 15, `BitmapFactory.java` 8, `Canvas.java` 4, `Paint.java` 3, `Path.java` and `AndroidPaint.h` 2 each, `ATLCanvas.java` 1, `gsk/*.c` 43, five other C files 1 each: AOSP's option fields, native calls with the frozen names, GObject, GLib and GSK calls; kept by the rule the user agreed to |
| Parallel run L7: drawables, `android.animation`, `Layout` and `StaticLayout`, spans, movement methods, text formats, `Linkify`, `Slide`, interpolators, 53 files (dine-atl) | `rewrite/L7.md` | the old files, 1265 upstream lines | 2026-12-25, dine-atl 7888acf0; 44 files and 10 new ones ported whole from AOSP, mostly 17, two in part; `StubState.java` went; lines equal old ones: `android_graphics_drawable_Drawable.c` 9, five other files 1 each, and AOSP's copyright line 8 times: GObject boilerplate, `get_jni_env()`; kept by the rule the user agreed to |
| Parallel run L8: `widget/` (`ListView`, `GridView`, `LinearLayout`, `EditText`, `Spinner`, `ScrollView`, `TabHost`, the pickers) and its C, 56 files (dine-atl) | `rewrite/L8.md` | the old files, 1431 upstream lines | 2026-12-25, dine-atl d415a88d; 32 classes ported from AOSP (6.0.1 to 17), five of them new here; the gtk controls written anew; lines equal old ones: `WrapperWidget.c` 21, `LinearLayout.java` 16, `android_widget_Spinner.c` 8, `EditText.java` 8, `android_widget_SeekBar.c` 6, `WrapperWidget.h` 4, `android_widget_DatePicker.c` 4, `android_widget_TimePicker.c` 4, `AbsSpinner.java` 4, `AbsoluteLayout.java` 4, `ListView.java` 4, and 17 in 10 other files: GObject boilerplate, `get_jni_env()`, GTK calls and AOSP's lines over the frozen padding fields; kept by the rule the user agreed to |
| Parallel run L9: `android.view` (`Window`, insets, `MotionEvent`, `KeyEvent`, gestures, the input method, accessibility), `android.webkit`, the gtk backend's window, input, text, dialogs and widgets, 82 files (dine-atl) | `rewrite/L9.md` | the old files, 1377 upstream lines | 2026-12-25, dine-atl 16efe935; most of the Java ported from AOSP, `Window`'s dispatch, the key table and the gtk files written anew; lines equal old ones: `input.c` 16, `WebView.java` 12, `android_webkit_WebView.c` 10, `dialog.c` 9, `Window.java` 8, `android_view_inputmethod_InputMethodManager.c` 6, `android_view_View.c` 5, `text.c` 4, `window.c` 4, and 25 in 12 other files: GTK, GLib and WebKitGTK calls, D-Bus replies, enum cases, empty WebView methods; kept by the rule the user agreed to |
| Parallel run L10: `android.app` (`Dialog`, `AlertDialog`, `Notification`, `PendingIntent`, `Service`, alarms, jobs, `Instrumentation`) and `android.os` (`Handler`, `Looper`, `MessageQueue`, `Bundle`, `ParcelFileDescriptor`, `StrictMode`) with their C, 75 files (dine-atl) | `rewrite/L10.md` | the old files, 1300 upstream lines | 2026-12-25, dine-atl 1525b197; nearly all ported from AOSP; lines equal old ones: `android_app_NotificationManager.c` 9, and 9 in 7 other files: `GNotification` calls, permission names in a switch, empty methods; kept by the rule the user agreed to |
| Parallel run L11: `android.content` with `Intent`, `PackageManager`, `PackageParser`, the installer's API, `android.net`, telephony, Bluetooth, NFC, the keystore, TagSoup's parser, 74 files (dine-atl) | `rewrite/L11.md` | the old files, 1087 upstream lines | 2026-12-25, dine-atl cd90e535; ported from AOSP 10 and 4.4.4, `PackageCodec` and Google's licensing and expansion stand-ins written anew; lines equal old ones: 8 in 5 files: AOSP's defaults and one assignment; kept by the rule the user agreed to |
| Parallel run L12: the executable, activity starts and the back stack, `android.atl`, the desktop host, stand-ins for Google's and HTC's classes, `android.test`, 70 files (dine-atl) | `rewrite/L12.md` | the old files, 1168 upstream lines | 2026-12-25, dine-atl 64374330; `Process`, `LongArray`, `AtomicFile`, `TypedValue`, `DisplayMetrics`, `LineBreakBufferedWriter` and five `android.test` classes ported from AOSP 17; lines equal old ones: `main.c` 24, `intents.c` 16, `ATLMediaContentProvider.java` 11, `host.c` 9, `AndroidTestRunner.java` 9, `push.c` 7, `GVariantIterParcel.java` 4, `wallpaper.c` 4, `activity.c` 4, `startup.c` 4, and 28 in 19 other files: GLib, GTK and JNI calls, column names, strings of AOSP's runner; kept by the rule the user agreed to |
| Parallel run A: `androidfw_c_api.{h,cpp}`, `LambdaProxy.java`, `Makefile`, `art-standalone.pc.in` (dine-art) | `rewrite/A.md` | the old files; `.gitlab-ci.yml` (upstream's, 12 lines) is deleted (`e00a155f`) | 2026-12-25, dine-art c4bfcb67, with `AssetManager.c`'s side in dine-atl a42af2a9; lines equal old ones: `LambdaProxy.java` 23, `Makefile` 4, `androidfw_c_api.cpp` 4, `art-standalone.pc.in` 2: `InvocationHandler`'s cases, field assignments, target names; the header keeps AOSP's declarations; kept by the rule the user agreed to |
| Parallel run T: TLS trust: `X509TrustManagerExtensions` (dine-atl), the platform's trust manager on iOS and Linux inside Conscrypt (dine-art) | `rewrite/T.md` | six old files of dine-atl, five of them deleted, and wolfSSL's part | 2026-12-25, dine-atl 8bd4072b, dine-art 1d92f2b7; one line like an old one; imports and API idioms like wolfssljni's |
| Parallel run Z: `java.util`'s time zones and `bionic_translation/linker/dlfcn.h` (dine-art), the two UnifiedPush D-Bus files (dine-atl) | `rewrite/Z.md` | upstream's zone commits, its header, the LGPL files | 2026-12-25, dine-art cb8315ed and 7bb5034c, dine-atl 88287d42; 15 XML lines equal old ones: the published interface |
| Parallel run P11: `build-aux/framework_res.py`, `res/framework-res/meson.build` (dine-atl) | `rewrite/P11.md` | the old build of the resources, the tracked package, `R` and `Manifest` | 2026-12-25, dine-atl 8b442604; no resource id differs |
| Parallel run W: parts of 14 files that were derived from upstream: `keys.h`, `share.c`, `android_atl_ATLCanvas.c`, curves, sensors and others (dine-atl) | `rewrite/W.md` | those functions | 2026-12-25, dine-atl ba614ecd and bbd18a2f; `shell_portal` (5 lines) and `region_set_rect` (4) came out equal and were accepted |
| Parallel run D: the docs and READMEs of both forks, `.gitignore` | `rewrite/D.md` | the old texts; the rest of `doc/` is deleted | 2026-12-25, dine-atl d270865f, dine-art 7759d3fb; 4 lines of Markdown syntax equal old ones |
| Parallel run S: small parts of 19 files: how a clip level ends, struct fields, names of the start-up and the activity stack, orders of members (dine-atl) | `rewrite/S.md` | the last places that kept upstream's order or idea without need | 2026-12-25, dine-atl 6127cd3a; one author turn, no order came back; two stay: three calls in `NotificationManager.c`, in the order of the native's parameters, and three natives in `ProgressBar.java` |

ATL-clean-18-12-26: all 12 areas, 88 files, 26311 upstream lines replaced. Two later fixes were made in
the room too: grey text of reparented gtk views (dine-atl 41fc15b3), and preference constructors and
`ImageView`'s target checks per app (dine-atl 09b1145c).

The author of the second row was a separate session with no project instructions, in a folder
outside dine, with dine's tree, transcripts and plans hidden from it (`bwrap`). Its transcript was
checked: it opened its own folder, scratch folders, the JDK and the JDK's, meson's and ninja's public
docs, and nothing of dine or ATL. The session that ran it had read the old build files; it placed the
files, changed the test's constants and imports, and wired the top `meson.build`.

The two authors of the last two rows worked the same way, in a folder each, with more hidden (other
sessions' messages, file histories). Their transcripts were checked, the correction rounds included:
one read `developer.android.com`'s page of `Sensor`, the other disassembled functions of dine-art's
`libandroidfw.so`, which its folder held, and neither opened anything of dine or ATL.

The session that ran them had not read the old files. It started its similarity check before the NDK
files were in place, so the check printed it old lines of `sensor.c`, `configuration.c` and `trace.c`,
mostly signatures and constant answers. Both authors had delivered by then. After that it sent the NDK
author two requests (another origin line and tests that don't depend on timing; the test's own
`struct atl_app` gone) and corrected a header of ours in that author's folder.

### The room of ATL-clean-18-12-26

The run `../done/ATL-clean-18-12-26.md` built `future-dirty-ATL-upstream-spec.md` and rewrote the
files it touches (`rewrite/areas.md`), in a room at `/static/projects/mine/dine-clean`:
- Its three repos (superproject, `dine-atl/`, `dine-art/`) each start from one commit of the
  dirty checkout's content, with no history or remotes; notes lose the lines that send readers to
  upstream and the references into rewrite targets. The stack is built inside the room.
- Rewrite targets stay in the room's working tree, untracked and unreadable, until their area opens
  (`tools/cleanroom/swap.py`): then they and their compiled copies are deleted, and the area's author
  writes them new. Their old lines stay redacted wherever they survive (logs, transcripts).
- Guards: a Bash sandbox that reads nothing of the dirty checkout, transcripts, plans or scratch
  dirs; deny rules for the file tools; a hook (`tools/cleanroom/guard.py`) that denies upstream's
  hosts and commits, git fetching, disassembly and the hidden targets, and removes from tool output
  the lines of hidden targets and of upstream code it knows by hash. `tools/cleanroom/audit.py`
  checks each task's transcripts before its commit.
- Taint rule: no session writes the replacement of a file whose old content it has seen. The room
  is stricter: no clean session can read a target's old content at all, while other upstream-holding
  files stay readable.
- Rewrite set: the files the spec's items need edited whose rows have `upstream_not_in_aosp` over
  0, in a category that isn't ours, AOSP's or generated. Docs, tests and binaries stay out.
- The dirty side (`atl-clean-dirty`, in this checkout) places each committed task here, rebuilds,
  tests, and compares each rewritten file with its old upstream lines; it sends the author only
  safe feedback.
- How it was started and operated: `clean-room-run.md`. The scripts named here were rewritten or deleted afterwards: read
  them at dine `1543fe4`.
- The hand-port plan this replaced (`ATL-merge-14-12-26`, never run) is in the superproject's
  history: `git log -- notes/ATL-merge-14-12-26.md`.

## Decisions

Those of 2026-12-23 are in `parallel-run.md`, "Decisions".

1. **gtk build.** Decided 2026-12-17: it stays, so its native lines were rewritten too. Dropping it would have lost the `--gtk` test runs and the `gtk` debug target.
2. **TLS.** Decided 2026-12-23: Conscrypt 2.10.0 over BoringSSL. In since 2026-12-25 ("TLS").
3. **Marking.** Decided 2026-12-23: each file wholly ours carries `SPDX-License-Identifier: MIT`. Done 2026-12-25.

## Method and limits

```sh
python3 -I notes/GPL-purge/inventory.py --repo . --aosp <scratch dir>/base
```

- AOSP is `platform/frameworks/base` at `android-4.4.4_r2`, `5.1.1_r38`, `6.0.1_r81`,
  `7.1.2_r39`, `8.1.0_r81`, `security-10.0.0_r75`, `11.0.0_r48`, `13.0.0_r84`, `15.0.0_r36`, `16.0.0_r4`,
  `17.0.0_r2` and commit `3d916f71`.
  Its other repositories (`frameworks/av`, `frameworks/native`, libcore) are not compared.
- "Not in AOSP" is a text match: an ATL line that equals some AOSP line in that file is not
  counted, and AOSP code taken from a release outside the list is counted.
- The header class is read from a file's first 40 lines.
- `ours_no_signal` and `ours_review_*` apply to our `.c`, `.h`, `.java` and `.m` files under
  `src/` whose header is `none` or `portions`.
- dine-art is screened by header only; a GPL file with no header is missed.

### `dine-atl-files.tsv` columns

| Column | Value |
|---|---|
| `path`, `area` | path in dine-atl; its first two folders under `src/` and `res/`, else the first |
| `category` | the table above |
| `header` | `aosp`, `portions` (our or upstream ported blocks under a "Portions Copyright"), `generated`, `none` |
| `binary` | 1 for a binary file; its line columns are 0 |
| `lines`, `our_lines`, `upstream_lines` | from blame |
| `upstream_code_lines` | upstream lines counted for the AOSP match |
| `upstream_not_in_aosp` | of those, the ones not found |
| `builds` | `ios`, `headless`, `gtk` builds that compile the file; empty for headers and Java |
| `aosp_file` | the AOSP path matched |
