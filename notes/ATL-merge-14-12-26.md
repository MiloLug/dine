# ATL-merge-14-12-26: hand port of upstream ATL d658957d..2db81583

## Task, in the user's words

- "check upstreams for atl - let's merge them into our state"
- "in the end let's just save the orch plan to notes/ATL-merge-14-12-26.md"
- "wait, so by settings you meant like the whole settings app?" (answered: no; apps' own settings
  pages built with `android.preference`, not Android's system Settings app)

## Questions for you (the user's answers, verbatim labels)

1. Big features to include now: "Settings screens (Recommended), AccountManager, TextToSpeech".
2. Upstream's generated upcall layer: "Own later stage".
3. How to run: "Orchestrated run".
4. Recording and commits: "Note + batch commits (Recommended)" (decisions.md says hand-ported
   through upstream 2db81583; one dine-atl commit per batch once its builds and suites pass, plus
   a superproject commit for notes and the submodule pointer; nothing pushed).
5. Order against the ART merge plan (`notes/ART-merge-14-12-26.md`): "don't care for now, just
   store what you planned".
6. Fragments for settings screens: "AOSP 10's Fragment stack"; asked again after the settings
   question: "Keep, AOSP 10 fragments".
7. CookieManager's NewPipe special case (fb78f901): "Keep, with a todo (Recommended)".

Defaults taken without asking (from the code or the rules):
- "merge" means the documented hand port: a trial `git merge-tree` of d658957d, `dine` and
  `upstream/master` gives 102 files changed on both sides and 187 conflict blocks, and the policy
  since 2026-10-20 is "upstream isn't merged".
- :=atl-port::M7d=: is paused after :=M7d::T7=:; if it still is when this run starts, M7d's
  :=M7d::T8=: to :=M7d::T10=: run after it and :=M7d::T9=: grades against this run's final results
  (notes written by :=ATL-merge-14-12-26::T1=:).
- No overlap with another run: :=ATL-merge-14-12-26::T1=: checks that the ART merge
  (`notes/ART-merge-14-12-26.md`, another session's plan) and M7d are not under way; whichever
  ran before is in its baseline.
- The plan's namespace is the file's name, `ATL-merge-14-12-26`: active file
  `notes/ATL-merge-14-12-26.md`, done file `notes/done/ATL-merge-14-12-26.md`. No Stages-table row
  (not a port milestone).
- "just save": :=ATL-merge-14-12-26::T0=: only writes the file; nothing is launched now. The bookkeeping
  that says the run is under way (namespace row, `notes/steps.md`, M7d's run notes) moves to
  :=ATL-merge-14-12-26::T1=:, so it lands when the user starts the run with
  `/orchestrate notes/ATL-merge-14-12-26.md`.
- The generated-upcall layer (b17fe9a5, 2507a605, 4704f93e, 37b8ed08) gets a general-todo `ATL-n`
  whose Owner is "its own stage, planned before the next upstream sync", and a "planned" line at
  the end of `notes/steps.md`; until then upstream `J__` calls are ported as our
  `handle_cache`/`_METHOD` calls and `@Export` annotations are dropped (a decisions.md entry).
- fb78f901 (CookieManager drops the NewPipe special case) is not ported (answer 7): our WebView
  is gtk-only, and on headless and iOS the special case keeps NewPipe off the WebView path
  (recon's reading, unverified). A general-todo code, owner :=atl-port::M9=:.
- `preference_list_content_single` (the layout AOSP's `PreferenceActivity` uses for the
  classic no-headers screen, `PreferenceActivity.java:624` at r75) is missing from our
  framework-res: :=ATL-merge-14-12-26::T5b=: adds AOSP's layout and regenerates `framework-res.apk` and
  `com/android/internal/{R,Manifest}.java` with `-Dregenerate_framework_res=true`
  (`docs/first-run.md:294-297`; done before in cff73b6f).
- c9c63fc6 (replace, not add, Play Services signatures) is ported though it changes nothing today;
  3af82f80 (LayoutParams weight and gravity, GTK_ALIGN_FILL) is ported: only the gtk backend
  reads the two fields (`backends/ui/gtk/view.c:129-160`; `grep -rn 'gravity\|weight'` over
  `backends/ui/{uikit,headless,records}` finds no layout reader), so it changes gtk layout only.

## Approach

Triage of all 63 commits is done (table below, from three recon agents reading every diff against
`dine`). The ports run as an orchestrated run (`/orchestrate notes/ATL-merge-14-12-26.md`), one
background session per batch, serial, each batch one dine-atl commit. Where upstream copied AOSP
code from a later release (b87f0455, d55c9260, c97eba42), the task takes AOSP's version of the
same classes from the release that fits our ART and libcore (the later one, or
`android-security-10.0.0_r75`), per `dine-atl/doc/AOSP.md`; apps see SDK_INT 29. Where upstream added gtk-only C (AccountManager
over libsecret, TextToSpeech over libspeechd), the task builds it the fork's way: shared Java,
slot backends for every build, no process-wide app statics. Each task plans its own batch with
the relayed consilium; the orchestrator approves plans that stay inside this file. Settings
screens come with AOSP's `android.app` Fragment stack (answer 6), as its own task before them.

## Rejected

- `git merge upstream/master`: 187 conflict blocks; against the policy in `notes/decisions.md:8-10`.
- A `git merge -s ours` marker commit: the user chose a decisions.md note.
- Upstream's AOSP-latest preference copy over its hand-written base (a7ff094b, b87f0455): mixes API
  levels. AOSP's package needs few resources we lack: 122 of the 124
  `com.android.internal.R` names its 25 files use are in our `R.java` (checked 2026-12-14); the
  two missing are `layout.main_page` (javadoc only) and `layout.preference_list_content_single`
  (added in :=ATL-merge-14-12-26::T5b=:). db4fe5aa is moot.
- Extending our 42-line Fragment stub with only what the preference classes call: the user chose
  AOSP's Fragment stack.
- Upstream's AccountManager (libsecret in api-impl-jni, `static final instance`): gtk-only, and a
  process-wide singleton breaks `notes/decisions.md:194-198`.
- Upstream's TextToSpeech natives (`g_main_context_invoke(NULL, …)`, global hash tables, no iOS):
  breaks multi-app and the per-backend rule.
- Adopting the generator now: the user chose its own later stage.
- One-session run: the user chose orchestration.
- A per-sha ledger file instead of a "hand-ported through" line: the triage table below is that
  ledger for this run, and every row is settled in it (ported, HAVE, SKIP or a ticket).
- Fixes now, features ticketed: the user chose to include all three features.

## Triage (upstream sha, verdict, task)

HAVE = our tree already does it; SKIP = doesn't apply; PORT = nearly as is; ADAPT = rewritten for
our tree. "Where" lines come from recon agents reading the code; each task confirms its rows first.
HAVE and SKIP rows are rechecked against `git -C dine-atl show <sha>` by the task of their area,
since a wrong one loses an upstream fix silently: the view rows (b52baa89 to f47b3200) by
:=ATL-merge-14-12-26::T2=:, 19919518 by :=ATL-merge-14-12-26::T3=:, b93e01ee, c97eba42, 099f77f3 by :=ATL-merge-14-12-26::T4=:, db4fe5aa by
:=ATL-merge-14-12-26::T5b=:; the generator rows and fb78f901 become tickets in :=ATL-merge-14-12-26::T9=:.

| sha | subject | verdict | task, where |
|---|---|---|---|
| b52baa89 | ViewGroup touch propagation in Java | HAVE | AOSP `ViewGroup.dispatchTouchEvent` (`ViewGroup.java:556`), `ATLInput` |
| 2db81583 | drop old propagation paths | SKIP | `decisions.md:292-298` |
| f9544464 | PopupWindow AOSP-like propagation | SKIP | AOSP `PopupWindow.java:2440` |
| 7703f629 | Button consumes touch only when clickable | HAVE | `Button.java:34-37`, AOSP `onTouchEvent` |
| 71bd9095 | SeekBar onTouchEvent to GTK | HAVE | `input_take_native` (`android_widget_SeekBar.c:21`) |
| aede8668 | invisible widgets insensitive | SKIP | `canReceivePointerEvents`; `decisions.md:515` |
| 3af82f80 | LayoutParams: drop weight/gravity, FILL | ADAPT | T2: `View.java:1273-1288`, `ViewGroup.java:1317-1333`, `slots/ui.h` `ui_layout_params`, `backends/ui/gtk/view.c:124-160` |
| 3db33fad | EditText/PopupWindow weak listener refs | HAVE | AOSP listener lists; `backends/ui/gtk/edit.c` |
| 4f394bdc | PopupWindow setOutsideTouchable | HAVE | `PopupWindow.java:807,1605` |
| aedb51f2 | PopupMenu item click listener | HAVE | `PopupMenu.java:149-153` |
| 54a616ba | View.hasFocus | HAVE | `View.java:1798` |
| 95840d99 | addViewInLayout with detached view | PORT | T2: `ViewGroup.java:159-169` via `attachViewToParent` |
| 7b6a596f | scaledVerticalScrollFactor | ADAPT | T2: `ViewConfiguration.java:75,79`, `scaled(64)` from `config_verticalScrollFactor` |
| a472c983 | AlertDialog.setView | HAVE | `AlertDialog.java:253` |
| 94d69d8c | LayoutTransition.setAnimateParentHierarchy | PORT | T2 |
| 23d0a932 | GradientDrawable.applyTheme | ADAPT | T2: base `Drawable.applyTheme`, `canApplyTheme`, `ConstantState.canApplyTheme` only |
| f9101762 | pressed/selected/activated/hovered setters | ADAPT | T2: `View.java:2030,2760,3688` are empty |
| 0e74d4b1 | getDrawableState / onCreateDrawableState | ADAPT | T2: `View.java:1185,2778,2889,3537` |
| 0c9d8ab9 | ViewGroup refreshes duplicateParentState children | ADAPT | T2 |
| 22a96b28 | CompoundButton checked state | HAVE | `CompoundButton.java:112` |
| a89317ac | ImageView passes drawable state | HAVE | `ImageView.java:117,141` |
| a5dfe537 | TextView ColorStateList per state | PORT part | T2: text colors HAVE (`TextView.java:541-559`); its `setState` on the compound drawables (left, top, right, bottom) is missing from our `drawableStateChanged` (`TextView.java:559-563`) |
| 972d4e5c | View.layout re-entrancy guard | ADAPT | T2: `View.java:2479-2518`, `backends/ui/gtk/view.c:267-293` |
| f47b3200 | StateListDrawable newDrawable | HAVE | `StateListDrawable.java:298` |
| f02f15ca | Drawable.isAutoMirrored | PORT | T2: `Drawable.java:457` |
| d1ae3103 | ContentProvider.PipeDataWriter | ADAPT | T3: AOSP's generic `PipeDataWriter<T>` and `openPipeHelper` |
| c0149c2b | ContentProvider.call | ADAPT | T3: per-app `atl_get_content_provider(processApp(), authority)` |
| d55c9260 | ContentProvider batch operations | ADAPT | T3: AOSP `ContentProviderOperation`/`Result`, `applyBatch`; `ContentValues.putObject` (API 30) not added until a consumer needs it |
| cf927d5f | Uri parcelable | PORT | T3: `net/Uri.java` has no `CREATOR`; check `UriPermission.java:53` `readParcelable(null)` |
| 576ec0a8 | Parcel reads past end give zero/null | PORT | T3: `os/Parcel.java` |
| f3b39276 | Binder.transact dispatches onTransact | PORT | T3: `os/Binder.java:33` returns false |
| 45e675b8 | sync adapters on requestSync | ADAPT | T3: `ATLLoadedApp.ofCurrentThreadOrThrow()`, 3-arg `startOrBindService`; AOSP `SyncResult`, `SyncStats`; unbind, real `ComponentName` |
| c9c63fc6 | ATLSigHelper replaces GMS signatures | PORT | T3: `atl/ATLSigHelper.java:31-46` |
| 19919518 | Activity lifecycle callbacks | HAVE | `Activity.java:182-253`, `LifecycleCallbacksTest` |
| 3dc0a403 | FragmentTransaction mounts the view | ADAPT | T5a: AOSP Fragment stack replaces `app/Fragment.java` (42 lines), `FragmentManager.java`, `FragmentTransaction.java` |
| 3f05cced | Fragment not started immediately | ADAPT | T5a: AOSP's `FragmentManager` state machine moves fragments with the activity |
| b8ead063 | misc fixes for preferences | PORT part | T5b: `ListActivity.java:324` `onListItemClick`; the AlertDialog parts HAVE |
| db4fe5aa | standard views in preference layouts | SKIP | moot with AOSP's `PreferenceFrameLayout`, `PreferenceImageView` (T5b) |
| a7ff094b | classic preference framework | ADAPT | T5b: AOSP `android.preference` |
| b87f0455 | preference descendants from AOSP | ADAPT | T5b: same, AOSP |
| bbb4d469 | basic AccountManager | ADAPT | T6 |
| b93e01ee | LocationManager.getAllProviders | HAVE | `LocationManager.java:215` |
| c97eba42 | Location.distanceBetween | HAVE | `Location.java:470` |
| 4cd0a7d7 | Oeffi stubs | PORT 3 of 4 | T4: 5-arg `registerReceiver`, `Geocoder(Context, Locale)`, `BitmapDrawable(Resources, InputStream)` |
| fb78f901 | CookieManager drops NewPipe hacks | SKIP | answer 7; code in T9 |
| cd576667 | stubs for new code paths | PORT 4 of 5 | T4: `Debug.getRuntimeStat`, `CheckedTextView.getCheckMarkDrawable`, `SingleLineTransformationMethod`, `AutoTransition` |
| b47453e9 | TextToSpeech via libspeechd | ADAPT | T7 |
| 6db66279 | Bitmap.getGenerationId | ADAPT | T4: `gfx_bitmap.generation` (`shared/bitmap.h:20`, bumped at `bitmap.c:130`) counts per bitmap from 0; ids unique across bitmaps need a process-wide atomic counter that each bump draws from |
| be728420 | SizeF | PORT | T4: AOSP's `SizeF` |
| 37b8ed08 | generator dependency paths | SKIP | generator ticket (T9) |
| c65b2723 | MediaCodec output buffer size | PORT | T4: `MediaCodec.java:59` |
| 099f77f3 | SoundPool init hack | SKIP | moot: M7d's SoundPool (`shared/android_media_SoundPool.c`) |
| 08cb8a48 | WhatsApp voice-note stubs | PORT | T4: `Icon.loadDrawable`, `PowerManager.WakeLock.release(int)` |
| 0cedff74 | AssetManager.seekAsset whence | PORT | T4: `android_content_res_AssetManager.c:126` passes AOSP's 0/-1/1 to `Asset_seek` (SEEK_*): `mark()` rewinds to 0 |
| 41960847 | MapLibre stubs | PORT 4 of 8 | T4: `Bitmap.getDensity`, `Typeface`, `DateUtils.getRelativeDateTimeString`, `View.ROTATION` |
| 58384f7c | native_window Vulkan for MapLibre | PORT | T4: `libandroid/native_window.c` (gtk only) |
| 45a80eb4 | ALooper_addFd on the main thread | ADAPT | T4: `libandroid/looper.c`, main looper set in `backends/loop/glib/loop.c:38`; `tests/loop/loop_test.c` stubs |
| 83226db3 | openAssetFd non-existing paths | PORT | T4: `android_content_res_AssetManager.c:68-71` |
| 4e0a1f77 | CoMaps stubs | PORT 3 of 4 | T4: `Environment.isExternalStorageEmulated(File)`, `View.setZ`, `RotateAnimation` |
| b17fe9a5 | upcalls use generated wrappers | SKIP now | generator ticket (T9) |
| 2507a605 | tools: jni_upcall_gen | SKIP now | generator ticket (T9) |
| 4704f93e | Export annotations | SKIP now | generator ticket (T9) |
| 62e45efd | MediaSession.Callback methods | PORT | T4: `MediaSession.java:18` empty `Callback {}` |

## Rules every task follows

- `/static/projects/mine/dine/CLAUDE.md` in full, in particular: never build the two Linux ATL
  builds at once (`tools/dine linux build atl`, then `atl-headless`); `tools/dine ios build-atl`
  after the Linux build; both forks keep building and passing on Linux; phone and Linux-build
  debugging only through `dine-peek` and `dine-debugger`; after a fix makes tests pass or after
  adding tests, rerun with `--update-expectations` and give a reason per changed entry in the
  result file; no commits in the forks: the orchestrator commits per task.
- Read the upstream diff of every row the task owns (`git -C dine-atl show <sha>`) and confirm the
  row's verdict and "where" against our code before porting; a row that turns out wrong goes to
  the orchestrator in the gate.
- `notes/decisions.md` dine-atl section decides where upstream edits land. Upstream `J__` upcall
  wrappers are written as our `handle_cache`/`_METHOD` calls; `@Export` annotations are dropped.
- Ports reimplement; where AOSP has the code, AOSP's (Apache-2.0, any release) is taken over
  upstream ATL's lines (the GPL inventory `notes/GPL-purge/` counts ATL lines to rewrite later).
- A stub upstream added gets AOSP's implementation when it is small and its dependencies exist
  in our tree (e.g. `RotateAnimation`, `AutoTransition`, `SingleLineTransformationMethod`,
  `DateUtils.getRelativeDateTimeString`); otherwise it stays a stub and gets a general-todo code
  in the result file (as automatic and periodic sync in :=ATL-merge-14-12-26::T3=:).
- AOSP ports cite their tag, any release (fetch: `curl -s
  "https://android.googlesource.com/platform/frameworks/base/+/refs/tags/<tag>/<path>?format=TEXT"
  | base64 -d`; other repos at the port's tag, else `android-10.0.0_r47`;
  `android-security-10.0.0_r75` is the tag dine-art's ART is on), keep AOSP's notice and get rows
  in `dine-atl/doc/AOSP.md`. Code must build and run on our ART and libcore.
- Several apps in one VM: no process-wide app or Context statics (`notes/decisions.md:194-198`);
  per-app state hangs off `ATLLoadedApp`; framework runs include `--one-vm`.
- A new native called from shared Java has an implementation in every build (gtk, headless, uikit):
  `nm` of the headless `.so` and the iOS `.a` shows it. New natives behind a slot follow
  `notes/atl-port.md` "Backend slots", "Interface rules", "How the interface grows" (backends hold
  no JNI; a slot function lands with an implementation in every backend; no GTK or glib outside the
  desktop build; headless links with `-Wl,--no-undefined`).
- New Java files are added to `src/api-impl/meson.build`. A task that adds or changes a native
  lists the regenerated `src/api-impl-jni/generated_headers` files in its result's Files: the iOS
  build reads them from the tree.
- A task that changes what the iOS build runs (the jar or C it compiles; every task from
  :=ATL-merge-14-12-26::T2=: on) ends with `tools/dine ios run`, `tools/dine test interpreter --ios` and
  `tools/dine test smoke` (it holds the phone for that). A launch failure after days of running is
  the free Apple ID's 7-day profile: `tools/dine ios run` re-signs; not a regression.
- A golden or expectation that changes is checked by screenshot or log before
  `--update-expectations`, with the reason in the result file; a layout shift on gtk from
  3af82f80 is named as such, never written off unseen.
- A test or check counts only after a run where it fails without its change (mutate the guarded
  line, run, see it fail, restore); name that run in the result file.
- Comments state only what the code can't show (`~/.claude/rules/comments.md`); sweep every
  touched file.
- New packages: pacman, then paru, then uv (`CLAUDE.md`); a row in `docs/first-run.md` and
  `dine-atl/doc/Build.md`.

## Tasks

Order: :=ATL-merge-14-12-26::T1=:, :=ATL-merge-14-12-26::T2=:, :=ATL-merge-14-12-26::T3=:, :=ATL-merge-14-12-26::T4=:, :=ATL-merge-14-12-26::T5a=:, :=ATL-merge-14-12-26::T5b=:, :=ATL-merge-14-12-26::T6=:, :=ATL-merge-14-12-26::T7=:,
:=ATL-merge-14-12-26::T8=:, :=ATL-merge-14-12-26::T9=:, one at a time: every task edits api-impl and builds, and the two Linux
builds share `src/api-impl-jni/generated_headers`. Every task that builds holds the Linux build
slot and, for its closing `-ios` rows, the phone. A check that needs the user's ears never blocks
a task's Done: it goes on :=ATL-merge-14-12-26::T8=:'s list. Each task starts by rereading the result files
before it and ends, before its commit, with both Linux builds green, the Linux gate after an
upstream port (`notes/decisions.md:616-619`: `test interpreter` and `test native` (headless,
`--gtk`), `test runtime`, `test framework` (headless, `--gtk`, `--one-vm`), `test apps`
(headless, `--gtk`), `test package`) without regressions against :=ATL-merge-14-12-26::T1=:, its own checks
run, `tools/dine ios build-atl` green, and the closing `-ios` rows of the Rules.

### T0 (main session, now): this file becomes `notes/ATL-merge-14-12-26.md`

Copy this plan to `notes/ATL-merge-14-12-26.md`. Nothing else edited, nothing committed, nothing
launched. The user starts the run later with `/orchestrate notes/ATL-merge-14-12-26.md` in a
session of its own.

### T1: Baseline

Repos: superproject notes only. Holds the Linux build slot and the phone.
1. Bookkeeping: add the `ATL-merge-14-12-26` row to the namespace table of `notes/README.md`
   (active file `notes/ATL-merge-14-12-26.md`, done file `notes/done/ATL-merge-14-12-26.md`, the
   plan's tasks `T0` to `T9`, with `T5a` and `T5b`); in `notes/steps.md`, before the :=atl-port::M7d=: line, add
   "- `notes/ATL-merge-14-12-26.md` (upstream ATL hand port through 2db81583) - next", and mark
   :=atl-port::M7d=: "paused after :=M7d::T7=:, resumes after the ATL merge". Append to
   `.orchestrator/m7d/continue.md` Notes, and to the `notes` of tasks T8, T9 and T10 in
   `.orchestrator/m7d/run.json`: "The upstream ATL hand port (`notes/ATL-merge-14-12-26.md`) ran
   between T7 and T8; T8's iOS audio-session checks include its TextToSpeech; T9 grades against
   its final results (its T8 result), not T1's baseline; T10 adds to the `media` section of
   `notes/done/platform-features.md` that the port's T9 created." If M7d has resumed or finished
   by then, ask the orchestrator instead.
2. Baseline with counts in the result file: `tools/dine linux build atl`, then `atl-headless`;
`tools/dine test runtime`, `test framework` (+`--gtk`, `--one-vm`), `test interpreter`
(+`--gtk`), `test native` (+`--gtk`), `test apps` (+`--gtk`), `test package`, `test unit`;
`tools/dine ios build-atl`, `tools/dine ios run`, then on the phone `test interpreter --ios`,
`test apps --ios`, `test runtime --ios`, `test smoke`. Name pre-existing failures.
3. Recheck the frame: `git -C dine-atl log --oneline 527df9a4..dine` and
   `git -C dine-atl log --oneline 2db81583..upstream/master` after `git -C dine-atl fetch upstream`.
   New fork commits that touch a triage row, or new upstream commits, go to the orchestrator
   (new upstream commits are triaged into this table or left for the next run).
4. No other run in flight: the ART merge (`notes/ART-merge-14-12-26.md`) and M7d are not under
   way (`.orchestrator/*/continue.md`, `git -C dine-art log`); one that is: stop and ask the
   orchestrator. Name in the result file which of them ran before (their changes are in the
   baseline).
Done when: the bookkeeping is in, every count is in the result file, the recheck is answered.
This task's commit carries `notes/ATL-merge-14-12-26.md` (saved, uncommitted, in
:=ATL-merge-14-12-26::T0=:) with the bookkeeping.

### T2: Views and drawable state

Repos: dine-atl. Rows: 3af82f80, 95840d99, 7b6a596f, 94d69d8c, 23d0a932, f9101762, 0e74d4b1,
0c9d8ab9, 972d4e5c, f02f15ca, a5dfe537 (compound drawables), and the view HAVE and SKIP rows.
- View state: `setSelected`, `setActivated`, `setHovered` set state and refresh drawable state;
  `onCreateDrawableState` adds selected, activated, hovered; `duplicateParentState` children
  refresh from `ViewGroup.drawableStateChanged`. AOSP's `View`/`ViewGroup` code for these, on
  our boolean `pressed`.
- 3af82f80: drop weight and gravity from the base LayoutParams path and the `ui_layout_params`
  slot struct; gtk always FILLs. Readers to update: `View.java:1273-1288`, `ViewGroup.java:526-534`
  (`setGravity`), `AbsListView.java:5147`, `Gallery.java:1323`, `shared/android_view_View.c:65`,
  `slots/ui.h:36-40`, `backends/ui/gtk/view.c:124-160` and the records backend's no-op; grep again
  for others.
- 972d4e5c: an in-layout flag; a nested `layout()` from an `OnLayoutChangeListener` queues an
  allocate instead of `gtk_widget_size_allocate` inside an allocate.
- Tests: framework graphics `DrawableStateTest` (selected, activated, duplicateParentState, a
  TextView's compound drawable state), `ListView` selection in framework input, the interpreter
  `views-state` scenario; `ViewConfiguration` and the stubs in framework basics or input; an
  interpreter `--gtk` scenario with a `layout_gravity` child in a FrameLayout and a LinearLayout
  (3af82f80) and one whose `OnLayoutChangeListener` calls `child.layout()` (972d4e5c).
Done when: the rows ported, the tests above with mutation runs, the task-end checks.

### T3: Content providers, IPC, sync adapters

Repos: dine-atl. Rows: d1ae3103, c0149c2b, d55c9260, cf927d5f, 576ec0a8, f3b39276, 45e675b8,
c9c63fc6.
- Providers stay per app (`app.providers`); `call`, `applyBatch` and the `ContentResolver`
  overloads look them up with the calling app (`processApp()`).
- Uri parcel round trip through `Parcel` and through `readParcelable(null)` (`UriPermission`).
- Sync: `requestSync` binds the app's sync service with its real `ComponentName`, runs
  `onPerformSync` on the adapter's thread, unbinds when done.
- Tests in framework `basics` (Uri, Parcel past end, `Binder.transact` reaching `onTransact`) and
  `intents` or `system` (providers' `call`, `applyBatch` with a failing operation, `requestSync`
  reaching `onPerformSync`); a new suite only through `tests/harness/README.md`'s registration;
  each runs with `--one-vm`.
Done when: as T2.

### T4: Stubs, assets, bitmaps, media, gtk libandroid

Repos: dine-atl. Rows: 4cd0a7d7, cd576667, 08cb8a48, 41960847, 4e0a1f77, be728420, 6db66279,
0cedff74, 83226db3, c65b2723, 62e45efd, 58384f7c, 45a80eb4.
- 0cedff74: map AOSP's whence (0 current, -1 start, 1 end) to `SEEK_*` in the native; test:
  `AssetInputStream` `mark`/`skip`/`reset` reads the right bytes (fails today).
- 83226db3: `openAssetFd` of a missing path throws `FileNotFoundException` instead of crashing.
- 6db66279: `getGenerationId` changes after a native draw into `Canvas(Bitmap)` and differs
  between bitmaps (framework graphics `BitmapPixelsTest`).
- 45a80eb4 and 58384f7c touch only the gtk build (libandroid is `if desktop`). 45a80eb4: a
  `test native --gtk` row where an fd added with `ALooper_addFd` on the main looper fires its
  callback; the loop test's `ALooper_*` stubs (`tests/loop/loop_test.c:19-22`) get the new symbol.
  58384f7c builds; whether MapLibre draws through Vulkan stays unverified (no Vulkan test app).
- 62e45efd: `MediaSession.Callback` gets AOSP's empty methods, so the MPRIS native's
  `GetMethodID` finds them on a subclass that overrides none.
Done when: as T2.

### T5a: AOSP's Fragment stack

Repos: dine-atl. Rows: 3dc0a403, 3f05cced.
- AOSP's `android.app` fragments: `Fragment`, `FragmentManager` (`FragmentManagerImpl`),
  `FragmentTransaction`, `BackStackRecord`, `FragmentController`, `FragmentHostCallback`,
  `FragmentContainer`, `FragmentBreadCrumbs`, `FragmentState`/`FragmentManagerState` and what they
  need, replacing our stubs (`app/Fragment.java` 42 lines, `FragmentManager.java` 22,
  `FragmentTransaction.java` 20).
- Wired into our own `Activity` (932 lines; its lifecycle is native code's, `notes/decisions.md`
  "Activity lifecycle state") through a `FragmentController` the activity owns: the dispatch calls
  AOSP's `Activity` makes (`dispatchCreate`, `dispatchStart`, `dispatchResume`, ...,
  `execPendingActions`, back press popping the back stack, `onSaveInstanceState`) at the matching
  points of our lifecycle. A part that needs what we lack (loaders, `onMultiWindowModeChanged`) is
  trimmed and recorded in AOSP.md.
- Our `Fragment.requestPermissions` and `Fragment.instantiate` through the app's class loader
  (`get_atl_loaded_app().loadClass`) keep working; no process-wide statics.
- Tests in framework `lifecycle`: add, replace, back stack pop by Back, a fragment added after
  resume reaches resumed, retained instance across `recreate` if our Activity supports it, else a
  code; `--one-vm`.
Done when: as T2.

### T5b: Settings screens (`android.preference`)

Repos: dine-atl. Rows: b8ead063, a7ff094b, b87f0455, db4fe5aa (recheck).
- AOSP's `android.preference` package, all 25 files, and
  `com.android.internal.widget.PreferenceImageView`, replacing our four hand-written files.
  `PreferenceActivity` and `PreferenceFragment` are AOSP's, on :=ATL-merge-14-12-26::T5a=:'s fragments.
  `VolumePreference` and `SeekBarVolumizer` use M7d's `AudioManager`; `RingtonePreference` uses
  our `RingtoneManager`; a call either lacks stays and gets a code.
- Layouts: the 26 `preference*.xml` in `res/framework-res` unchanged; AOSP's
  `preference_list_content_single.xml` added, `framework-res.apk` and
  `com/android/internal/{R,Manifest}.java` regenerated with `-Dregenerate_framework_res=true`
  (only resource ids of `com.android.internal.R` may move; public `android.R` ids must not: diff
  `R.java`'s `android` ids before and after).
- `ListActivity.java:324`'s `onListItemClick` call (b8ead063).
- Tests in framework `controls`: a `PreferenceActivity` from XML (the classic no-headers screen)
  with checkbox, list and edit preferences: values persist to SharedPreferences, a click toggles,
  a dependency disables; a `PreferenceFragment` in an activity; an interpreter scenario that
  shows the screen on gtk.
Done when: as T2.

### T6: AccountManager

Repos: dine-atl, superproject docs. Row: bbb4d469.
- AOSP's public API (`AccountManager`, `Account` with its `CREATOR`, `AccountManagerCallback`,
  `AccountManagerFuture`, `OnAccountsUpdateListener`, `Context.ACCOUNT_SERVICE`), one manager per
  app over a store every build already has: the `system` slot's keystore (`ATLKeystore`,
  `none`/`desktop-linux`/`ios`) or another existing per-device store the task's consilium picks;
  new C only if no existing store fits, then in every backend.
- Visibility as AOSP for one device: the account's authenticator package owns it; another app
  sees it per AOSP's rules as far as our package manager answers them; `getPassword` and auth
  tokens only for the owner.
- Tests: framework system `AccountManagerTest` (add, list by type, user data, password, remove,
  listener), with `--one-vm` showing one app can't read another's password.
Done when: as T2, plus `tools/dine ios build-atl` if any C changed.

### T7: TextToSpeech

Repos: dine-atl, superproject (`docs/first-run.md`, `notes/platform-features.md`, `notes/README.md`). Row: b47453e9.
Holds the Linux build slot and, at the end, the phone.
- First: a new item 22 in `notes/platform-features.md` under the `media` slot (spec, as items 6
  and 7 are); the `platform-features` row of `notes/README.md` becomes "items `1` to `22`".
- `media` slot calls for speech, with `desktop-linux` (libspeechd; package `speech-dispatcher`),
  `ios` (AVSpeechSynthesizer) and `none` (init fails, the app's `OnInitListener` gets `ERROR`).
  A shared service posts callbacks (`onStart`, `onDone`, `onError` of
  `UtteranceProgressListener`) to the app's main looper (as `src/shared/media_service.c`); no
  global tables; `queueMode` honoured (FLUSH clears the app's queue); app end closes the app's
  connection.
- iOS: speech follows M7d's audio session policy; nothing waits on UIKit's thread.
- Java: AOSP's `TextToSpeech` public API, ATL's own implementation (as M7d's media classes).
- `desktop-linux`: `spd_open` without autospawn hangs: the connection attempt is bounded (a
  timeout or autospawn off), and a failed open answers `ERROR` to the listener within 5 s. The
  package is a build dependency of the desktop build only.
- Tests: framework `media` on headless (`media=none`): the init error reaches the listener; on
  `--gtk` (`desktop-linux`): the listener answers within 5 s, `SUCCESS` with speech-dispatcher
  installed and its daemon starting, else `ERROR` (the row records which); a native row for the
  shared service's queue (FLUSH, ADD) and callbacks against a test backend. Whether speech is
  heard (gtk through WSLg, the phone) goes on :=ATL-merge-14-12-26::T8=:'s list.
Done when: as T2, `tools/dine ios build-atl` and `ios run` green.

### T8: Whole-run checks and release build

Repos: dine-atl (expectations), superproject. Holds the Linux build slot and the phone.
1. Every suite of :=ATL-merge-14-12-26::T1=:'s baseline, Linux and phone; `--update-expectations` per
   `tests/harness/README.md` "Baselines".
2. `DINE_RELEASE=1 tools/dine ios build-atl` and `ios run` (bundle check green); then the dev
   build again.
3. `nm` of the headless `.so` and the iOS `.a`: every native this run added is defined.
4. By hand, through the orchestrator to the user: TextToSpeech heard on gtk through WSLg (if
   speech-dispatcher has no output there, recorded, not a failure) and on the phone; a settings
   screen from an app shown on gtk and the phone.
5. A regression found here is fixed here, in the area's files, with its rows rerun; one that
   needs a design change stops and goes to the orchestrator.
Done when: no regression against :=ATL-merge-14-12-26::T1=:; every number and by-hand answer in the result file.

### T9: Docs as built

Repos: superproject notes, dine-atl `doc/`.
- `notes/decisions.md` dine-atl: "Last merge" line becomes "hand-ported through upstream 2db81583
  (2026-12-14); hand ports start there"; entries for the `J__` rule, preference from AOSP,
  AccountManager's store, TextToSpeech in the `media` slot, upstream's event-propagation commits
  moot under our AOSP dispatch.
- `notes/general-todo.md`: an `ATL-n` for the generated-upcall layer (b17fe9a5, 2507a605,
  4704f93e, 37b8ed08; Owner: its own stage, planned before the next upstream sync) with a
  "planned" line at the end of `notes/steps.md`; an `ATL-n` for CookieManager's NewPipe special
  case (fb78f901; Owner :=atl-port::M9=:; recon's reason marked unverified); codes for any task's open
  items and stubs.
- The TextToSpeech item "as built" to `notes/done/platform-features.md`, under a `media` section
  it creates if M7d's T10 hasn't yet; `dine-atl/doc/AOSP.md`
  rows checked; `dine-atl/doc/Architecture.md` and `tests/README.md` where the slot or suites
  changed; `notes/steps.md` this run done, :=atl-port::M7d=: next; this plan moved to
  `notes/done/ATL-merge-14-12-26.md` (`notes/README.md` "Done work").
- Memory note `atl-port-plan.md`'s stale line about upstream's upcall branch is the main
  session's, not this task's: listed in the result file for the orchestrator's report.
Done when: every file above updated; the Unverified list reread against the result files.

## Checks for the whole run

- `tools/dine linux build atl`, then `atl-headless`; `tools/dine ios build-atl`, dev and
  `DINE_RELEASE=1`.
- No regressions against :=ATL-merge-14-12-26::T1=:: every Linux suite (+`--gtk`, `--one-vm` where they take it),
  and the phone's `test interpreter --ios`, `test apps --ios`, `test runtime --ios`, `test smoke`.
- The new tests of :=ATL-merge-14-12-26::T2=: to :=ATL-merge-14-12-26::T7=:, each with its mutation run named (catches: drawable state
  not refreshed, gtk layout gravity, nested layout, seek whence, Uri parcel, Binder dispatch,
  `ALooper_addFd` callback, fragment back stack, cross-app account reads, preference persistence,
  TTS init error and callbacks).
- `nm` checks of :=ATL-merge-14-12-26::T8=:; the release bundle check.
- :=ATL-merge-14-12-26::T8=:'s by-hand answers.

## Review focus

- AOSP copies with their tag named, AOSP.md rows and notices; code builds and runs on our ART and
  libcore.
- Per-app state: providers, accounts, speech queues; no process-wide statics; `--one-vm` rows.
- New natives in every build; slot rules for speech (no JNI in backends, every backend).
- TextToSpeech on iOS: no UIKit-thread wait, session policy, callbacks on the app's looper.
- 3af82f80: every reader of the dropped layout fields updated.
- AOSP fragments wired into our Activity: lifecycle order, back stack and Back, no statics.
- framework-res regeneration: public `android.R` ids unchanged.

## State

- Frame HEADs: dine `ed5918e`, dine-atl `527df9a4`, dine-art `85da4ad6`; `upstream/master`
  `2db81583` (fetched 2026-12-14). dine-atl and dine-art clean; the superproject has other
  sessions' staged notes (`notes/ART-merge-14-12-26.md`, `notes/GPL-purge/`,
  `notes/general-todo.md`), none of this run's.
- Plan file: `/home/liava/.claude/plans/glittery-imagining-sonnet-of-f1c8ba31-95e3-4830-9f5c-f15760925d8c.md`;
  becomes `notes/ATL-merge-14-12-26.md` in :=ATL-merge-14-12-26::T0=:.

## Unverified (the task that meets one checks it and records the answer)

- Every "where" in the triage table is from recon agents reading code; no build or test ran.
- Whether AOSP's preference layouts in `res/framework-res` inflate with our classes (:=ATL-merge-14-12-26::T5b=:);
  the R names they need are present but one layout.
- How far AOSP's fragment host calls map onto our Activity's lifecycle (:=ATL-merge-14-12-26::T5a=:).
- Whether the keystore slot can hold accounts across packages: `system_keystore_*` takes a `pkg`
  (`slots/system.h:45-55`) and lists none across packages (:=ATL-merge-14-12-26::T6=:).
- Whether MapLibre draws through 58384f7c's Vulkan path (no test app).
- Whether speech-dispatcher produces sound under WSLg (:=ATL-merge-14-12-26::T8=:).
- Whether CookieManager's NewPipe special case still keeps NewPipe off WebView on headless and iOS
  (:=ATL-merge-14-12-26::T9=: writes the ticket with that marked unverified).
- Whether 972d4e5c's GTK crash reproduces in our tree (:=ATL-merge-14-12-26::T2=:).

## Review notes

Reviewer round 1 (verdict: fix first; 3 major, 12 minor, pre-mortem): all applied.
- HAVE/SKIP rows had no owner, and a5dfe537 lost the compound-drawable part: rows assigned for a
  recheck, a5dfe537 now PORT part in :=ATL-merge-14-12-26::T2=:.
- The ART merge plan competes for the build slot, phone and baselines: asked; the user doesn't
  care about order now; :=ATL-merge-14-12-26::T1=: forbids overlap.
- Fragments undecided: asked; AOSP's stack, its own task :=ATL-merge-14-12-26::T5a=:.
- Minor: `putObject` dropped (API 30); TTS test per build and no autospawn hang; task-end gate
  made the `decisions.md:616-619` gate plus `-ios` rows; stubs get AOSP code or a code; checks
  for 3af82f80, 972d4e5c, 45a80eb4 (58384f7c unverified); upcall steps line; NewPipe asked;
  bookkeeping (done move, media section, T0 file committed by T1); generation id counter; M7d T8
  note; suites named; `@Export`; golden review and the 7-day profile from the pre-mortem.
- `preference_list_content_single` found missing in the premise check: added in
  :=ATL-merge-14-12-26::T5b=: with a framework-res regeneration (default, not asked).
