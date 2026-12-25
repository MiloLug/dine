<!-- SPDX-License-Identifier: MIT -->
# S: small parts, and what nothing uses

Most of these files are finished. A part of some is missing and is written new; the room shows it as the comment
`GAP: <name>`. Text around a gap is final: change it only where your part needs it. Two files are whole. Then a list of
members that move, and one of code that goes. Paths are under `dine-atl/`, Java ones under `src/api-impl/android/`.

Lists of names below are in alphabetical order. That is not an order to copy: choose one that a reader of the file
gains from, or AOSP's where a section says so.

## Gaps

### `app/ContextImpl.java`, `newService`

A `switch` over the name of a system service; an unknown name gives null. The cases in the order in which the newest
`SystemServiceRegistry.java` in `out/aosp` registers them; a service that it lacks goes where the newest
release that has it registers it.

| Service | Object |
|---|---|
| `ACCESSIBILITY_SERVICE` | `AccessibilityManager()` |
| `ACTIVITY_SERVICE` | `ActivityManager(this)` |
| `ALARM_SERVICE` | `AlarmManager(this)` |
| `APP_OPS_SERVICE` | `AppOpsManager()` |
| `AUDIO_SERVICE` | `AudioManager(this)` |
| `BATTERY_SERVICE` | `BatteryManager()` |
| `BLUETOOTH_SERVICE` | `BluetoothManager()` |
| `CAMERA_SERVICE` | `CameraManager()` |
| `CAPTIONING_SERVICE` | `CaptioningManager()` |
| `COLOR_DISPLAY_SERVICE` | `ColorDisplayManager()` |
| `DISPLAY_SERVICE` | `DisplayManager()` |
| `DOWNLOAD_SERVICE` | `DownloadManager()` |
| `INPUT_SERVICE` | `InputManager()` |
| `JOB_SCHEDULER_SERVICE` | `JobScheduler(this)` |
| `KEYGUARD_SERVICE` | `KeyguardManager()` |
| `LAYOUT_INFLATER_SERVICE` | `PhoneLayoutInflater(this)` |
| `MEDIA_ROUTER_SERVICE` | `MediaRouter()` |
| `NOTIFICATION_SERVICE` | `NotificationManager(this)` |
| `POWER_SERVICE` | `PowerManager()` |
| `SEARCH_SERVICE` | `SearchManager()` |
| `STATUS_BAR_SERVICE` | `StatusBarManager()` |
| `STORAGE_SERVICE` | `StorageManager()` |
| `TELEPHONY_SERVICE` | `TelephonyManager()` |
| `UI_MODE_SERVICE` | `UiModeManager(this)` |
| `USB_SERVICE` | `UsbManager()` |
| `USER_SERVICE` | `UserManager()` |
| `WALLPAPER_SERVICE` | `WallpaperManager(this)` |
| `WIFI_SERVICE` | `WifiManager()` |
| `WINDOW_SERVICE` | `WindowManagerImpl(this, null)` |

### `media/session/MediaSession.java`, the public members

AOSP's `MediaSession.java` (`media/java/android/media/session/`, any release in `out/aosp`), as a ported part under the
notice that the file has. Its order, and every public member of API 29 whose types this tree has; a hidden member only
if a file here calls it. The classes `Token`, `QueueItem`, `Callback` and the private `Dispatcher` are below the gap.

- `nativeSetCallback(Callback)` and `nativeSetState(int state, long actions, long position, long updateTime, String
  title, String subtitle, String icon)` are declared at the end of the file. Only the gtk build has them. The first
  `UnsatisfiedLinkError` of either stops all later calls; the session goes on without the host's controls.
- `setCallback`: the native gets a `Dispatcher(callback, handler)`, or null for a null callback. No handler: one of the
  calling thread's looper.
- `setPlaybackState`: the native gets the state's `state`, `actions`, `position` and `updateTime`, and as text the
  title, the subtitle and the icon URI of the queue item whose id is the state's `activeQueueItemId`; null for what is
  missing. A null state changes nothing.
