# GPL purge: inventory

What has to change to move the GPL code Dine builds and ships to MIT: what is GPL, how much of it,
and what is still undecided. Tracked as :=general-todo::DINE-20=:. The App Store side and the table
of shipped libraries are in `../licensing-future.md`.

Snapshot of 2026-12-14: dine `ed5918e`, dine-atl `527df9a4` (`upstream/master` `2db81583`, last
merge `d658957d`), dine-art `85da4ad6`. Nobody with legal training has reviewed it.

Since then (2026-12-17; the dine-atl counts below predate it): 79 `src/api-impl` files are AOSP
10's own, unmodified, 76 of them in place of upstream's (`dine-atl/doc/AOSP.md`, the rows after
`annotation/StringDef.java`); dine-art's `build/tools/droiddoc`, `external/libunwind/aux` and
`art/dt_fd_forward` (but its Apache `export/`) are deleted. `handle_cache.{c,h}` (323 upstream
lines) and the lookup macros of `defines.h` are gone, replaced by a clean-room generator ("Clean
room", below).

A second batch of the same day took 3,020 more upstream lines not found in AOSP out of dine-atl's
code and build files, of 23,537 that were left (docs, tests and resources not counted):
65 more `src/api-impl` files are AOSP's own, from releases 4.4 to 15 (1,602 lines; five small AOSP
annotations came with them); the Java build files and `protocol/meson.build` come from a clean-room
author (1,078 lines); `gdkarrayimpl.c`, `DecompiledXmlResourceParser.java`, `hacks/` and
`.gitlab-ci.yml` are deleted (340 lines), and so are seven test-runner sources no build compiled.

A third batch of the same day replaced the nine native files of
`session-17-12-26-findings-4-5-clean-room.md` (442 lines not found in AOSP, and their header's 15)
with C ports of AOSP's, and `XmlBlock.java`, `StringBlock.java` and `LineHeightSpan.java` with AOSP's
own files.

## Scope

- GPL code becomes MIT through a clean rewrite. Asking copyright holders for consent is not the
  route.
- Files that hold only our own lines are relicensed as they stand.
- AOSP code and other permissive code keep their licenses.
- Code under the GPL-2.0 with the Classpath exception (OpenJDK code in libcore and ART) stays as it is,
  not rewritten and not relicensed (decided 2026-12-17: using it carries no risk we take). Our edits
  to those files keep that license.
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
| `dine-art-gpl.tsv` | dine-art files whose header names the GPL or LGPL, by folder and license |
| `inventory.py` | regenerates the four generated TSVs (all but `components.tsv`) |
| `future-dirty-ATL-upstream-spec.md` | what to build for the upstream ATL updates, for a clean-room implementer; built by the run `../done/ATL-clean-18-12-26.md` |
| `clean-room-run.md` | how to start that run later: drift check, room build, guard probe, hand-over, the dirty operator's steps |
| `rewrite/` | that run's rewrite targets: `areas.md` (the rule, the 73 files, their areas), `<area>.md` (each area's interface spec) |
| `jni-calls-spec.md` | the generator of typed C wrappers for calls into Java (:=general-todo::ATL-268=:), for its clean-room author; done 2026-12-17 |
| `java-jar-spec.md` | the builder of the Java jars and the five `meson.build` files around it, as its clean-room author got it; done 2026-12-17 |
| `session-17-12-26-findings-4-5-clean-room.md` | interfaces, spec sources and tests for rewriting six small natives and three NDK stubs (442 lines); not for the implementer as it stands; done 2026-12-17 |
| `natives-spec.md` | Log, SystemClock, Process, SQLiteGlobal, SQLiteCommon, XmlBlock and StringBlock as C ports of AOSP's, as their clean-room author got it; done 2026-12-17 |
| `ndk-stubs-spec.md` | libandroid's trace, configuration and sensor functions, as their clean-room author got it; done 2026-12-17 |

## Summary

| Part | License | Work |
|---|---|---|
| superproject | MIT (`LICENSE`) | none |
| dine-atl (ATL) | GPL-3.0, AOSP parts Apache-2.0 | 719 `android.*` Java files to replace, ~12k upstream native lines |
| wolfSSL, wolfssljni | GPL-3.0; GPL-2.0 or later | replace the component |
| OpenJDK code in libcore and ART | GPL-2.0 with the Classpath exception | none, stays (decided 2026-12-17) |
| art_standalone's own code | no license stated | rewrite; not sized |
| libopensles-standalone, Wayland protocol XML | Apache-2.0, permissive | keep |
| bionic_translation (Linux) | no top-level `LICENSE` | check file by file |

The app binary stays under the GPL while one GPL file is linked into it.

## Terms

- **Upstream line:** a line `git blame -M -C -C` gives to an author other than `Lia Va`.
- **Not in AOSP:** an upstream line found in none of the compared AOSP releases' file of the same
  path. Blank and very short lines, comments, `import` and `package` lines are left out.

## dine-atl

### Categories

All 4538 tracked files. Summed from `dine-atl-files.tsv`.

