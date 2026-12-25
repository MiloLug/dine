# GPL purge: inventory

What has to change to move the GPL code Dine builds and ships to MIT: what is GPL, how much of it,
and what was decided. Tracked as :=general-todo::DINE-20=:. The App Store side and the table
of shipped libraries are in `../licensing-future.md`.

Counted 2026-12-24, after :=GPL-parallel::P5=:: dine `0c7fdb2`, dine-atl `7cf3d677`
(`upstream/master` `2db81583`, last merge `d658957d`), dine-art `b4f5700e`. Nobody with
legal training has reviewed it.

Upstream lines not found in AOSP that are left in dine-atl's code and build files (docs, tests,
resources, generated and license files not counted):

| Counted at | Lines | Files |
|---|---|---|
| 2026-12-14, dine-atl `527df9a4` | 23,640 | 837 |
| 2026-12-17, dine-atl `c0805798`, before the clean-room run | 19,454 | 690 |
| 2026-12-23, dine-atl `09b1145c` | 15,026 | 650 |
| 2026-12-24, dine-atl `06389e3f`, before the parallel run | 14,687 | 649 |
| 2026-12-24, dine-atl `7cf3d677`, after AOSP's own files (:=GPL-parallel::P5=:) | 14,123 | 568 |

- Before the run: `src/api-impl` files replaced by AOSP's own (`dine-atl/doc/AOSP.md`), the
  clean-room files of 2026-12-17 ("Clean room", below), and dead code deleted. dine-art lost
  `build/tools/droiddoc`, `external/libunwind/aux` and `art/dt_fd_forward` (but its Apache `export/`).
- The run: 88 files rewritten, 26,311 upstream lines before AOSP's are taken out.
- Rewritten files still count: `git blame` gives a new line that equals an old one to its old author.
  413 of the 15,026 lines of 2026-12-23 are in the run's 88 files. "Done in the clean room" says what they are.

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
  (decided 2026-12-23); this is an open risk, not a clearance. Files that are upstream's own are rewritten
  (decided 2026-12-24).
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
| `parallel-run.md` | the plan for the rest: parallel rooms, lanes, TLS, tasks :=GPL-parallel::P2=: to :=GPL-parallel::P12=: |
| `spec-brief.md` | the brief for the agents that write a lane's interface spec |
| `author-brief.md` | the first message of a lane's author session |
| `rewrite/L<n>.md` | the parallel run's interface spec of each lane, for its clean-room authors |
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
| dine-atl (ATL) | GPL-3.0, AOSP parts Apache-2.0 | 469 `src/api-impl` Java files to replace, ~10k upstream native lines |
| wolfSSL, wolfssljni | GPL-3.0; GPL-2.0 or later | replace the component |
| OpenJDK code in libcore and ART | GPL-2.0 with the Classpath exception | none, stays (decided 2026-12-17) |
| art_standalone's own code | no license stated | its own files rewritten (lane A of `parallel-run.md`), its edits in others' files left alone |
| libopensles-standalone, Wayland protocol XML | Apache-2.0, permissive | keep |
| bionic_translation (Linux) | no top-level `LICENSE` | out (decided 2026-12-23), but its header copied into dine-art is replaced: :=GPL-parallel::P10=: |

The app binary stays under the GPL while one GPL file is linked into it.

## Terms

- **Upstream line:** a line `git blame -M -C -C` gives to an author other than `Lia Va`.
- **Not in AOSP:** an upstream line found in none of the compared AOSP releases' file of the same
  path. Blank and very short lines, comments, `import` and `package` lines are left out.

## dine-atl

### Categories

All 4846 tracked files. Summed from `dine-atl-files.tsv`.