- `isActive` starts false and tells what `setActive` was given; `setQueue` keeps the queue; `getSessionToken` gives the
  session's one `Token`. The other setters and `release` do nothing: say so once, not per member. A member that would
  need a type or an answer this tree has no honest one for (`getController`) stays out: name it in the result file.

Tests: native `media-mpris` (gtk), framework `media`.

### `media/AudioManager.java`, routes, call state, microphone, sound effects

AOSP's `AudioManager.java`: its order and signatures, every public member of these areas at API 29 that needs no new
type and that the file doesn't have yet. ATL knows no routes: no headset, no Bluetooth, no speakerphone, no call
(`MODE_NORMAL`), an open microphone, and `getDevices` gives an empty array. The setters and the sound effects do
nothing, a registered device callback is never called. The reads that the host could answer are ATL-335.

### `src/api-impl-jni/views/AndroidLayout.c`, `src/api-impl-jni/widgets/WrapperWidget.c`: a 0x0 allocation

Java has already laid out a view when GTK allocates its widget, so a parent of our own gives each child 0 by 0, which
means "take the size that Java gave you". That size is in `real_width` and `real_height` of the struct at hand. The code
below the gap reads the size from the function's parameters. A real allocation has at least one side above 0. The rule
is the same in both files: one helper for both is better than two copies (both include `gtk_util.h`).

### `src/api-impl-jni/widgets/android_widget_DatePicker.c`, `native_constructor`

`DatePicker.java` declares it: `jlong native_constructor(Context, AttributeSet)`. The view is a `GtkCalendar` in a
`WrapperWidget`.

- It returns the calendar as the handle (`_INTPTR`), as every widget's constructor returns the wrapper's child. Java
  holds one reference to the wrapper.
- `WrapperWidget.h` says what a wrapper needs: its child, once, and its Java object.
- `input_take_native(calendar)`: GTK's own widget handles the pointer, not the app's view.
- The calendar's name in the inspector and the tests' dumps is `DatePicker`.
- `on_date_changed` hears every change of the date: GTK's calendar signals a picked day, and the arrows of month and
  year each with a signal of their own (`GtkCalendar`'s documentation; GTK's headers are in `/usr/include/gtk-4.0`).
  Java drops a report of the date that it already has. `native_setDate` blocks the handler by its function and a NULL
  data pointer.

Tests: framework `controls` and `windows` (gtk).

### The end of a save level in a display list

In `src/backends/gfx/record/canvas.c`, `src/backends/gfx/record/record.h` and `cg_list_draw` of
`src/backends/gfx/coregraphics/draw.c`. A `gfx_canvas` without a painter keeps its ops in a list. `cg_list_draw` replays
the list, on another thread.

- Android's save levels: a restore brings back the matrix and the clips of its save, and puts down the layer that a
  `saveLayer` began. The list has the matrix in each op, so it only has to tell where the clips and the layer of a level
  end, the layer after the clips.
- A level that neither clipped nor began a layer leaves nothing in the list: most levels are such. This is code of every
  frame: each call is constant work, and a level allocates nothing beyond the stack `saved`.
- `OP_LAYER` stands before the level's ops, `OP_UNLAYER` ends it. How the list tells that a level's clips end is yours,
  and so is what `struct canvas_state` holds beside `matrix`.
- A restore without a save does nothing. A list may end with levels open, and clips made before any
  save stay open too: the end of the replay ends them all, the last first.
- CoreGraphics undoes a clip only by `CGContextRestoreGState`; one saved state may hold any number of clips. `cg_clip`,
  `cg_begin_layer` and `cg_pop` are above `cg_list_draw`. `cg_pop` with true ends the layer, then restores one state: a
  clip inside a `saveLayer` level needs a state of its own, saved after `cg_begin_layer` and restored before that.
- On a `Canvas(Bitmap)` the list stays empty: the painter hears each save, clip and restore at once, as `record.h` says.
- The dump (`ATL_TEST_HOOKS`) prints one line per op. The room's golden `tests/interpreter/goldens/draw.displaylist`
  lacks the lines that tell the end of clips: write them with `--update-goldens`; no line that it has may change
  or go. A new op kind also goes into the switch of `draw_op` and the dump's last `if`, which leaves out the matrix.

