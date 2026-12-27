<!-- SPDX-License-Identifier: MIT -->
# System navigation gestures: Back, Home, running apps

The spec for Android's system navigation in Dine: edge swipes that send Back, Home and open the
running apps list for the Android app in front, the gesture areas apps see through `WindowInsets`,
and the exclusion rects apps use to opt parts of an edge out. Slots, milestones and test layout are
in `notes/atl-port.md`; tool commands and gotchas are in `README.md` and `CLAUDE.md`.

System navigation is system UI, so the host owns it. Dine recognizes the gestures and owns their
settings. ATL shared code owns the Android semantics (Back, task to back and front, insets,
exclusion) and reports state changes to the host. Linux tests drive the same shared entry points
through the cli host.

## Status (2026-11-30)

Back and Home are implemented with :=atl-port::M2=:, insets, exclusion and immersive mode by :=atl-port::M6b3c=:
(`notes/done/atl-port.md`); the running apps list is an orange
"under construction" sheet with a "back to app" button. Linux `test interpreter -f nav`, iOS
`test interpreter --ios -f '^nav:'` and `test smoke gestures` pass.

**Built:** stage 1 without insets and exclusion: `loop_main_post` returning bool, task state,
`nav.h` (`atl_nav_back`, `atl_nav_home`, `atl_nav_front`), `host.h` in the three hosts, the Java
Back and `moveTaskToBack`, cli `-c` (`back`, `minimize`, `restore`), the nav APK (lifecycle only) and
its headless checks (Linux steps 3 to 7). Stage 2 without settings, insets and process management: the
listener (`task_moved`, `ended`), artbridge, `AppContainerController`, the edge recognizers with
the default bindings, the launcher's `NavigationStack(path:)`, the placeholder list, the
accessibility actions, agent `ui action`, the phone's rows `nav:main-ios`, `demo:main-ios` ending
with Home and `looper:main-ios` waiting for the exit dismissal.
Dialogs follow the task: the app's window registry shows a dialog only while its task is in front
and its activity is shown, so it hides on back and shows again on front; one shown in the back
waits for the front, and backend results count only while it is drawn. The nav APK's A shows a list on its third
`onStop`; the interpreter suite's `nav:main` and `nav:main-ios` check it across front, Home and front.

