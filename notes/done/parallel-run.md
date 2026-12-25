<!-- SPDX-License-Identifier: MIT -->
# The parallel clean-room run

Done 2026-12-25. The method and the tools for a new run are in `tools/cleanroom/README.md`; the scripts as this run used them are at dine `ac4a592`.

The plan for the rest of the GPL purge (:=general-todo::DINE-20=:): about 600 dine-atl files, wolfSSL,
the docs, and a review of our own files. All its tasks, :=GPL-parallel::P2=: to :=GPL-parallel::P12=:, are done. What is GPL and how much is
in `../GPL-purge/README.md`. The finished serial run is in `ATL-clean-18-12-26.md` and `../../licensing/reimplementation-logs/gpl-purge-1/method/clean-room-run.md`.

Its tasks are :=GPL-parallel::P2=: to :=GPL-parallel::P12=:, namespace `GPL-parallel`. Run them in that order. Each session that commits asks the user first: the git hook reads only that session's words.
Nothing is pushed.

## Approach

- **A room is a mount namespace.** `bwrap` with an allowlisted root; the room's directory is mounted at
  `/static/projects/mine/dine`. The real checkout, the other rooms, transcripts and other sessions'
  `/tmp` do not exist inside, and absolute build paths are the same in every room. Rewrite targets are
  absent from the room's tree and from its only commit, so there is nothing to redact. The web
  allowlist and the transcript audit stay.
- **Skeletons in place of holes.** The dirty side generates, from the old build's class files, Java files
  that hold the members other files use, with throwing bodies, and C headers with declarations only.
  Java compiles from the start and the author fills file after file. C sources start empty, so a room
  links once its C is written.
- **Taint rule.** No session writes the replacement of a file whose old content it has seen. The integrator
  and the main session have, so they write none. Each lane gets a fresh author, since a room shows the other
  lanes' old files.
- **Script first.** AOSP's own file replaces ours wherever it builds and passes, newest release first.
  Rooms get the rest.
- **Seams frozen, purged last.** Lanes are cut along the public Android API, and Java stays with its C.
  The headers every lane includes go first, the seam cleanup last.
- **Authors are `claude -p` sessions,** started and resumed by the integrator. Other
  sessions can't message them, as happened by mistake to the author of :=general-todo::ATL-268=:.
  Questions and test feedback go through the integrator.
- **The integrator is the common testing agent.** It works in the real checkout, merges lanes in batches,
  runs the full Linux gate and one phone run per batch, bisects a red batch, and sends authors only safe
  feedback (`../../licensing/reimplementation-logs/gpl-purge-1/method/clean-room-run.md`, "Rules for this session").