Tests: on Linux only the golden of interpreter `draw` on headless checks the list, with one clip per level and a layer
without clips. Add to its activity a level with several clips, a clip inside `saveLayer`, and nested levels. Nothing on
Linux runs `cg_list_draw`: read it twice; the integrator runs it on the phone with interpreter `draw`.

### The fields of three structs

Names and types are frozen, order and comments are yours: group the fields by what they are for.

`struct ANativeWindow` in `src/libandroid/native_window.h`. `native_window.c` has a struct that begins with this one.

| Field | Type | Meaning |
|---|---|---|
| `buffer_height`, `buffer_width` | `int` | atomic (`g_atomic_int`); what `ANativeWindow_setBuffersGeometry` asked for, 0 for the window's size |
| `egl_window` | `EGLNativeWindowType` | only with ATL_DIRECT_EGL: a `wl_egl_window`, or an X11 window |
| `height`, `width` | `int` | the size at creation |
| `refcount` | `int` | atomic; `ANativeWindow_acquire` and `_release` |
| `resize_handler` | `gulong` | the id of the widget's signal handler |
| `surface_view_widget` | `GtkWidget *` | held; the `SurfaceViewWidget` |
| `wayland_display` | `struct wl_display *` | with ATL_DIRECT_EGL on Wayland |
| `wayland_surface` | `struct wl_surface *` | the subsurface, with ATL_DIRECT_EGL on Wayland |
| `x11_display` | `Display *` | with ATL_DIRECT_EGL on X11 |

`struct _SurfaceViewWidget` in `src/api-impl-jni/widgets/android_view_SurfaceView.h`; `GtkWidget parent_instance` is
first, as GObject asks.

| Field | Type | Meaning |
|---|---|---|
| `canvas_active` | `gboolean` | under the mutex; a canvas producer may wait only while it is set |
| `canvas_mutex`, `canvas_taken` | `GMutex`, `GCond` | guard the canvas's pictures; signalled when a posted one is taken |
| `frame_callback` | `void (*)(SurfaceViewWidget *)` | called once at the next draw; whoever sets it clears it before its data goes |
| `frame_callback_data` | `gpointer` | for that callback |
| `in_flight` | `gboolean` | under the mutex; a picture is shown and not drawn yet |
| `needs_flip` | `gboolean` | the texture's first row is the bottom one |
| `offload`, `picture` | `GtkWidget *` | the widget's children |
| `posted` | `GdkPaintable *` | under the mutex; waits until the one before is drawn |
| `show_scheduled` | `gboolean` | under the mutex; an idle call is on its way |
| `texture` | `GdkTexture *` | held; the last one that `surface_view_widget_set_texture` got, NULL after a canvas picture |
| `translucent` | `gint` | atomic; the holder's format has alpha, else the surface hides what is behind it |

`struct AndroidPaint` in `src/api-impl-jni/graphics/AndroidPaint.h`.

| Field | Type | Meaning |
|---|---|---|
| `alignment` | `PangoAlignment` | |
| `blend` | `enum gfx_blend` | |
| `color` | `GdkRGBA` | straight alpha; the alpha counts for a shader and a bitmap too |
| `color_matrix`, `color_offset` | `graphene_matrix_t`, `graphene_vec4_t` | the filter as a matrix, valid only with `use_color_filter` |
| `filter` | `struct gfx_color_filter` | as set |
| `filter_bitmap`, `is_fill`, `is_stroke` | `bool`, one bit | |
| `font` | `PangoFontDescription *` | an absolute size; no family means GTK's font |
| `gsk_stroke` | `GskStroke *` | has width 1 for a hairline |
| `shader` | `struct gfx_shader *` | held; NULL for none |
| `stroke_width` | `float` | as set; 0 is a hairline |
| `use_color_filter` | `bool`, one bit | false with a filter set: no matrix gives that filter, its own color is blended with `filter.mode` |