| Category | Meaning | Files | Lines | Upstream lines | Not in AOSP |
|---|---|---|---|---|---|
| `aosp_identical` | same blob as a file in a compared AOSP release | 2578 | 68,412 | 68,407 | 0 |
| `aosp_clean` | AOSP header; every counted upstream line is in AOSP | 604 | 196,451 | 45,200 | 0 |
| `aosp_with_upstream_lines` | AOSP header; upstream lines of its own | 169 | 144,355 | 112,235 | 5,393 |
| `aosp_unmatched` | AOSP header; no file of that path found | 24 | 5,794 | 3,060 | 1,074 |
| `upstream_file_aosp_original` | upstream file without AOSP header; AOSP has that path | 250 | 14,783 | 12,469 | 2,705 |
| `upstream_only` | upstream file, no AOSP file of that path | 179 | 30,654 | 8,774 | 4,997 |
| `generated` | `R.java`, `Manifest.java`, JNI headers | 105 | 172,821 | 164,082 | not used |
| `upstream_doc` | `doc/` | 9 | 3,814 | 3,754 | 3,549 |
| `upstream_test` | `tests/` with upstream lines | 337 | 45,337 | 2,073 | 1,008 |
| `upstream_binary` | two screenshots, `framework-res.apk` | 3 | 0 | 0 | 0 |
| `third_party_permissive` | Wayland protocol XML | 2 | 603 | 603 | not used |
| `license_text` | `LICENSE*`, `NOTICE*` | 5 | 971 | 876 | not used |
| `ours_no_signal` | our source, no sign of upstream ancestry | 72 | 13,717 | 0 | 0 |
| `ours_review_cut` | our source, added by a commit that cut upstream code | 171 | 23,257 | 0 | 0 |
| `ours_review_jni` | our source, defines a JNI symbol upstream defines | 7 | 1,631 | 0 | 0 |
| `ours_aosp` | TagSoup, added whole under Apache-2.0 | 11 | 6,009 | 0 | 0 |
| `ours` | our other files, mostly tests | 320 | 17,707 | 0 | 0 |

`upstream_only` includes the upstream natives. AOSP's natives are C++ files under other names and
were not compared.

### `android.*` Java (`src/api-impl`)

1052 files. 568 stay (`aosp_clean`, `aosp_identical`, `ours_aosp`), 4 are generated (150,813
lines), 11 are our own, 469 are to be replaced (719 on 2026-12-14):

| ATL lines not in AOSP, per file | Files | Lines |
|---|---|---|
| 0 to 10 | 269 | 915 |
| 11 to 100 | 128 | 4,167 |
| over 100 | 15 | 2,979 |
| no AOSP counterpart | 57 | 424 |
| **total** | **469** | **8,485** |

- The 469 include files already rewritten in the clean room that keep a line equal to an old one
  (`View`, `Context`, `ATLLoadedApp` among them).
- A file with few or no such lines still has to be replaced when it is upstream's own file
  (`upstream_file_aosp_original`): take AOSP's file, or regenerate the declarations from AOSP.
- The ATL-only classes are mostly `android/atl/` (`ATLMediaContentProvider`, `ATLCanvas`,
  `ATLProvider`).
- Line counts understate the core classes left: AOSP's `Canvas` needs Skia natives (the table in
  `../licensing-future.md`, "Replacing ATL").

Top of `java-hotspots.tsv`, under `src/api-impl/`:

| File | Lines | Not in AOSP |
|---|---|---|
| `android/graphics/drawable/VectorDrawable.java` | 2334 | 495 |
| `com/google/android/gles_jni/GLImpl.java` | 1981 | 332 |
| `android/content/Intent.java` | 1149 | 300 |
| `android/content/res/Resources.java` | 2580 | 232 |
| `android/content/pm/PackageManager.java` | 3780 | 219 |
| `android/content/res/Configuration.java` | 1596 | 219 |
| `android/content/pm/PackageParser.java` | 4084 | 207 |
| `android/view/RenderNode.java` | 333 | 169 |
| `android/text/Layout.java` | 303 | 150 |
| `android/widget/PopupMenu.java` | 624 | 121 |

Other Java with upstream code: 22 files in `src/test-runner` (20 `aosp_with_upstream_lines`, 2
`aosp_unmatched`), 2 in `src/ghax`, 2 in `src/gstub`.

### Natives

Upstream lines in `src/`, generated JNI headers left out. Builds are read from each build's
`compile_commands.json`, which lists no headers.