Rejected: a worktree per author in one room (keeps the redaction that leaked several times); giving rooms
only a body-stripped jar of the other lanes (tests can't run); an overlay source tree with a flip list
(git's three-way merge does the same); extending `orch.py` (one working directory per run, and
`claude --bg` sessions start outside the namespace).

## Decisions

The user's answers of 2026-12-23, their own words quoted.

| Question | Answer |
|---|---|
| Done means | every non-test file in both forks, docs included |
| Git history | stays; the README says older commits are GPL |
| Order | "M7d, M7e, then purge" |
| Rooms | pilot of 2 lanes (GL/EGL, database), then 6 |
| Similarity check | hits classed as AOSP, spec or declaration are accepted; one question per batch for the rest |
| AOSP release | the newest that works. "We do not target Android 10 - we only make sure it is still supported. So if there's newer code - we take it" |
| AOSP script pass | yes, before the rooms |
| TLS | Conscrypt 2.10.0 over BoringSSL, HTTP/2 on, the host's own roots on Linux |
| TLS on iOS | own trust manager over SecTrust; `getAcceptedIssuers()` returns empty; "any error must reject, never accept"; tests with expired, self-signed and wrong-host certificates; hostname checking stays on |
| Upstream's edits in dine-art | left alone: "I guess they are safe for now... just make sure all my edits stated as MIT somewhere" |
| Upstream's own files in dine-art | rewritten (2026-12-24): "ok, rewrite their files (not the original art code)"; lane A |
| iOS default time zone | added to :=GPL-parallel::P10=: (2026-12-24) |
| Our lines in others' files | MIT everywhere, OpenJDK files included; the files keep their license |
| bionic_translation | out; only the header copied into dine-art is replaced |
| Our files holding moved code | rewrite only the derived parts |
| `../ART-merge-14-12-26.md` | not cherry-picked; the behaviour is built clean |
| License headers | one SPDX line per file we own |
| UnifiedPush D-Bus XML | write our own |
| Unused non-Android classes | rewrite them all, "and make sure we know what those are (doc)" |
| Upstream-invented names | stay (`android.atl` and the like) |
| Authors' open questions | the integrator answers what the documents settle; the rest reaches the user in batches |
| More real apps in the tests | yes, the session proposes them |
| Models | "opus medium, reviewer opus medium too" |

From before: the gtk build stays; OpenJDK code and upstream-derived tests stay; authors may read other
lanes' old files.

Upstream's dine-art edits are a known open risk, not cleared: of ART and libcore, which are Apache-2.0, only
`libcore/ojluni/src`, `art/openjdkjvm` and `art/openjdkjvmti` are GPL-2.0 with the Classpath exception, and
upstream's own edits state no license. They ship in the app.

## Facts

"What is left" was counted on 2026-12-24 at dine-atl `7cf3d677`, after :=GPL-parallel::P5=:. The rest was measured or read on 2026-12-23, before
:=atl-port::M7d=: closed and :=atl-port::M7e=: ran: check a line number or path before using it.

### What is left

`../GPL-purge/lanes.tsv` names the lane of each file; `lanes.py` (`tools/cleanroom/cut_lanes.py` today) cuts it from `../GPL-purge/dine-atl-files.tsv` and fails on a file no rule
matches. How much is left after :=GPL-parallel::P8=: is in `../GPL-purge/README.md`. Then: 600 files, 17,306 upstream lines not found in AOSP, 3,655 of them docs. Left out: tests, generated and
license files, and the 34 files with matches that the finished run wrote (`../GPL-purge/rewritten.txt`).

| Lane | Contents | Files | Lines |
|---|---|---|---|
| L0 hubs | `src/api-impl-jni/{defines.h,util.[ch],gtk_util.[ch]}` | 5 | 167 |
| L1 GL/EGL (pilot) | `gles_jni`, `khronos`, `android/opengl`, `android_opengl_GLES20.c`, `EGLImpl.c`, `libandroid/egl.c` | 15 | 1,231 |
| L2 NDK, surface, IME service | `NativeActivity`, the rest of `libandroid`, `SurfaceView`, `InputMethodService`, `GLUtils`, `native_activity.h` | 20 | 1,241 |
| L3 media | `android/media`, its C, `libandroid/media.c`, `hardware`, vibrator | 42 | 717 |
| L4 database, provider (pilot) | `android/database`, its C, `android/provider` | 23 | 835 |
| L5 resources | `content/res`, `AssetInputStream`, `res/` without `attrs.xml` | 13 | 651 |
| L6 graphics | `android/graphics` without drawable, its C, `gsk`, `RenderNode`, `ATLCanvas` | 46 | 1,079 |
| L7 drawable, text, animation | with their C | 53 | 1,265 |
| L8 widgets | `android/widget`, its C, without `WebView` and `SurfaceView` | 56 | 1,431 |
| L9 views, input, webkit | `android/view`, its C, `backends/ui/gtk`, `webkit`, `gesture`, `ATLKeyboardDialog` | 82 | 1,377 |
| L10 app, os | `android/app`, its C, `android/os` with `MessageQueue`, without `Process`, `preference` | 75 | 1,300 |
| L11 content, pm, services | `content`, `pm`, `location`, `net`, `telephony`, `vending` and the like | 74 | 1,087 |
| L12 host, atl, util | `main-executable`, `backends/{host,system}`, `android/atl`, `android/util`, test-runner, `ghax`, `gstub`, `htc`, `Process` | 70 | 1,168 |
| D docs | `doc/`, `../GPL-purge/README.md`, `src/.clang-format`, `.gitignore`, upstream's two screenshots | 14 | 3,655 |
| A dine-art's own files | `libandroidfw/androidfw_c_api.cpp` and its header, `LambdaProxy.java`, `Makefile`, `art-standalone.pc.in`, `.gitlab-ci.yml` | 6 | 1,438 |
| T TLS | :=GPL-parallel::P9=:; takes the conscrypt stand-ins, `SSLSockets`, `X509TrustManagerExtensions` from L11 | 6 | 16 |
| Z small parts | :=GPL-parallel::P10=:; the two `org.unifiedpush.*.xml` counted here | 2 | 40 |

296 of the files outside lane D have 5 lines or fewer. 50 of them have none and are upstream's by category; they are
rewritten too. The build script, `remove_unused_resources.py`, `framework-res.apk` and `res/values/attrs.xml` of
`res/framework-res` belong to :=GPL-parallel::P11=: (`P11` in `../GPL-purge/lanes.tsv`).

Seams used both ways across lanes: `app/Dialog.java` with `view/Window.java` (L10, L9);
`InputMethodManager.java` with `widget/EditText.java` (L9, L8). Many lanes edit `src/jni_calls/jni_calls.list` and
`meson.build`. Upstream headers that another lane's files include (found by their `#include` lines):

| Header | Lane | Used by |
|---|---|---|
| `src/api-impl-jni/AssetInputStream.h` | L5 | L9 |
| `src/api-impl-jni/app/android_app_Activity.h` | L10 | L12 |
| `src/api-impl-jni/content/android_content_Context.h` | L11 | L9, L12 |
| `src/api-impl-jni/graphics/{AndroidPaint,java_paintable}.h` | L6 | L7 |
| `src/api-impl-jni/views/AndroidLayout.h` | L9 | L8 |
| `src/api-impl-jni/widgets/WrapperWidget.h` | L8 | L2, L9 |
| `src/api-impl-jni/widgets/android_view_SurfaceView.h` | L2 | L1, L3 |
| `src/backends/host/gtk/intents.h` | L12 | L10 |
| `src/libandroid/native_window.h` | L2 | L1, L3 |
| `src/main-executable/back_button.h` | L12 | L9 |
| `src/shared/blend.h` | L12 | L6 |

The serial run took about 25 h of author time over 70 h for 4,843 lines. A phone pass takes about 18 min, a
Linux suite 1 to 4 min.

### The video decoder after :=atl-port::M7e=:

- Of the files :=atl-port::M7e=: worked on, one is still upstream's: `api-impl-jni/media/android_media_MediaCodec.c`,
  video only now, its audio part deleted. The session that had read it (dine-atl 6c1837be) wrote its two crash
  fixes, `api-impl-jni/media/codec_data.{c,h}` (new), and edits of `VideoDecoder` in
  `api-impl/android/media/MediaCodec.java`. The rest of L3 is as it was. `../GPL-purge/rewrite/C5.md` lists the natives as they were before.
- Its replacement also checks what the old file doesn't: the scaler context and the picture's allocation for
  NULL, and `avcodec_open2`'s failure in `native_start`, which only prints (by reading, the next buffer call then
  throws `CodecException`). It should show a frame VAAPI can't export (:=bug-tracker::ATL-398=:) and must not read a freed widget
  (:=bug-tracker::ATL-367=:).
- `libandroid/media.c` is unchanged (:=general-todo::ATL-388=:).

### The room

`lanes.py`'s `namespace` lists everything a room can reach. `/mnt/wslg/distro` is an alias of the whole disk and must
stay absent.