### Shared C: two sets of names, the MeasureSpec constants, the font metrics

- `src/shared/app.h`, in `struct atl_app`: the app's activity stack, an array of `jobject` that grows, with its count
  and capacity, the top last; and the activity in front (`jobject`, NULL for none). `activity.c` fills and reads them,
  `night.c` and `src/backends/ui/gtk/agent.c` read. Choose new names for all four and change these users with them: the
  names that they have now go, in comments too. The activity in front borrows the stack's reference. No other change.
- `src/shared/startup.h`, `struct atl_paths`, for the VM's start: four `char *`. They are the directory of our native
  libraries (NULL in the embedded host) and the paths of `test_runner.jar` (NULL unless instrumenting),
  `framework-res.apk` and `api-impl.jar`. Choose new names and an order: the names that `startup.c` and
  `src/backends/host/embedded/embedded.c` have now go. Both `main.c` only pass the struct on. The fields of
  `struct atl_embedded_config` keep their names.
- `View.MeasureSpec`'s modes and mask in C: `src/backends/ui/records/ui.c` and `src/shared/windows.c` need them, and
  `src/api-impl-jni/views/AndroidLayout.h` has a third copy. One header in `src/shared/` for the three; `src/backends/ui/gtk/view.c` gets
  them through `AndroidLayout.h`. The names
  `MEASURE_SPEC_UNSPECIFIED`, `_EXACTLY`, `_AT_MOST` and `_MASK` are frozen; the values must be fit for an `int`.
- `src/backends/gfx/coregraphics/text.c`, the values of `gfx_text_font_metrics`: `struct gfx_font_metrics`
  (`src/slots/gfx.h`) in Android's px, from CoreText's ascent, descent and leading of the font, whose units are points
  (`scale()`). Above the baseline is negative. `top` equals `ascent` and `bottom` equals `descent`: text on the phone must
  not move. Only `tools/dine ios build-atl` compiles it.

Tests: native, framework and interpreter, both builds.

## Whole files

### `src/api-impl-jni/media/org.mpris.MediaPlayer2.xml`

D-Bus introspection XML for `gdbus-codegen`: what we serve of the MPRIS D-Bus Interface Specification 2.2. Its users
are `src/api-impl-jni/app/android_app_NotificationManager.c`, `media/android_media_session_MediaSession.c` and
`tests/media/mpris_test.c`. Members in the specification's order. These are
the ones that the two C files and the test need:

- `org.mpris.MediaPlayer2`: method `Raise`; properties `CanRaise` (b), `Identity` (s), `DesktopEntry` (s).
- `org.mpris.MediaPlayer2.Player`: methods `Next`, `Previous`, `Pause`, `PlayPause`, `Play`, `Seek` (in `Offset` x),
  `SetPosition` (in `TrackId` o, in `Position` x); properties `PlaybackStatus` (s), `Metadata` (a{sv}), `Position` (x),
  `CanGoNext`, `CanGoPrevious`, `CanPlay`, `CanPause`, `CanSeek`, `CanControl` (all b).

All properties are read-only. The specification says of `Position` and `CanControl` that they send no PropertiesChanged
(`org.freedesktop.DBus.Property.EmitsChangedSignal` false). Tests: native `media-mpris`, interpreter (gtk).

### `src/gstub/com/google/android/gms/maps/internal/CreatorImpl.java`

Google's maps client library loads this class by its name from the Play Services package and casts it to `IBinder`:
the interface `com.google.android.gms.maps.internal.ICreator`. ATL has no maps, so an app must start and find none.
The library reaches it through `transact` only: `queryLocalInterface` gives null. Transactions, each with a normal
reply (no exception):

| Code | Asks for | Answer |
|---|---|---|
| 3 | a map view | a null binder |
| 4 | the camera update factory | a binder of `com.google.android.gms.maps.internal.ICameraUpdateFactoryDelegate` |
| 5 | the bitmap descriptor factory | a binder of `com.google.android.gms.maps.model.internal.IBitmapDescriptorFactoryDelegate` |
| 6, 10, 12 | nothing | no value |
| 9 | the renderer's type | the int 0 |