| Category | Meaning | Files | Lines | Upstream lines | Not in AOSP |
|---|---|---|---|---|---|
| `aosp_identical` | same blob as a file in a compared AOSP release | 2540 | 50,694 | 50,694 | 0 |
| `aosp_clean` | AOSP header; every counted upstream line is in AOSP | 225 | 62,504 | 30,239 | 0 |
| `aosp_with_upstream_lines` | AOSP header; upstream lines of its own | 348 | 205,639 | 190,609 | 9,843 |
| `aosp_unmatched` | AOSP header; no file of that path found | 17 | 4,787 | 3,456 | 1,507 |
| `upstream_file_aosp_original` | upstream file without AOSP header; AOSP has that path | 381 | 19,699 | 17,463 | 4,664 |
| `upstream_only` | upstream file, no AOSP file of that path | 197 | 28,731 | 12,932 | 8,217 |
| `generated` | `R.java`, `Manifest.java`, JNI headers | 101 | 167,376 | 164,423 | not used |
| `upstream_doc` | `doc/` | 9 | 3,787 | 3,759 | 3,553 |
| `upstream_test` | `tests/` with upstream lines | 263 | 30,343 | 1,560 | 783 |
| `upstream_binary` | two screenshots, `framework-res.apk` | 3 | 0 | 0 | 0 |
| `third_party_permissive` | Wayland protocol XML | 2 | 603 | 603 | not used |
| `license_text` | `LICENSE*`, `NOTICE*` | 4 | 949 | 876 | not used |
| `ours_no_signal` | our source, no sign of upstream ancestry | 59 | 10,005 | 0 | 0 |
| `ours_review_cut` | our source, added by a commit that cut upstream code | 150 | 20,251 | 0 | 0 |
| `ours_review_jni` | our source, defines a JNI symbol upstream defines | 6 | 1,247 | 0 | 0 |
| `ours_aosp` | TagSoup, added whole under Apache-2.0 | 9 | 5,139 | 0 | 0 |
| `ours` | our other files, mostly tests | 224 | 12,381 | 0 | 0 |

`upstream_only` includes the upstream natives. AOSP's natives are C++ files under other names and
were not compared.

### `android.*` Java (`src/api-impl`)

926 files. 196 stay (`aosp_clean`, `aosp_identical`, `ours_aosp`), 4 are generated (150,812
lines), 7 are our own, 719 are to be replaced:

| ATL lines not in AOSP, per file | Files | Lines |
|---|---|---|
| 0 to 10 | 449 | 1,387 |
| 11 to 100 | 187 | 6,042 |
| over 100 | 32 | 6,399 |
| no AOSP counterpart | 51 | 678 |
| **total** | **719** | **14,506** |

- A file with few or no such lines still has to be replaced when it is upstream's own file
  (`upstream_file_aosp_original`): take AOSP's file, or regenerate the declarations from AOSP.
- The ATL-only classes are mostly `android/atl/` (`ATLLoadedApp`, `ATLMediaContentProvider`,
  `ATLCanvas`).
- Line counts understate the core classes. AOSP `View` needs `ViewRootImpl` and HWUI, `Canvas`
  needs Skia natives, `Activity` needs `ActivityThread`: the table in `../licensing-future.md`,
  "Replacing ATL".

Top of `java-hotspots.tsv`, under `src/api-impl/`:

| File | Lines | Not in AOSP |
|---|---|---|
| `android/os/Parcel.java` | 994 | 576 |
| `android/view/View.java` | 3733 | 560 |
| `android/graphics/drawable/VectorDrawable.java` | 2334 | 495 |
| `com/google/android/gles_jni/GLImpl.java` | 1981 | 332 |
| `android/content/Intent.java` | 1149 | 300 |
| `android/content/res/Resources.java` | 2553 | 232 |
| `android/view/ViewGroup.java` | 1540 | 225 |
| `android/content/pm/PackageManager.java` | 3780 | 219 |
| `android/content/res/Configuration.java` | 1596 | 219 |
| `android/content/pm/PackageParser.java` | 4084 | 207 |

Other Java with upstream code: 27 files in `src/test-runner` (23 `aosp_with_upstream_lines`, 2
`upstream_only`, 2 `aosp_unmatched`), 2 in `src/ghax`, 2 in `src/gstub`.

### Natives

Upstream lines in `src/`, generated JNI headers left out. Builds are read from each build's
`compile_commands.json`, which lists no headers.

| Compiled by | No AOSP header: files, lines | AOSP header, not compared with AOSP: files, lines |
|---|---|---|
| iOS | 34, 1,824 | 5, 1,044 |
| iOS or headless | 36, 2,020 | 5, 1,044 |
| gtk only | 61, 7,162 | 3, 1,796 |

- AOSP-headed: the SQLite natives and `android_util_Log.c` on iOS, three `libandroid` files on gtk.
- gtk only: `api-impl-jni` 4,643, `libandroid` 2,844, `backends` 772, `main-executable` 699.
- Beside the table: 25 headers with 894 upstream lines, and 326 lines in one source no build
  compiles.