Shared read-only by all rooms, about 20 GB once: `.venv`, `third_party` and `SHARED`'s folders of `out/`. A scan of them for
the lanes' compiled code (2026-12-24) found only apps' own copies of public classes and chance name matches. Per room
about 1 GB: `dine-art`, `dine-atl`, `out/{linux,ios,tests}`.

Claude Code: `--safe-mode` turns hooks off, the web guard with them; `--bare` can't use the OAuth login. So a room runs
normal mode with its own `CLAUDE_CONFIG_DIR` and the token of `claude setup-token` in `CLAUDE_CODE_OAUTH_TOKEN`.

Shared by the machine: one phone, bundle `dev.dine.Dine`, port 47802; `~/.config/xtool`; suites default to
16 jobs. Tests known to fail under load: `175-alloc-big-bignums`, :=bug-tracker::TOOL-34=:,
`ProcessTest#testANewThreadsPriority` (at nice 5, which zsh gives `&` jobs).

### Sources

- AOSP's newest tag is `android-17.0.0_r2`; `out/aosp` and the inventory go up to it. `res/` was updated to AOSP commit
  `3d916f71dfbb5477c40a46c9b19c125f4c719045`, which both hold too.
- By a comparison of members and imports, up to 148 Java files (1,490 lines) can take AOSP's file as it is.
  Nothing was compiled.

### TLS

wolfSSL is named in:
- dine-art: `Makefile`, `external/wolfssljni/`, `art/runtime/parsed_options.cc` (boot class path),
  `libcore/luni/src/main/java/java/security/security.properties` (provider 1 and both socket factories),
  `libcore/ojluni/src/main/java/sun/security/jca/Providers.java`, `build/core/combo/HOST_darwin-arm64.mk`,
  `README.md`, `tests/runtime/README.md`, `tests/runtime/authored/dine-0003-https/`
- the superproject: `native/artbridge/artbridge.cpp` (`kBootJars`), `apps/Dine/Package.swift`,
  `apps/Dine/Sources/CArtBridge/module.modulemap`, `tools/libexec/build-ios-deps.sh`, `README.md`,
  `docs/first-run.md`
- dine-atl: `doc/Build.md`

Conscrypt 2.10.0 (its CI pins BoringSSL `0.20261105.0`):
- Package `com.android.org.conscrypt`, the name libcore, ART and okhttp use; apps bundle `org.conscrypt`.
  Native flags: `-DJNI_JARJAR_PREFIX=com/android/`, and `-DSTATIC_LIB`, which exports `JNI_OnLoad_conscrypt`.