Any other code: the reply carries an `UnsupportedOperationException` that names the code. The caller reads the reply
in the same process, from its start. A one-way call has no reply. `transact` answers true in each case.

## Orders

These members are finished and stay as they are, but their order has no reason. Move them into the order named here, each
with its comments; no other change, except where a line says so.

- `view/View.java`, the block "toolkit natives": every native beside the first method that calls it, or in groups by
  what they are for (life, size and place, background and drawing, state), whichever reads better.
- `widget/PopupMenu.java`: the menu's and the item's members in the order of AOSP's interfaces `Menu` and `MenuItem`.
- `graphics/drawable/Drawable.java`: the natives in the order of an object's life, then its content. `finalize` needs
  no write to a field of an object that is gone.
- `media/MediaCodec.java`: the natives in the order in which AOSP's `MediaCodec.java` declares the methods they serve.
- `atl/GVariantBuilderParcel.java`, `atl/GVariantIterParcel.java`: the overrides in the order of AOSP's `Parcel.java`,
  the natives in the same order.
- `atl/ATLLoadedApp.java`: the final fields, the constructor's parameters and its assignments: first what the app is,
  then what is made from it. Its callers follow.
- `src/api-impl-jni/widgets/WrapperWidget.h`: the struct's fields in groups by the file that owns them, the prototypes in
  the order of `WrapperWidget.c`.
- `WrapperWidget.c` and `android_view_SurfaceView.c`, both functions `class_init`: GObject's functions first, then the widget's in the
  order of `GtkWidgetClass` in GTK's header.

## Code that goes

Prove for each that nothing uses it (C, Java, tests, the superproject's `apps/`, `native/`, `tools/`), then delete it.
One that has a user stays, with a line in the result file.

- `view/View.java`: `getIdName`, `getAllSuperClasses`.
- `animation/PropertyValuesHolder.java`: `getProperty_name`, `setProperty_name`, and the comments that speak of them.
- `animation/ValueAnimator.java`: `mStartTimeCommitted` is written and never read. ATL's file is Android 17's, which has
  no such field; `TimeAnimator.java` is Android 10's, which writes it: take 17's.
- `src/api-impl-jni/widgets/marshal.list` and what `meson.build` makes from it: no source includes the result.
- `src/backends/ui/gtk/view.c`: the disconnect of the handlers with the data "atl-edit" when a view is freed.
  `edit.c`'s handlers already return when their view is gone. The data itself stays: `input.c` and `edit.c` read it. A
  comment of `edit.c` speaks of the disconnect. Run framework `--gtk` (`text`, `input`) with it.
- Copies of constants whose class has them now, with their comments: `media/RingtoneManager.java` (Settings'
  `DEFAULT_ALARM_ALERT_URI`), `preference/SeekBarVolumizer.java` (Settings' `VOLUME_SETTINGS`; its `ZEN_MODE_` copies stay),
  `provider/ContactsContract.java` (two of Intent's flags), `atl/ATLPickedFiles.java` ("mime_type", in
  `DocumentsContract`), `content/Context.java` (Intent's `FLAG_GRANT_PREFIX_URI_PERMISSION`), `view/View.java`
  (`Resources.ID_NULL`, `InputDevice.SOURCE_MOUSE`).
- `content/res/TypedArray.java` has a private copy of `ActivityInfo.activityInfoConfigNativeToJava`. The two disagree
  on the bits of MCC and MNC. `ActivityInfo` is as every AOSP release has it, and AOSP's `TypedArray` calls it: the copy
  goes, though `getChangingConfigurations` then gives the two bits the other way round.
- `preference/Preference.java`: `BaseSavedState` repeats what `view/AbsSavedState.java` does. Make both as AOSP's, and
  `View.BaseSavedState` with them.

Comments and rows that these make stale: the headers of `Preference.java` and `SeekBarVolumizer.java`, a comment in
`AbsSavedState.java`, rows of `doc/AOSP.md` (yours go to the result file).

A behaviour that changes with one of these gets a test in the suite that owns the area.