**Insets and exclusion: built 2026-10-21** ([Insets and exclusion](#insets-and-exclusion), as
amended there): the window stays full height with no padding; apps get the side strips and the
home indicator as insets and decide. Linux `test interpreter -f nav` checks the insets on every show and
the exclusion spans; `framework` has `WindowInsetsTest`; iOS `nav:main-ios` checks B's insets and its
exclusion span. :=atl-port::M6b3b=: and :=atl-port::M6b3c=: added the status-bar insets for a window that covers the whole
screen and the insets and exclusion of Dialog and WindowManager roots. Left:
:=bug-tracker::ATL-3=:, and the check on the phone that the recognizer ignores an excluded
span (:=general-todo::DINE-7=:; the classifier is tested off the device by
`tests/launcher/`, `nav:main-ios` checks the count line).

**Left to do:** stages in `notes/atl-port.md`: settings (:=atl-port::M8c=:: the `navigation` UserDefaults
store, the observable `NavigationSettings`, today a constant value with the defaults in
`apps/Dine/Sources/Dine/EdgeGesture.swift`, agent `ui defaults`, `nav:main-ios`'s
`defaults` steps through a verb the ios target lacks today), the running apps list and the run states on the launcher's tiles (:=atl-port::M8a=:; several apps:
:=multi-app::MA8=:), and [Immersive mode](#immersive-mode)'s Dine-wide setting
(:=atl-port::M8c=:; the mode itself was built in :=atl-port::M6b3c=:). The by-hand default
bindings fire their actions; the other phone checks are :=general-todo::DINE-7=: and :=atl-port::M8c=:'s
settings steps. Open elsewhere: :=bug-tracker::DINE-1=: (Dialogs and Home),
:=general-todo::DINE-9=: (the AtlView run states).

**Corrections from building it:**
- The container's escape is on its view (`EscapeView`), not on the view controller: escape and
  the agent's `action` climb accessibility containers, which skip view controllers.
- UIKit controls and `UIAlertController` actions decline `accessibilityActivate` (VoiceOver
  touches them). `dbg ui activate` falls back to a control's tap events, then to running the
  topmost alert's action with that title.
- The host slot's functions are linked into ATL (`src/backends/host/{gtk,cli}/host.c`, the
  embedded host's `embedded.c`): the headless `.so` links with `--no-undefined`, so the cli
  executable can't provide them.
- An activity's `stopped` flag (Java field set by `activity.c`) gives `onRestart` to every activity
  focused after `onStop`, also one uncovered by a finish, as on Android.
- The listener's callbacks are `struct atl_embedded_listener`'s (`src/shared/nav.h`; [Interfaces](#interfaces)).
  `atl_embedded.h` includes `nav.h`, installed next to it.
- Verified on the phone: the agent's walk reaches the presented container, and the custom action
  on the launcher's hosting view works.
- Recognition: the pan's own start threshold (about 10 pt of total movement) is the decision
  distance. A second 10 pt check along one axis failed most diagonal swipes. Scroll views wait for
  a pan from a strip to fail. Each swipe logs `nav: swipe <edge> <axis> commits|cancels: <pt>,
  <pt/s>`. By hand on the phone (2026-10-20): the default strip and commit values feel right.

## Behaviour

| Gesture | Default action |
|---|---|
| from the right edge, inward | Back |
| from the left edge, inward | running apps list |
| from the left edge, downward along it | Home |
| from the right edge, downward | none |

Every binding is a setting (see [Settings](#settings)).

- **Edges** are the physical left and right of the screen; Dine is portrait-only. Each strip spans
  only the safe-area vertical range, clear of Notification Center, Control Center and the home
  indicator.
- **Recognition:** a touch starts a gesture when it goes down inside an edge strip (default 20 pt
  wide) and outside that edge's exclusion spans. After 10 pt of movement the dominant axis picks the
  binding: inward or down. An unbound binding or any other direction fails the gesture and the
  touch stays with the content.
- **Commit:** on release, when the travel along the axis reaches the commit distance (48 pt inward,
  96 pt down) or the velocity along it reaches 600 pt/s. Otherwise the gesture cancels. The longer
  down distance guards against an accidental Home while scrolling near the left edge.
- **Feedback:** an indicator for the action follows the finger, so a cancel is visible.
- **Where:** the app container takes every binding. The launcher root takes only the bindings whose
  action is the running apps list, since Back and Home have no target there. Dine's pushed dev
  screens (hello++, probe, art, atl) keep iOS's own left-edge pop, and the launcher's recognizer is
  off while one of them is pushed.

### Actions

- **Back** is the BACK key, down and up, through the key chain: a shown dialog cancels, else the
  focused views and the current activity, whose `onKeyUp` calls `onBackPressed()`. androidx's
  `ComponentActivity` overrides it and forwards to its `OnBackPressedDispatcher`, so app callbacks
  see it. The default `Activity.onBackPressed` follows Android 12+: the task root moves to the back
  instead of finishing.

  ```java
  public void onBackPressed() {
      if (!isTaskRoot() || !moveTaskToBack(false))
          finish();
  }
  ```

  On iOS the host accepts the move, so Back on the root activity is Home
  (:=general-todo::DINE-16=: will tell them apart: Back leaves the launcher as it was). On
  gtk the host refuses it and the activity finishes, which keeps the desktop behaviour. Back while
  the task is in the back does nothing.
- **Home:** Dine starts the app container's dismissal and tells ATL, which runs `onPause` and
  `onStop`; when the dismissal has ended it pops the launcher to its root, unanimated (so a pushed
  screen shows during the slide). UIKit drops a navigation change made during the dismissal of a
  container with an alert over it ("the navigation stack will not be updated", iOS 27), and the
  empty path would then claim a root that doesn't show. Home never waits for the Android main
  thread, so a hung app can't trap the user. A Home before the app runs holds for its start.
  Wanted (:=general-todo::DINE-16=:): the launcher resets when the Home gesture begins.
- **Running apps list:** a Dine screen over the launcher, newest first, one entry per running app
  labelled with its name. Opening it from an app moves the app to the back. Tapping an entry brings
  that app to the front and presents its container. Dismissing the running apps list returns to the
  app that was in front, else to the launcher. It has no close action: an app starts once per Dine
  process (until :=multi-app::MA4=: drops apps), so a closed app couldn't start again. With several apps
  (:=multi-app::MA8=:) the list has one entry per task with its app's state (running, frozen, dropped,
  crashed) and a close action.
- **Runs:** ATL runs several apps in Dine's one VM. While an app runs, its AtlView button brings it
  to the front; another button starts its own app. A package that ran and ended can't start again
  in this process (:=general-todo::DINE-9=:).
- **App exit:** when an app's last activity finishes, the app ends and the others run on. Dine
  removes it from the running apps list and dismisses its container if it is in front, leaving the
  screen below it.

## Settings

Changes apply while Dine runs. A settings screen (:=general-todo::DINE-8=:) binds to the
same model.

- **Store:** UserDefaults key `navigation`, a String holding JSON. A missing key, field or map
  entry takes its default; a value that fails to decode means all defaults and logs
  `nav: settings invalid <error>`. The full default value:

  ```json
  {
    "bindings": {"left.inward": "appsList", "left.down": "home",
                 "right.inward": "back", "right.down": "none"},
    "stripWidth": {"left": 20, "right": 20},
    "commitDistance": {"inward": 48, "down": 96}
  }
  ```

  Actions: `back`, `home`, `appsList`, `none`. Widths and distances are pt. Planned with
  immersive mode: `"homeIndicatorAutoHidden": "app"` (follow the app's flags) or `"always"`.
- **Model:** one `@MainActor` observable `NavigationSettings`, owned by `DineMain`. It reads the
  key, writes through it, and reloads on `UserDefaults.didChangeNotification`, so a write from the
  UI agent's `defaults` (:=atl-port::M8c=: adds that verb to uidrive's protocol) shows up like a write from a
  settings screen.
- **Use:** recognizers read the model at touch-down, so a change applies to the next touch without
  rebuilding anything. Every change recomputes the gesture insets and sends them to ATL.

## Insets and exclusion

### Host to ATL

`void atl_nav_set_insets(struct atl_app *app, const struct atl_window_insets *insets)` (`nav.h`)
takes `float` dp for five edge sets (`struct atl_edges`): system gestures, mandatory system
gestures, navigation bars, status bars and the IME. The navigation bars are also the system window insets apps read
before API 30, the only ones that reach androidx at ATL's level. It works from any thread and also
before the app starts: shared C (`src/shared/insets.c`) stores the values in the app's record under
a mutex and, while the app runs, posts a dispatch to its shown activity; every show dispatches the
stored values (`Window.dispatchInsets`, from `activity_focus`).
The decor doesn't fit system windows: only views with `fitsSystemWindows` pad (AppCompat's subdecor
does), as on Android with edge-to-edge.

Dine sends (`Navigator.sendInsets`, before the start and on the container's safe-area change):

| Edge | System gestures | Mandatory | Navigation bars |
|---|---|---|---|
| left, right | the strip width when the edge has a binding, else 0 | 0: apps may exclude parts of both side edges | 0 |
| top | 0: the window starts below the status bar | 0 | 0 |
| bottom | the safe area's bottom (the home indicator) | same | same |

Status bars: the safe area's top while the window runs under the status bar (`cover_top`), else 0.
IME: the keyboard's end frame's overlap with the window, sent to the app in front and zeroed when
the keyboard hides or the app leaves the front (`UIKeyboardWillChangeFrameNotification`).
Dine treats 1 pt as 1 dp. The ATL window on iOS runs from below the status bar to the screen's
bottom at density 160 × screen scale (1 dp = 1 pt): its side and bottom edges are the screen's, its
top is the safe area's, or the screen's while the shown activity runs under the status bar; Dine
then sends the new size (`atl_nav_set_window_size`) and the status-bar inset.

### Java

- `WindowInsets` stores insets per type (the Builder's `setInsets`); the system window insets are
  the status, navigation and caption bars', as AOSP 11 maps them (`replaceSystemWindowInsets`).
  It has the API 29 gesture getters, `getInsetsIgnoringVisibility` and the consume calls; stable
  insets are the bars' maximum, which a hidden bar keeps.
- View and ViewGroup: `dispatchApplyWindowInsets` with the dispatch before API 30 (ATL's level):
  the children get the insets until one consumes all. `onApplyWindowInsets` pads through
  `fitSystemWindows` only with `fitsSystemWindows` (default false, the XML attribute, the setter).
  `requestApplyInsets` posts the window's dispatch; `getRootWindowInsets` is the window's last
  insets while attached.
- `Window.dispatchInsets` reads the stored insets in px (`get_insets`), dispatches them to the decor
  and requests layout.

### Exclusion rects

- Add `View.setSystemGestureExclusionRects(List<Rect>)` and `getSystemGestureExclusionRects()`.
  The view keeps a copy in its own coordinates.
- The Window tracks its attached views that have rects and recomputes their window-space rects
  (`getLocationInWindow`, a parent walk) at the end of the root's `View.layoutInternal`, at a scroll
  and when a view's rects change. It sends a changed list to shared C as px (`set_exclusion_rects`), and every
  show sends it with the frame. The shown activity's rects count, and so do those of the visible Dialog and
  WindowManager windows, moved by their frame's origin (`windows_exclusion_rects`).
- Shared C keeps the last rects and rebuilds the spans when they change and after every
  `atl_nav_set_insets`. Per side edge, the strip is the window rect from the edge to its side
  system gesture inset, between the top and bottom system gesture insets. Shared C intersects the
  rects with the strip, merges their vertical extents, keeps the bottom-most 200 dp per edge (AOSP
  10's `MIN_GESTURE_EXCLUSION_LIMIT_DP`, granted from the bottom up, verified), converts to dp, and
  calls `host_gesture_exclusion_changed` when the spans differ from the last ones sent.
- Dine keeps the spans on the main queue; the container's recognizer ignores a touch in an
  excluded span of its edge (pt from the app window's top: the safe area's, or the screen's while
  the window runs under the status bar, `cover_top`).

### Reach

androidx reads gesture insets and sets exclusion rects only at SDK 29 and above; ATL's `SDK_INT`
is its fixed level (`ro.build.version.sdk` in `SystemProperties.java`), 29 since :=atl-port::M6b1=:. At 33 or
more androidx calls `getOnBackInvokedDispatcher`, which ATL lacks
(:=general-todo::ATL-43=:).

### Immersive mode

Built in :=atl-port::M6b3c=:; the Dine-wide setting is :=atl-port::M8c=:'s. The shown windows' flags reach Dine in
`struct ui_frame` (`ATLSurface atlFrameChanged:`): the immersive flags map to
`preferredScreenEdgesDeferringSystemGestures` (`.bottom` with the navigation bar hidden, `.top` with
the status bar hidden: a first swipe there only reveals), and `SYSTEM_UI_FLAG_HIDE_NAVIGATION`
without them to the container's `prefersHomeIndicatorAutoHidden`. On iOS 27 a hidden indicator lets
the first swipe through a deferred bottom edge, and the deferral alone keeps the indicator away
until a swipe (both seen on the phone, 2026-11-08, with the auto-hide turned off by the debugger;
the swipe on the built rule and the top edge are :=general-todo::DINE-7=:). `InsetsController`'s `hide`, `show` and
`setSystemBarsBehavior` map onto the same flags. A hidden bar's visible inset is 0, its maximum kept
(`getInsetsIgnoringVisibility`).

`cover_top`, from the shown activity's window: a layout-fullscreen window
(`SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN`, `FLAG_LAYOUT_NO_LIMITS`, `setDecorFitsSystemWindows(false)`)
unless its cutout mode is `NEVER`, or a fullscreen one whose cutout mode is `SHORT_EDGES` or `ALWAYS`
(the user: "Extend under the notch"). Dine then pins the window to the screen's top. Fullscreen
alone (`FLAG_FULLSCREEN`) hides the status bar and keeps the window below the notch, Android's
default cutout mode. Apps get no cutout shape yet (:=general-todo::ATL-69=:).

A Dine setting forces `prefersHomeIndicatorAutoHidden` on for every app, so the indicator doesn't
cover apps on iPhones that keep it shown (newer iOS hides it by default); it lives in the
[settings](#settings) store, next to the bindings.

## Interfaces

### Task state

Shared C keeps `task_front`, true at start. It gates `activity_focus` and `activity_unfocus`.

- While the task is in the back, an activity that is started runs `onCreate` and `onPostCreate`,
  joins the stack and the window, and gets `onStart` only when the task comes to the front. An
  activity uncovered by a finish is not focused until then either.
- A second unfocus sends no second `onStop`.
- Coming to the front calls `onRestart` before `onStart`, only for an activity that got `onStop`.

### Shared entry points: `src/shared/nav.h`

`nav.h` includes no JNI header. Meson installs it as `atl/nav.h` next to `atl_embedded.h`; the
`CArtBridge` module map lists it (`header "../../../../out/ios/include/atl/nav.h"`), so Swift calls
`atl_nav_*` directly with no artbridge wrappers.

Each takes the app's handle, `struct atl_app *` (the embedder makes it with `dine_atl_app_new`
before the start; the cli and gtk hosts keep the one they run).

| Function | Effect |
|---|---|
| `bool atl_nav_back(struct atl_app *)` | posts Back: the BACK key through the key chain (a shown dialog, the focused views, the current activity); no-op while in the back |
| `void atl_nav_home(struct atl_app *)` | posts task to back; no-op while in the back; before the start it is stored and the app starts in the back |
| `void atl_nav_front(struct atl_app *)` | posts task to front; no-op while in the front; before the start it is stored, undoing a Home |
| `void atl_nav_set_insets(struct atl_app *, ...)` | stores insets, posts their dispatch ([Host to ATL](#host-to-atl)) |
| `void atl_nav_set_window_size(struct atl_app *, float w, float h)` | stores the window's size in dp, posts a dispatch that lays the windows out again |
| `void atl_nav_set_night(struct atl_app *, int night)` | stores the night mode (`Configuration.UI_MODE_NIGHT_*`), posts the app's configuration change |

The `bool` functions work from any thread and return false when the app isn't running or the post
failed. `atl_nav_back` replaces `current_activity_back_pressed`. The gtk header button calls it;
`back_has_target` stays only to set the button's sensitivity.

`nav.h` also defines the types the host sees:

```c
struct atl_edges { float left, top, right, bottom; };                   /* dp */
struct atl_window_insets {
	struct atl_edges system_gestures, mandatory_gestures, navigation_bars, status_bars, ime;
};
struct atl_span { float top, bottom; };                                 /* dp, window */
#define ATL_EXCLUSION_SPANS_MAX 16
struct atl_gesture_exclusion {
	int left_count, right_count;
	struct atl_span left[ATL_EXCLUSION_SPANS_MAX], right[ATL_EXCLUSION_SPANS_MAX];
};
```

`loop_main_post` returns `bool`: false for an app whose loop doesn't exist yet (a NULL loop, before
its start) in every backend, and false after `loop_main_quit` in poll and cfrunloop. glib has no
`loop_main_run`/`loop_main_quit`: the gtk host runs GApplication and the process exits with it.
The nav calls check `app->running` (set by `atl_app_create`, cleared at the app's end) and then
`loop_main_post`; artbridge keeps no guard of its own.

### Host slot: `src/slots/host.h`

The first host slot functions. Called on the app's Android main thread, each with the app's
handle as its first argument; every host implements them.

| Function | gtk (`src/backends/host/gtk/`) | cli | embedded |
|---|---|---|---|
| `bool host_task_to_back(app)` | false | true | true |
| `void host_task_moved(app, bool front, bool by_host)` | no-op | prints `host: task back app` (or `front`, `host`) | listener `task_moved` |
| `void host_gesture_exclusion_changed(app, const struct atl_gesture_exclusion *)` | no-op | prints `host: exclusion left <spans> right <spans>` | listener `exclusion_changed` |

cli prints spans as `top-bottom` pairs separated by commas, `-` for none, rounded to whole dp.

`Activity.moveTaskToBack(boolean nonRoot)` becomes public. It returns false when `nonRoot` is false
and the activity isn't the task root, as in AOSP. Otherwise it asks `host_task_to_back()` and, on
true, moves the task to the back.

### Events

- `task_moved(front, by_host)` fires on every change of `task_front`. `by_host` is true when an
  `atl_nav_home` or `atl_nav_front` call caused it, false for the app's own `moveTaskToBack`
  (including Back on the root). The first start fires nothing.
- Dine updates its UI at once for its own actions, so it ignores events with `by_host` true; a late
  echo of a Home can't dismiss a container the user has since brought back. An event with `by_host`
  false and `front` false is handled like Home: dismiss the container, pop the launcher to its root.
- An app's end fires `ending`, after which its window can go, `failed` for one that failed, and `ended` with
  the exit status. An app whose VM couldn't start gets them too.
- Dine presents the container when `dine_atl_run` starts the app.

### Embedded host and artbridge

```c
struct atl_embedded_listener {
	void *context;
	void (*task_moved)(void *context, struct atl_app *app, bool front, bool by_host);
	void (*started)(void *context, struct atl_app *app);
	void (*ending)(void *context, struct atl_app *app);
	void (*failed)(void *context, struct atl_app *app, const struct atl_failure *failure, const char *report);
	void (*ended)(void *context, struct atl_app *app, const struct atl_failure *failure, const char *report, int status);
	void (*keep_screen_on)(void *context, struct atl_app *app, bool on);
	void (*exclusion_changed)(void *context, struct atl_app *app, const struct atl_gesture_exclusion *exclusion);
};
```

- Defined in `nav.h`. `atl_embedded_config` gets `const struct atl_embedded_listener *listener` and
  the app's handle; `dine_atl_run` takes both and passes them through.
- The callbacks run on the app's main thread, those of its end on any. Swift copies the arguments and continues with
  `DispatchQueue.main.async`, never `sync`. The exclusion spans live on the main queue and the
  recognizer reads them there, so the UIKit thread never calls into Java.

## Dine

- **`AppContainerController`:** UIKit, full screen, presented outside the launcher's
  `NavigationStack`, so no pop gesture competes with the left edge. It holds ATL's window (:=atl-port::M3=:), with
  the shown activity's frame color (`ATLSurface`) behind the status bar.
- **Recognizers:** `UIPanGestureRecognizer` with a delegate that checks the start point, since
  `UIScreenEdgePanGestureRecognizer` has no adjustable width. `cancelsTouchesInView` is on; the
  uikit backend maps `touchesCancelled` to `ACTION_CANCEL`. The classifier is a pure function
  of start point, translation, velocity, settings and exclusion spans, returning an action or none.
- **Launcher root:** popping to the root needs `NavigationStack(path:)` with value-based links in
  place of today's destination links. The launcher's recognizer and its custom action sit on the
  root view of the window's `UIHostingController`, enabled only while the path is empty and no
  container or running apps list is presented.
- **Accessibility:** edge swipes don't work under VoiceOver, and `dbg ui back` and `action` drive
  the UI through accessibility.
  - The container's `accessibilityPerformEscape` is Back, so VoiceOver's escape gesture and
    `dbg ui back` inside an app send Android Back.
  - `accessibilityCustomActions`: "Back", "Home" and "Recent apps" on the container, "Recent apps"
    on the launcher's hosting root view.
- **`RunningApps`:** an observable list fed by the listener; the running apps list screen and
  AtlView read it.
- **Log lines** (os_log, category `art`), which the interpreter suite's ios rows wait on (no check
  waits on `nav: launcher root`):
  - `nav: container shown <app>`
  - `nav: container dismissed <reason>`, with reason `home`, `back`, `list` or `exit`, once UIKit's
    dismissal has ended
  - `nav: launcher root`

## Tests

### Test APK

`dine-atl/tests/interpreter/apks/nav/`, built with `tests/harness/apk.py`: package `dev.dine.nav`, minSdk
29; its manifest lists the activities, among them `MainActivity` (A), `SecondActivity` (B),
`ImmersiveActivity` (I, whose "windowed" button leaves `cover_top`), `ResultActivity` (R) and
`AnswerActivity` (S). A starts B once, guarded by a static flag, from its first `onResume`.
All log their lifecycle and register an `OnApplyWindowInsetsListener` that logs `nav: <name> insets
<gesture l t r b> <mandatory l t r b> <navigation bars l t r b>`, values in whole px. B sets two
overlapping exclusion rects at its right edge, 30 px wide, y 200-300 and 250-540, which make one
span. A tap on R's "ask" starts S
for a result; a tap on S's "answer" sets it and finishes, and R logs `nav: R result <request>
<code> <answer>`.

### Linux

- **cli host option `-c`:** a reader thread takes commands on stdin for the app it runs and calls
  `atl_nav_*`: `back`,
  `minimize`, `restore`, `insets` with 12 or 20 dp (system gestures, mandatory gestures, navigation bars,
  then status bars and the IME, each left top right bottom), `size W H` (dp) and `night 0|1`; :=atl-port::M4a=:'s
  `touch` and `key` lines go to the headless backend. The loop
  slot has no fd watch, hence the thread. It is opt-in, so runs without it that inherit a
  terminal's stdin are unaffected.
- **The interpreter suite's `nav` scenarios** (`dine-atl/tests/interpreter/nav.py`) drive the APK through `-c` and check in order. A
  command that must do nothing is checked by the next command's lines arriving with nothing between.
  1. B shown: `nav: B insets 0 0 0 0 0 0 0 0 0 0 0 0` (Linux sets no insets at start)
  2. `insets 20 10 20 10 0 10 0 10 0 0 0 10`: `nav: B insets 20 10 20 10 0 10 0 10 0 0 0 10` and
     `host: exclusion left - right 330-530`: B's rects merged, cut at the bottom strip (530) and
     to the bottom-most 200 dp
  3. `back`: B finishes, A resumes and logs its insets line
  4. `back` on A: `host: task back app`, A's `onPause` and `onStop`
  5. `back` (nothing), then `restore`: `host: task front host`, A's `onRestart`, `onStart`, `onResume`
  6. `restore` (nothing), then `minimize`: `host: task back host`, A's `onPause` and `onStop`
  7. `minimize` and `restore` with A's list shown in the back, then `back`: the list cancels and closes
  8. `insets` with a status bar and an IME edge: A's edges line; `size 200 300`: A's size line
  9. a second run with `ImmersiveActivity` (I): its frame line's flags, the flags its views hear,
     its navigation-bar inset 0 while hidden, the status inset, a size that grows it
  10. a third run with A and B at `-d 480`: the same `insets` reach B as px (`60 30 60 30 …`), its
      span comes back in dp (`67-170`), `size 200 100`: `nav: B size 600x300`
  11. a fourth run with R: `tap ask` starts S, `tap answer`: `nav: R result 7 -1 yes` once before
      R's `onResume`, then S's `onDestroy`
  12. each run ends with a `dump` ATL must answer, then the kill
- Register `nav` in `tools/py/dine/linux.py` next to gd, demo and looper. The demo golden doesn't
  change.

### iOS

- **UI agent:**
  - `action "Name"`: walks like `back` (content last, climbing `accessibilityContainer` and
    `nextResponder`) and runs the first custom action with that name.
  - `defaults <key> <json>`, a verb uidrive's protocol doesn't have yet (:=atl-port::M8c=: adds it): on the main
    queue, stores the JSON text as the key's String value; `null` removes the key.
  - Both set `gBefore`/`gResult` like `activate` and `back`, so `settle` works.
  - Register them in `tools/py/dine/dbg/server.py` and the `cli.py` choices as
    `tools/dine dbg ui action <name>` and `tools/dine dbg ui defaults <key> <json>`. Smoke `Step`
    gets `action=` and `defaults=` fields.
- **APK:** `ios run` builds `nav.apk` (`tools/libexec/build-ios-dev.sh`) and dev builds bundle it
  in `dev/`; AtlView's tiles are "nav" (`dev/dine/nav/MainActivity`) and "nav immersive".
- **ios rows:** `nav:main-ios` (Back, Home, the apps list over the launcher and from the app, A's
  held list) and `nav:immersive-ios` (the window under the status bar and back below it in its
  second container), in `dine-atl/tests/interpreter/nav.py`
  (`tools/dine test interpreter --ios -f '^nav:'`). They open the apps list through Dine's dev
  control, not the launcher's action.
  :=atl-port::M8c=: adds the `defaults navigation` steps, with a `defaults` verb on the ios target: strips of
  30 pt reach the app as insets, and clearing the key brings 20 back.
- **The smoke:** `tools/dine test smoke launcher` and `gestures` (`tools/py/dine/smoke.py`) make
  the swipes as real touches at the iPhone 13's points, reach the nav APK from its atl tile and the
  apps list as a person does, run the VoiceOver actions, and check the launcher after Home, Back on
  the task root and an app's exit.
- **The classifier:** `tests/launcher/edge_gesture_test.swift`, built and run on Linux by
  `tools/dine test unit`.

### By hand on the phone

`tools/dine test smoke` makes each default binding's swipe, short swipes that cancel, a swipe over
the nav APK's excluded span and the apps list's swipe-down (its `launcher` and `gestures`
scenarios). These stay by hand:

- a vertical scroll in the middle of the screen never fires Home
- a swipe starting in the top-left corner opens Notification Center, not Home
- after `tools/dine dbg ui defaults navigation '{"bindings":{"left.inward":"none"}}'`, a left-edge
  inward swipe does nothing; `defaults navigation null` restores it

## Stages

1. **dine-atl on Linux:** `loop_main_post` returning bool, task state, `nav.h`, `host.h` in the
   three hosts, the Java back, insets and exclusion work, cli `-c`, the nav APK and
   its headless checks. Read upstream's edits to those files first and port the wanted ones by hand:
   the Java edits land in upstream files (`View.java`, `ViewGroup.java`, `WindowInsets.java`,
   `Activity.java`).
   Done when `tools/dine linux build`, `tools/dine test apps --gtk -f '^gd$'`, `tools/dine test
   interpreter`, `tools/dine test runtime` and `tools/dine ios build-atl` pass.
2. **iOS:** the embedded listener, artbridge, the container, settings, recognizers, the running apps
   list, the agent commands and the smoke changes.
   Done when `tools/dine test smoke` and `tools/dine test interpreter --ios -f '^nav:'` pass.
3. **By hand:** the checklist above on the phone.
4. **Docs:** `CLAUDE.md` (`dbg ui action|defaults`, the nav checks, the smoke
   lists), `tests/README.md`, and `notes/atl-port.md` where it says the host exports no slot
   functions; `notes/decisions.md` for the upstream files touched.

## Out of scope

- `OnBackInvokedDispatcher` and predictive back.
- Real window size and density on iOS (:=atl-port::M3=:).
- Closing apps from the running apps list (:=multi-app::MA8=:).

## Risks

- :=bug-tracker::DINE-2=:: a vertical scroll near the left edge can fire Home.
- :=bug-tracker::DINE-3=:: edge pans against Android-hosted `UIScrollView`s, unchecked by
  hand.

## Unverified

- :=bug-tracker::ATL-5=:: whether gtk keeps every view's left and top current after the
  root's layout.
- On the phone: :=general-todo::DINE-7=:. (The agent's up-walk reaching the container and
  the hosting view's custom action: verified, see Status.)