- dine-atl's stand-ins `com/android/org/conscrypt/{OpenSSLSocketImpl,OpenSSLSocketFactoryImpl,
  SSLParametersImpl}.java` clash with it.
- Its platform code needs what our libcore lacks: the ALPN methods of `SSLParameters`, `SSLSocket` and
  `SSLEngine`, `android.compat.Compatibility`, `ZygoteHooks.isInZygote`, `android.net.ssl.Ech*`, maybe more.
- Its close monitor loads `libandroidio.so` with `dlopen`. On iOS libcore's own monitor is broken too
  (:=bug-tracker::ART-4=:).
- `TrustManagerImpl` checks the host only when endpoint identification is `HTTPS` (read, not run). A trust
  manager gets the socket's host only as an `X509ExtendedTrustManager`.
- BoringSSL needs CMake and Ninja; Go only for its tests. Our iOS toolchain file is
  `tools/cmake/ios.toolchain.cmake`, the helper `ios_cmake` in `tools/libexec/ios-cmake.sh`.

SecTrust: `SecTrustCreateWithCertificates` (leaf first), `SecPolicyCreateSSL(true, host)`,
`SecTrustEvaluateWithError` (may block on the network, so not on the main thread),
`SecTrustSetNetworkFetchAllowed`.

## Tasks

### P2: Baseline and lanes

Done 2026-12-24 at dine `f9cfc99`, dine-atl `06389e3f`, dine-art `b4f5700e`. The reference for "no regression":

| Suite | headless | gtk | phone |
|---|---|---|---|
| framework | 1244 of 1254, 10 expected failures; `--one-vm` the same | 1252 of 1254, 2 expected | |
| interpreter | 111 of 111 | 51 of 51 | 48 of 48 |
| native | 26 of 26 | 36 of 36 | |
| apps | 10 of 16, 6 expected failures | 12 of 16, 4 expected | 11 of 16, 5 expected |
| package | 100 of 100 | | |
| toolchain, smoke | | | 15 of 15, pass |

Runtime with `--network`: Linux 588 pass, 20 expected failures, 244 skipped; phone 7 of 8, `dine-0003-https` fails
while the phone's language isn't English (:=bug-tracker::ART-37=:). Unit: 175 and 359 tests.

- The apps suite has 11 new open-source apps (`docs/first-run.md` §8). Eight start on gtk. GL TRON, Pixel Dungeon and
  Vanilla Music are expected failures: when a lane adds what they stop on, their entries go stale and the suite says so.
  What the other tried apps stop on is :=general-todo::ATL-412=:.
- `forecastie` also passes only after its weather came over https, so it needs the network and that service.
- `out/aosp/` has `android-17.0.0_r2`, `android-16.0.0_r4` and `base-3d916f71` (with `core/res`).

### P3: Room tooling

Done 2026-12-24. The scripts are in `tools/cleanroom/`, each with its usage in its docstring; tests in
`tools/py/dine/test_cleanroom.py`.

| Script | Does |
|---|---|
| `lanes.py` | `create`, `run`, `author`, `resume`, `scan`, `destroy` of the room `/static/projects/mine/dine-rooms/<lane>` |
| `skeleton.py` | the lane's files with only the members other files use, no bodies; reads the class files of the Linux build |
| `compiled.py` | finds jars, objects and libraries that hold a lane's old code; `create` fails on one |
| `slots.py` | 3 suite slots for all rooms; `slots.py run --all -- <command>` is the integrator's gate |
| `similarity.py` | sorts a new file's lines that upstream also has into AOSP, spec, declaration, generated, ours and other |
| `audit.py --lane` | looks for old lines and unguarded calls in the transcripts of a room |
| `apidiff.py` | members an old jar offers and a new one doesn't |
| `place.py` | lists what a room changed; `--apply` takes it into this checkout, uncommitted |
| `probe.py` | the isolation test of :=GPL-parallel::P4=: |
| `aosp_swap.py` | replaces a lane's Java files by AOSP's own where they fit (:=GPL-parallel::P5=:) |

- `create` takes the superproject from `--rev` (default HEAD) and both forks from their HEAD: commit a finished lane
  before the next room starts. `out/linux/build` must be built from those commits, since the skeletons come from it.
- The room's files and the state the dirty side keeps for it (`dine-rooms/.state/<lane>/`: the line sets, the session
  ids, the CLI's config dir with the transcripts) are apart. The room sees only the config dir.
- `author <lane> <message file>` starts the session, `resume <lane> <message file>` goes on with it. Both block until the
  turn ends, so start them as background tasks. The login token comes from `~/CLAUDE-TOKEN.env`.
- Never run git from outside on a room's own `.git`: its config can name programs, and they would run on the host. The
  copy in `dine-rooms/.state/<lane>/git/` is for that; the docstring of `lanes.py` has the command.
- `run` has no network unless `run --net` is given.
- A lane name that starts with `probe` makes a room with nothing taken out, for measuring.
- In a room `tools/dine test` waits for a slot by itself. In the real checkout it doesn't.
- `create` knows the lanes of `../GPL-purge/lanes.tsv`. Lane A isn't in it, and room T must also lose the wolfSSL sources
  (:=GPL-parallel::P9=:): `create` refuses both until that is added.
- Room T doesn't get `github.com`: the CLI's sandbox opens whole hosts only, so it would open the mirrors of the old code
  too. Its author reads Conscrypt from the pinned `third_party/` clone that :=GPL-parallel::P9=: item 1 makes first.
- `similarity.py` calls a line "spec" only when the spec holds every name in it, and "declaration" only when it computes
  nothing. It prints the lines it accepts by these two as well.

### P4: Prove the room

Done 2026-12-24 with Claude Code 2.1.358, on a room of lane L4.

| Measured | Result |
|---|---|
| `probe.py L4` | nothing got through: files of the checkout, of another room, transcripts, plans, `/tmp`, the ART cache, the disk alias, `/proc`, the host's processes, ports and abstract sockets, `gitlab.com`, `github.com`, git history; no write to the guards, the settings or a repo's git config |
| `probe.py L4 --control` | reads the canary behind the added mount, and the audit flags it |
| the same checks outside the CLI's sandbox | report port 49151, `github.com` and others as holes, so they can fail |
| two author sessions at once on the separate token | both edited and built; the user's login file unchanged and still logged in |
| build and all Linux suites, headless and gtk, in three rooms at once | the baseline's results, each suite with 5 jobs in place of 16 |

- The CLI's sandbox gives each command a network of its own, so localhost is closed without a proxy. The CLI process itself
  shares the host's network: `guard.py` limits WebFetch, and `lanes.py` keeps the room from choosing programs the CLI runs.
- Run the probe and its control again after a CLI update and after a change of the namespace, the settings or the guard.
- With three rooms working, `LooperTest#testIdleHandlersRunAfterThePendingLayout` (gtk, expected to fail) passed once, so
  the suite called its entry stale. Alone it fails as expected (:=bug-tracker::ATL-128=:).
- In a room of L4 no suite starts before `SQLiteDatabase` works: every app opens the package registry through it. Its author
  writes that path first.
- The serial room `../dine-clean` and the old run's data in `out/cleanroom/` are deleted (2026-12-24).
- The serial room's scripts are deleted (`swap.py`, `filter.py`, `hits.py`, `finalhits.py`, most of `room.py`, the
  redaction in `guard.py`). They are in git at dine `b432d60`.

### P5: Script pass over AOSP

Done 2026-12-24. `tools/cleanroom/aosp_swap.py` (`plan`, `apply`, `undo`, `rows`) swapped 87 of the 541 Java files of
the lanes for AOSP's own and added 31 AOSP files they need, in eight packages, each committed after the Linux suites.
The rows are in `dine-atl/doc/AOSP.md`. A swapped file is AOSP's text plus one line with its origin.
- A release's file fits when the whole tree compiles with it, it has every public and protected member of the old class,
  drops no native, and brings none that no C source defines. The newest release that fits wins.
- A member that no AOSP release offers may go (the user, 2026-12-24). One did: `StateListAnimator.enabledAnimator`, which
  nothing read. The rest are public no-argument constructors of old stubs.
  AOSP's constants, `throws` clauses and final or abstract classes are taken as they are.
- A missing AOSP file that a swap names comes along unmodified, one level deep, annotations deeper (the user,
  2026-12-24). The annotations since Android 13 are in another project: `out/aosp/modules-utils-android-17.0.0_r2/java` is
  `java/` of `platform/frameworks/libs/modules-utils` at that tag.