| Compiled by | No AOSP header: files, lines | AOSP header, not compared with AOSP: files, lines |
|---|---|---|
| iOS | 32, 880 | 8, 1,015 |
| iOS or headless | 34, 1,076 | 11, 1,337 |
| gtk only | 58, 5,972 | 2, 1,117 |

- AOSP-headed on iOS: `android_database_SQLiteConnection.c` (707) is the one not replaced yet; the others are clean-room ports whose lines equal old ones, as are
  headless's three `libandroid` files. On gtk `media.c` (583) and
  `android_app_NativeActivity.c` (534) are upstream's.
- gtk only: `api-impl-jni` 4,145, `libandroid` 1,739, `backends` 524, `main-executable` 681.
- Beside the table: 23 headers with 684 upstream lines.

### Other

- **Generated:** `R.java`, `Manifest.java` and the JNI headers (13,319 upstream lines) come out of
  the build; they need no rewrite.
- **Resources:** 2573 files under `res/` are identical to AOSP files, 13 are `aosp_clean`. `attrs.xml` holds one
  upstream line not in AOSP, `public-final.xml` lacks an AOSP header. Upstream's own:
  `framework-res/meson.build`, `remove_unused_resources.py`, and the tracked `framework-res.apk`.
- **Docs and tests:** 3,754 upstream lines in `doc/`, 2,072 in `tests/`. Neither is in a release build; the tests stay (decided 2026-12-17).

## Our own code