### Other

- **Generated:** `R.java`, `Manifest.java` and the JNI headers (13,619 upstream lines) come out of
  the build; they need no rewrite.
- **Resources:** 2535 files under `res/` are identical to AOSP files, 15 are `aosp_clean`, 36 hold
  546 upstream lines not in AOSP, one (`public-final.xml`) lacks an AOSP header. Upstream's own:
  `framework-res/meson.build`, `remove_unused_resources.py`, and the tracked `framework-res.apk`.
- **Docs and tests:** 3,759 upstream lines in `doc/`, 1,560 in `tests/`. Neither is in a release build; the tests stay (decided 2026-12-17).

## Our own code

| What | Files | Lines | State |
|---|---|---|---|
| superproject | - | - | MIT already |
| `ours_no_signal` | 59 | 10,005 | MIT (the forks' READMEs) |
| `ours` (tests and build files) | 224 | 12,381 | MIT (the forks' READMEs) |
| `ours_review_cut` | 150 | 20,251 | review each: MIT unless ported or moved from upstream |
| `ours_review_jni` | 6 | 1,247 | review each: MIT unless ported or moved from upstream |

- Both forks' READMEs ("License") and `LICENSE-MIT.txt` put the code Lia Va wrote under MIT,
  except code ported or moved from upstream, which keeps upstream's license until reviewed.
- In a file with a "Portions Copyright" header our lines can go MIT; the marked AOSP blocks stay
  Apache-2.0.
- The two `review` categories are screens, not findings. A commit that cut 20 or more lines from
  an upstream file flags every source it added. `src/backends` holds 12,570 of the flagged lines.
- Of the 150 `ours_review_cut` files, iOS compiles 61 (12,113 lines), only Linux builds compile 32
  (4,773), and 57 (3,365) are headers or Java, which no `compile_commands.json` lists.
- Neither screen sees renamed or translated code. `../decisions.md` records ports of upstream
  commits, and code moved from ATL into the backends is unchecked (:=general-todo::DINE-10=:).

### Mixed files

701 files hold both our lines and upstream lines (generated and license files left out).

| Header | Upstream code lines in the file | Files | Our lines | Upstream lines |
|---|---|---|---|---|
| none | 0 | 53 | 5,731 | 161 |
| none | 1 to 10 | 294 | 29,726 | 2,011 |
| none | 11 to 100 | 95 | 5,533 | 5,488 |
| none | over 100 | 24 | 1,549 | 7,996 |
| `aosp` or `portions` | any | 235 | 52,933 | 77,137 |

- The first two rows (347 files, 35,457 of our lines) are the cheapest to move: few upstream lines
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

- art_standalone has no top-level `LICENSE`. Its build glue (`Makefile` 144 lines, 31 of them
  ours; `art-standalone.pc.in` 10) and its edits to AOSP files state no terms of their own. The
  edits to ART and libcore sources, and any files upstream added, are not sized.

## TLS

`libwolfssl.a`, `libwolfssljni.a` and `wolfssljni-hostdex.jar` ship in the iOS app
(`apps/Dine/Package.swift` links `libwolfssljni.a`; `native/artbridge/artbridge.cpp` refers to
wolfSSL). The whole component goes; no line of it is ours to rewrite.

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

ATL-clean-18-12-26 so far: 12 of 12 areas, 88 files, 26311 upstream lines replaced.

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

The run `../done/ATL-clean-18-12-26.md` builds `future-dirty-ATL-upstream-spec.md` and rewrites the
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
- How to start it: `clean-room-run.md`.
- The hand-port plan this replaced (`ATL-merge-14-12-26`, never run) is in the superproject's
  history: `git log -- notes/ATL-merge-14-12-26.md`.

## Open decisions

The first option of each open one is this analysis's recommendation.

1. **gtk build.** Decided 2026-12-17: it stays, so its 8,958 native lines (2026-12-14) get rewritten
   too. Dropping it would have lost the `--gtk` test runs and the `gtk` debug target.
2. **TLS.** Conscrypt over BoringSSL: AOSP's own provider, permissive (from memory; not built for
   iOS here). Or a provider over Apple's Security framework. Or a commercial wolfSSL license, which
   leaves it outside MIT.
3. **Marking.** Whether a relicensed file also carries its own header, beside the forks' README
   statement and `LICENSE-MIT.txt`.

## Method and limits

```sh
python3 -I notes/GPL-purge/inventory.py --repo . --aosp <scratch dir>/base
```

- AOSP is `platform/frameworks/base` at `android-4.4.4_r2`, `5.1.1_r38`, `6.0.1_r81`,
  `7.1.2_r39`, `8.1.0_r81`, `security-10.0.0_r75`, `11.0.0_r48`, `13.0.0_r84` and `15.0.0_r36`.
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

`../licensing-future.md` puts ATL's Java without an AOSP header at ~180k lines. 150,812 of them
are the generated `R.java` and `Manifest.java`.