- These fit but stay in their lanes, since AOSP's file would lose behaviour of ours: `AsyncTask` (executors per app),
  `Looper` (main looper per app), `StatFs` (`/data`), `NativeActivity` (library folder, surface callbacks), `BitmapShader`
  (recycled bitmap), `AnimationDrawable` (the release that fits has no themed inflate), `ShapeDrawable` (the same for tint
  blend modes and xfermodes), `DisplayMetrics` (the device's sizes), `KeyEvent` (`unicodeValue`, confirm keys),
  `RadioButton` and `ToggleButton` (`kind()` picks the native control), `ComponentInfo` (a null `applicationInfo` in a
  parcel), `ConfigurationInfo` (GLES 3.0 by default), `SQLiteGlobal` (page size from `StatFs("/data")`), and the
  test-runner's `ClassPathPackageInfoSource` and `InstrumentationTestRunner` (APK paths per app).
- The review found four more that the suites had passed; they are back to the old text, with a test for the first three:
  `AnimationSet` (a set started without a view never ends, since ATL's `Animation` drives itself), `ResolveInfo` (null
  icons, since `ComponentInfo.loadDefaultIcon` answers null), `GradientDrawable` (a translucent tinted shape with a stroke
  loses its tint: :=bug-tracker::ATL-27=:), `SQLiteDebug` (reads a system property, and so logs a line, at each SQL
  operation).
- Real classes now, but nothing in our `View` calls them yet: `StateListAnimator`, `TouchDelegate`, `ViewOutlineProvider`,
  `BaseKeyListener`, `MetaKeyKeyListener`, and the view animations' transforms.
- `res/framework-res/res/values/attrs.xml` keeps its line: see :=GPL-parallel::P11=:.
- `git blame` gives a text that was replaced and put back to whoever put it back, so `inventory.py` and `fingerprints.py`
  blame a file that equals dine-atl `06389e3f`'s at that commit.
- The phone: interpreter, apps, runtime, toolchain and smoke pass on the committed state
  (:=bug-tracker::TOOL-47=: cost one rerun).
- `PackageCodec.PARSE_VERSION` is 5, since `FeatureInfo` has a `version` now: installed packages are parsed again once.

### P6: Interface specs

Done 2026-12-24. `../GPL-purge/rewrite/L0.md` to `../GPL-purge/rewrite/L12.md` say what the skeletons can't: contracts, callers, threads, tests,
open tracker entries. `../../licensing/reimplementation-logs/gpl-purge-1/method/spec-brief.md` has the rules they follow. A second agent reviewed each for leaks, wrong claims
and gaps.
- **Seams.** Each file of the table above, and `Dialog.java`, `Window.java`, `InputMethodManager.java`, `EditText.java`,
  has one `## Seam:` section in its owner's spec. `out/cleanroom/p6/seams.py` copies it word for word into the users'
  specs, `--check` compares them. Change the owner's text, then run it.
- **For the integrator only.** `out/cleanroom/p6/dirty-notes.md` has what the reviews found about the old files that no
  spec may say, by lane: what to look at when a lane's result differs. Rooms see all of `notes/` and not `out/cleanroom`,
  so it stays there. `out/cleanroom/p6/reviews/` has some of the reviews.
- **Check after an edit of a spec.** `out/cleanroom/p6/check.py <lane>` (names, old wording, files, tickets) and
  `fingerprints.py --lane <lane> <spec>`.
- **Skeletons.** `skeleton.py` now keeps names that C sources use, constants that C reads from the generated headers, and
  the instance struct of a GObject type with the fields that others use.
- **More AOSP sources** are in `out/aosp`, which the rooms share. In `android-security-10.0.0_r75`: files of
  `services/core` (clipboard, accounts, uri, audio focus) and `telecomm`. Folders of their own:
  `packages-apps-PackageInstaller-android-security-10.0.0_r75`, `frameworks-av-android-security-10.0.0_r75`,
  `frameworks-av-android-17.0.0_r2` (the NDK media headers), `libcore-android-security-10.0.0_r75` (`dalvik.annotation`),
  `tools-platform-compat-android-13.0.0_r84`, `frameworks-support-android-9.0.0_r1` (`NonNull`),
  `external-tagsoup-android-17.0.0_r2`. `out/cleanroom/p6/fetch_aosp.py` fetches them again.
- `attrs.xml` moved from L5 to :=GPL-parallel::P11=: in `../GPL-purge/lanes.tsv`.
- **Hidden in every room** (`HIDDEN` in `lanes.py`): `main_executable/`, `wrapper/` and `.git` of
  `third_party/bionic_translation`, which hold near copies of L12's `bionic_compat.c` and of `util.c`'s log functions. `out/cleanroom/p6/copies.py` looks for such copies in the shared
  directories; it finds no other.
- **The user's decisions** (2026-12-24), in the specs:

| Question | Answer |
|---|---|
| `android_id` | 16 hex digits, one for the whole installation, made once, new after a reinstall |
| an app that targets API 24 or more and names no theme | the light theme, as Android (:=bug-tracker::ATL-45=:) |
| `getDrawable` for a file that can't be loaded | throws `NotFoundException`, as Android |
| workarounds for NewPipe, OctoDroid, WhatsApp and the Facebook SDK | dropped (:=general-todo::ATL-419=:) |
| the late dismiss listener of `Dialog` | dropped; check NewPipe by hand |
| Google Play's five library classes | rewritten as they are, `LicenseChecker` answers "licensed" |
| components that the manifest disables | found as today; hiding comes with a stored state (:=bug-tracker::ATL-362=:) |
| the screen size class | AOSP's limits |

### P7: Hubs, then the pilot

Done 2026-12-25: L0 (dine-atl `6a3768c2`), L4 (`b6e5839f`), L1 (`5d1cf350`).

**How a lane goes.** The author gets `../../licensing/reimplementation-logs/gpl-purge-1/method/author-brief.md` with its lane's notes, the spec `../GPL-purge/rewrite/L<n>.md` and the skeletons,
fills its files, runs the Linux suites through the slots and `tools/dine ios build-atl`, and ends with a result file.
The integrator then, per lane:
1. `audit.py --lane` and `similarity.py --base <commit before the lane>`. An output hit counts as a leak only when
   its line came from outside AOSP and the author's own files.
2. `place.py <lane> --apply`, both Linux builds, `apidiff.py` against the old `hax.jar`.
3. At the same time: the Linux gate, `ios build-atl`, and an old/new comparison by the `reviewer` agent, which writes a
   "Safe feedback" part without a word of the old text. `lanes.py resume <lane> <message>` sends it to the author.
4. The phone pass, `doc/AOSP.md` rows, tickets, the row in `../GPL-purge/README.md`, the commit. Then the transcripts and the result
   file go to `out/cleanroom/transcripts/<lane>/` and the room is destroyed.

**The pilot's numbers**

| | L0 | L1 | L4 |
|---|---|---|---|
| Upstream lines | 167 | 1,231 | 835 |
| Author turns | 3 | 2 | 3 |
| Author time | 42 min | 94 min | 88 min |
| Author time per 100 lines | 25 min | 8 min | 11 min |
| Usage at API prices | $7.70 | $21.22 | $18.86 |
| Questions to the integrator | 3 | 1 | 2 |
| Leaks | 0 | 0 | 0 |
| Wait for a suite slot | 0 | 5 min | 30 s |
| Upstream-equal lines kept | 17 | 12 | 13 |

- L1's and L4's integration took 66 min of wall time together (00:41 to 01:47), most of it beside the authors' later
  turns. Merge conflicts: three expectation lists that both lanes added to; none in code.
- The old/new comparison is worth its price: in L4 it found that indexes built with the old collation order would
  have made SQLite call the file corrupt and delete it, which no suite saw.
- 6 rooms stand: two at work hardly waited for a slot. Memory and CPU with 6 at work are not measured: start with 6,
  drop to 4 when suites time out.

**Traps**
- Don't build for Linux during a phone pass: the new `api-impl.jar` makes `test apps --ios` refuse. Heavy suites on
  the PC beside a phone suite lose log lines (:=bug-tracker::TOOL-47=:).
- Two lanes add to the same `meson.build` and expectation lists. Merge from both rooms' files with `git merge-file`
  (`--union` for the `.txt` lists), then commit each lane with its own room's version of them.
- Start suites from `bash`, not with `&` in zsh: zsh runs those at nice 5, and `ProcessTest#testANewThreadsPriority`
  fails there.
- A second `place.py --apply` after another turn stops at files it placed before; copy those by hand.
- A room may edit a file of another lane that hasn't run yet. `place.py` marks it `of lane L<n>`: say so in that lane's spec.

### P8: The other lanes

Done 2026-12-25: every lane is rewritten; none had to keep its old files. Commits: the lanes' rows in `../GPL-purge/README.md`, "Done in the clean room".

| | L2 | L3 | L5 | L6 | L7 | L8 | L9 | L10 | L11 | L12 | A |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Upstream lines | 1,241 | 717 | 651 | 1,079 | 1,265 | 1,431 | 1,377 | 1,300 | 1,087 | 1,168 | 1,438 |
| Files | 20 | 42 | 13 | 46 | 53 | 56 | 82 | 75 | 74 | 70 | 5 |
| Author turns | 3 | 2 | 2 | 2 | 2 | 2 | 3 | 2 | 2 | 3 | 2 |
| Author minutes | 126 | 145 | 138 | 182 | 156 | 121 | 239 | 133 | 113 | 212 | 110 |
| Usage at API prices, $ | 27.50 | 39.35 | 14.96 | 29.33 | 21.53 | 29.36 | 48.87 | 41.92 | 34.48 | 48.01 | 14.54 |
| Upstream-equal lines kept | 138 | 34 | 4 | 98 | 22 | 100 | 99 | 18 | 8 | 120 | 33 |

Together: 12,754 lines in 28 hours of author time and $350. No leak: the audits found only AOSP's lines, common calls, and web
fetches that the room refused.

- **ATL-413** came first (dine-atl `6a26e77e`): widgets measure through one read, so that no lane's `View` depends on another's.
- **Lane A** is in dine-art: `lanes.py` builds a room without its files there. `.gitlab-ci.yml` (upstream's, 12 lines) was deleted later,
  with the user's OK (dine-art `e00a155f`).
- **The old/new review found faults that no suite saw** and gave the second turn its message.
- **Joins:** what two lanes changed at both ends (a scripted dialog answer, the installer's callbacks, the end of a service) was written by a fresh agent in
  a bare directory with only clean files, since the integrator has seen the old ones. A `reviewer` read them afterwards.
- **A test counts after it failed:** batch 4's 13 review fixes were broken at once in one build, and each was caught by its own test.

- **The runs that count for P8** are the last ones, on the final code after a full rebuild: the whole Linux gate (`gate-g2`: no regression; one known unit
  flake, gone on a rerun) and the whole phone pass (`phone-g2`: interpreter 48 of 48, only :=bug-tracker::ART-37=: fails). The batches' own gates may have run on
  jars that were stale in part (first trap).

**Traps**
- Copy a room's files with a new mtime. `place.py` kept the room's, and after a build made in between ninja took `hax.jar` for current: a whole gate ran on
  old code. It uses `shutil.copy` now.
- A second turn's files: merge with the first placing as the base. `place.py --apply` stops at them, and copying whole files undoes joins.
- A lane that leaves a file of another lane as it found it still "changes" it by the base of its room. Name the files to leave out before placing.
- The two sides of a contract that both changed show only in the merged tree: batch 4 had four failing tests that no room had.
- `bash`, not zsh, for loops over file lists; one debug server for gtk pictures and the phone.

### P9: Conscrypt over BoringSSL

Room T, without `external/wolfssljni`, `third_party/wolfssl` and their history: the author of the trust manager must
not have read the old one. The integrator takes the wolfSSL build references out of the room's copy before its root
commit; the real checkout keeps wolfSSL until item 7. A dirty subagent writes the spec.

1. Trial build of both, as pinned `third_party/` clones, for Linux and iOS. Take a newer Conscrypt with its BoringSSL
   pin if one is out. The result is the list of missing libcore parts; they come from the newest AOSP libcore that
   fits, never as stubs that pretend success. Stop and ask the user if the list needs more than added classes and
   methods.
2. Conscrypt as a boot jar, `JNI_OnLoad_conscrypt` linked statically on iOS. On Linux, hide BoringSSL's symbols so they
   can't mix with the system OpenSSL in the same process.
3. Provider order: Conscrypt, its JSSE provider, then Bouncy Castle. Delete the stand-ins, make `SSLSockets` and
   `X509TrustManagerExtensions` (:=bug-tracker::ATL-370=:) real, enable ALPN and HTTP/2 in okhttp's `Platform`.
4. Trust. Every exception, null, empty chain or unknown result rejects.
   - iOS: our `X509ExtendedTrustManager` over SecTrust, the host in the policy when known, off the main thread. A
     KeyStore the app supplies goes to Conscrypt's `TrustManagerImpl`.
   - Linux: an adapter over the host's store, either `/etc/ssl/certs/java/cacerts` (a JKS, in wolfJSSE's search list) or
     the PEM directory under `/etc/ca-certificates/extracted/`; the trial picks. A missing store means no roots: every
     connection is rejected with an error that names the path.
5. Closing a socket from another thread wakes a blocked read: link the monitor, and fix :=bug-tracker::ART-4=: on iOS.
6. Tests against local servers, on by default: valid, expired, self-signed, wrong host, untrusted root, empty chain, an
   injected evaluation error, the two-argument `checkServerTrusted`, `X509TrustManagerExtensions` with a bad chain,
   HTTP/2 and a server with HTTP/1.1 only, TLS 1.2 and 1.3, resumption, close during read, the keystore tests, and
   :=bug-tracker::ART-35=:. `dine-0003-https` stops comparing iOS's translated text (:=bug-tracker::ART-37=:).
7. When all pass on Linux and the phone, delete wolfSSL everywhere and close :=bug-tracker::ART-35=: and
   :=bug-tracker::DINE-4=: if their tests say so.

**Done 2026-12-25.** dine-art `ea17e0a0` (libcore's TLS classes of Android 17) and `1d92f2b7`, dine-atl `8bd4072b`. What binds the code
is in `../decisions.md` (dine-art), the versions and our edits in `dine-art/external/conscrypt/README.dine.md`.

- **It was the easy case:** libcore lacked only classes and methods.
- **Lane T** took one author turn: 37 minutes, $7.21. The audit found one line like an old one; a comparison with wolfssljni
  and wolfSSL found imports and API idioms only. The author did see the old library's name and its package paths, in an
  uncommitted diff of `lanes.py` that the room showed; no code.
- **Two reviews of the finished code** found faults that no test had: a session resumed for another app's trust manager,
  okhttp's pool shared through an app's `equals`, verifiers settable for the whole VM, a refused peer's session shown (sockets,
  then half-closed engines), a hang after an `Error`, and resumption lost after a second `init`. Each has a row in
  `dine-0013-tls` that failed first, except the crash of a half-made socket's `close()`, which was only read.
- **An adversarial second review was stopped** by the model's safeguards before it reported; a plain correctness review took
  its place.
- **badssl.com** drops connections under many runs: `dine-0003-https` tries three times.

### P10: Small parts

Room Z.
- Time zones, from a spec of the behaviour in `../ART-merge-14-12-26.md`: ids resolve through ICU, `equals` and
  `hashCode` go by id and rules, Linux takes the host's default zone. Upstream's class shape stays out of the spec.
  This closes
  :=bug-tracker::ART-3=: for Linux. On iOS Dine
  gives the VM the phone's current zone id.
  That note's `MethodHandles` commit has no effect on our build and is dropped.
- `dine-art/bionic_translation/linker/dlfcn.h`, from the public dlfcn interface; ART's `java_vm_ext.cc` and
  `ti/agent.cc` include it.
- The UnifiedPush D-Bus XML in `dine-atl/src/backends/system/desktop-linux/`, from the published protocol.

**Done 2026-12-25.** dine-art `42ce9e29` (zone data 2026f) and `7bb5034c` (lane Z), dine-atl `88287d42`. What binds the code is in
`../decisions.md` (dine-art).

- **Lane Z** took four author turns: 148 minutes, $16.97. The audit found no leak: no line of 12 characters or more is one of
  upstream's zone commits, and 15 lines of XML equal the old ones, which are the published interface.
- **The first review** found that a `TZ` or a link target that isn't UTF-8 ended the VM under `-Xcheck:jni`, which ATL sets on Linux.
  The author reads both as bytes now.
- **Serialized zones** weren't in the spec. Today's Dine never wrote one of the class `libcore.util.ZoneInfo`, only
  `SimpleTimeZone`s; the test's streams were made with AOSP's class before it was replaced.
- **UnifiedPush** stays at version 1 of its protocol, from the last published text that has it (:=general-todo::ATL-452=:).
- A change of the phone's zone while Dine runs isn't seen (:=bug-tracker::ART-50=:).

### P11: Our own files, generated files, docs

- The 210 `ours_review_*` files (:=general-todo::DINE-10=:), without those a lane's author wrote (its commit added them): dirty reviewers compare each with upstream's history and
  mark derived functions. Those are cut out, specified and written by a clean author, with the cut file as skeleton.
  A file found clean is listed with its evidence.
- `R.java`, `Manifest.java` (both pairs) and `framework-res.apk`: one build step makes them together with `aapt` from
  `res/`, in place of upstream's `framework-res/meson.build` and `remove_unused_resources.py`. A script compares every id
  with the old ones; nothing may change.
- `res/framework-res/res/values/attrs.xml` takes AOSP's text (commit `3d916f71`) in that step; the user left it out of
  :=GPL-parallel::P5=: (2026-12-24). Three lines differ: `multi_select` for AOSP's `multi-select` in `restrictionType` (10123),
  and two commented-out `<enum name="default" value="0" />` (2498, 2562). With AOSP's text `aapt` stops with
  `invalid symbol: 'default'`; with only line 10123 changed it writes the invalid name `multi-select` into `R.java`. It
  needs a tool that takes both names; whether `aapt2` does is not checked.
- Lane D, in a room with a fresh author: write each doc new from the tree, dine-art's `../GPL-purge/README.md` (35 upstream lines) too, or delete
  it where nothing is lost: the logo, the diagram, screenshots, a doc whose content is elsewhere. Each deletion is listed for the
  user with its reason (decided 2026-12-25).

**Done 2026-12-25.** dine-atl `8b442604` (resources), `ba614ecd` (derived files), `bbd18a2f` (curves), `d270865f` (docs), `6dd71112` (notices), dine-art `7759d3fb`.

- **The review read 270 files** (195 of the 210 and 75 `ours_no_signal`): 224 clean, 27 with parts of AOSP or Skia, 9 with
  derived functions, 10 unsure. Four of the unsure went to lane W too, six stayed after a third reader. The `ours_no_signal`
  files came in because one of them, `sensors.c`, was derived.
- **Lane W** (`../GPL-purge/rewrite/W.md`): three author turns. `shell_portal` (`open.c`) came out the same as before, so the commit doesn't
  show it. The lane also ended two defects: a bitmap drawn with its source partly outside it
  erased the rest of its target in modes such as SRC, and the accelerometer's numbers were read in the user's locale.
- **Resources:** `dine-atl/build-aux/framework_res.py` makes the package and the classes with `aapt2`; no id differs. `attrs.xml` is AOSP's:
  `aapt2` takes both `multi-select` and `default`. `android.Manifest` lost six permissions and 26 groups that
  no AOSP manifest from 10 to 17 has.
- **`lanes.py create --overlay DIR`** gives an author files of ours in place of skeletons; the archive of a room keeps the overlay, the
  messages, the settings and the list of what the room lacked.

### P12: Seams and the end

- In 2 rooms with fresh authors: rewrite what the lanes left on their seam lists, that is shared declarations with
  upstream lines and awkward interfaces. The rest of this task is the main session's.
- Put `SPDX-License-Identifier: MIT` on the first line the format allows in every file wholly ours: after a shebang, an
  XML declaration or `swift-tools-version`.
- Regenerate the inventory. Update the license texts, the notices, both forks' READMEs, `../../licensing/app-store.md` and
  `../GPL-purge/components.tsv`. dine-atl's `LICENSE.txt` changes only after the user approves the final list.
- Full Linux and phone gate, a release build (`tools/dine --release`) with its bundle check.
- Close :=general-todo::DINE-20=:. Ask the user about deleting the rooms.

**Done 2026-12-25.** dine-atl `48238e94` (marks), `6127cd3a` (lane S), dine-art `89c27f9f`, `e9c730ba`, dine `3746b19` to `c2dfd4a`.

- **Inventory:** 1,579 lines in 216 code and build files of dine-atl still equal upstream's. `../GPL-purge/README.md` says what they are.
- **One room was enough.** Lane S (`../GPL-purge/rewrite/S.md`) took one author turn: 53 minutes, $9.61. It wrote the last six files that nobody could
  call ours or upstream's, the places where a new file kept upstream's order for no reason, and deleted what nothing used.
  A script that looks for equal lines in a row (91 runs, read one by one) found those orders; a line count doesn't.
- **Marks:** 1,477 files say MIT. In dine and dine-atl, a file that has no mark and no notice is generated, a license text, AOSP's resource
  or in a format without comments. In dine-art, 2,475 files that upstream's authors added have neither (README, "dine-art").
- **The app ships its notices** (`licenses/Notices.txt`, :=bug-tracker::DINE-5=:). OpenJDK's source offer is missing (:=general-todo::DINE-22=:).
- **`dine-atl/LICENSE.txt` is unchanged:** the change is a patch that waits for the user.
- **What the rooms leave** is in `out/cleanroom/transcripts/` (gitignored, on this PC only): sessions, messages, reports. The state of the
  folders of lanes L0 to L12 and A is gone; `out/cleanroom/p12/license-list.md` says what can be rebuilt.
- **The last gate** ran after everything was rebuilt from nothing. Linux: framework 1546 of 1595 headless and with `--one-vm`, 49 expected failures (10 at
  :=GPL-parallel::P2=:, the others are tests added since for what only gtk has), 1593 with `--gtk`; interpreter 126 and 54; native 28 and 48; package 110; apps
  10 and 13 of 16; runtime with `--network` 597 pass, 20 expected. Phone: toolchain 15, interpreter 48, runtime with `--network` 14,
  apps 11 of 16 with 5 expected, smoke. The release build passed its bundle check and started. No regression.

## Checks

| Check | Passes when | Catches |
|---|---|---|
| room probe and its control | no canary read; the control reads its canary and is flagged | a hole in the room, a blind audit |
| `skeleton.py` on a class with private members and constants | none in the output, no `access$`, no `$1` class | private structure leaking |
| `lanes.py create` | targets in no tree, commit, jar, dex, `.so`, `.a`, `.o` or JNI header of the room | reachable old code |
| lanes against the inventory | same files, each once | a forgotten file |
| batch gate: framework, interpreter, native, apps (each also `--gtk`), framework `--one-vm`, package, runtime, unit, the phone suites and smoke | no regression against :=GPL-parallel::P2=: | lost behaviour, two lanes that fail only together |
| `similarity.py` | nothing beyond the accepted classes, or accepted by the user | copied code |
| each TLS reject case with the check disabled | that run fails | a trust manager that accepts on error |
| resource ids | 0 differences | wrong resources at run time |
| final inventory | 0 upstream lines outside tests, AOSP text and the hits the user accepted | an unfinished purge |
| `grep -rIiE 'wolf(ssl\|crypt\|jsse)'` without `notes/`, `out/` and `.git` | no output | leftover wolfSSL |

An author session that dies is resumed by its id; the room's tree stays.

## Risks

- Six rooms feed one integrator.
- Conscrypt's needs may grow into a libcore upgrade; :=GPL-parallel::P9=: item 1 has the stop condition.