| What | Files | Lines | State |
|---|---|---|---|
| superproject | - | - | MIT already |
| `ours_no_signal` | 72 | 13,717 | MIT (the forks' READMEs) |
| `ours` (tests and build files) | 320 | 17,649 | MIT (the forks' READMEs) |
| `ours_review_cut` | 171 | 23,257 | review each: MIT unless ported or moved from upstream |
| `ours_review_jni` | 7 | 1,631 | review each: MIT unless ported or moved from upstream |

- Both forks' READMEs ("License") and `LICENSE-MIT.txt` put the code Lia Va wrote under MIT,
  except code ported or moved from upstream, which keeps upstream's license until reviewed.
- In a file with a "Portions Copyright" header our lines can go MIT; the marked AOSP blocks stay
  Apache-2.0.
- The two `review` categories are screens, not findings. A commit that cut 20 or more lines from
  an upstream file flags every source it added. `src/backends` holds 13,894 of the flagged lines.
- Of the 171 `ours_review_cut` files, iOS compiles 68 (13,533 lines), only Linux builds compile 39
  (5,899), and 64 (3,825) are headers or Java, which no `compile_commands.json` lists.
- Neither screen sees renamed or translated code. `../decisions.md` records ports of upstream
  commits, and code moved from ATL into the backends is unchecked (:=general-todo::DINE-10=:).

### Mixed files

1025 files hold both our lines and upstream lines (generated and license files left out).

| Header | Upstream code lines in the file | Files | Our lines | Upstream lines |
|---|---|---|---|---|
| none | 0 | 71 | 8,112 | 235 |
| none | 1 to 10 | 334 | 35,896 | 2,279 |
| none | 11 to 100 | 86 | 5,906 | 5,283 |
| none | over 100 | 17 | 764 | 4,818 |
| `aosp` or `portions` | any | 517 | 156,226 | 74,458 |

- The first two rows (405 files, 44,008 of our lines) are the cheapest to move: few upstream lines
  to replace. Whether replacing them frees the file is a legal question, unchecked.
- `blame -C -C` also gives copied boilerplate to upstream, which raises the upstream counts.
- In the last row most of "our lines" are AOSP code we ported, which stays Apache-2.0.

## dine-art

Counted by header (`dine-art-gpl.tsv`); the folders include test sources.

| Code | License in header | Files | Lines | Note |
|---|---|---|---|---|
| `libcore/ojluni/src` | GPL, Classpath exception | 1918 | 709,832 | |
| `libcore/ojluni/src` | GPL-2, no exception | 233 | 75,696 | all under `src/test/`; stay (decided 2026-12-17) |
| `art/openjdkjvm`, `openjdkjvmti` | GPL, Classpath exception | 63 | 20,730 | |
| `external/wolfssljni` | GPL-2 or later | 85 | 42,240 | |
| `system/core/include` | Apache-2.0 or GPL-2 | 2 | 126 | Apache applies |

- art_standalone has no top-level `LICENSE`, and its edits to AOSP files state no terms of their own; they are
  not sized. Its own files are written anew (lane A), but for
  `.gitlab-ci.yml`.

## TLS

`libwolfssl.a`, `libwolfssljni.a` and `wolfssljni-hostdex.jar` ship in the iOS app
(`apps/Dine/Package.swift` links `libwolfssljni.a`; `native/artbridge/artbridge.cpp` refers to
wolfSSL). The whole component goes; no line of it is ours to rewrite. Conscrypt over BoringSSL
replaces it: :=GPL-parallel::P9=:.

## Clean room

- Whoever has read ATL's code cannot write its replacement.
- Specs and implementation need separate agents. The implementing agent works on a tree without
  ATL's sources or git history.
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
| Parallel run L11: `android.content` with `Intent`, `PackageManager`, `PackageParser`, the installer's API, `android.net`, telephony, Bluetooth, NFC, the keystore, TagSoup's parser, 74 files (dine-atl) | `rewrite/L11.md` | the old files, 1087 upstream lines | 2026-12-25, dine-atl cd90e535; ported from AOSP 10 and 4.4.4, `PackageCodec` and Google's licensing and expansion stand-ins written anew; lines equal old ones: 8 in 5 other files: AOSP's defaults and one assignment; kept by the rule the user agreed to |
| Parallel run L12: the executable, activity starts and the back stack, `android.atl`, the desktop host, stand-ins for Google's and HTC's classes, `android.test`, 70 files (dine-atl) | `rewrite/L12.md` | the old files, 1168 upstream lines | 2026-12-25, dine-atl 64374330; `Process`, `LongArray`, `AtomicFile`, `TypedValue`, `DisplayMetrics`, `LineBreakBufferedWriter` and five `android.test` classes ported from AOSP 17; lines equal old ones: `main.c` 24, `intents.c` 16, `ATLMediaContentProvider.java` 11, `host.c` 9, `AndroidTestRunner.java` 9, `push.c` 7, `GVariantIterParcel.java` 4, `wallpaper.c` 4, `activity.c` 4, `startup.c` 4, and 28 in 19 other files: GLib, GTK and JNI calls, column names, strings of AOSP's runner; kept by the rule the user agreed to |
| Parallel run A: `androidfw_c_api.{h,cpp}`, `LambdaProxy.java`, `Makefile`, `art-standalone.pc.in` (dine-art) | `rewrite/A.md` | the old files; `.gitlab-ci.yml` (upstream's, 12 lines) is still there: its deletion waits for the user | 2026-12-25, dine-art c4bfcb67, with `AssetManager.c`'s side in dine-atl a42af2a9; lines equal old ones: `LambdaProxy.java` 23, `Makefile` 4, `androidfw_c_api.cpp` 4, `art-standalone.pc.in` 2: `InvocationHandler`'s cases, field assignments, target names; the header keeps AOSP's declarations; kept by the rule the user agreed to |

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

The upstream files whose calls now go through the wrappers are still upstream's, and still to be
rewritten.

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

1. **gtk build.** Decided 2026-12-17: it stays, so its native lines (7,338 left, "Natives") get rewritten
   too. Dropping it would have lost the `--gtk` test runs and the `gtk` debug target.
2. **TLS.** Decided 2026-12-23: Conscrypt 2.10.0 over BoringSSL. Not built here yet.
3. **Marking.** Decided 2026-12-23: each file wholly ours carries `SPDX-License-Identifier: MIT`.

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

`../licensing-future.md` puts ATL's Java without an AOSP header at ~180k lines. 150,813 of them
are the generated `R.java` and `Manifest.java`.
