<!-- SPDX-License-Identifier: MIT -->
# W: parts of files

Most of these files are ours and stay. A part of each is missing and is written new. The room shows a gap as the
comment `GAP: <name>`; the section of that name below says what belongs there. Text around a gap is final: change it
only where your part needs it. Paths are under `dine-atl/`.

Whole files to write: `src/shared/keys.h`, `src/backends/shell/desktop-linux/share.c`,
`src/api-impl-jni/graphics/android_atl_ATLCanvas.c`.

A bare declaration right under a gap is only there for the text after it: replace it. Helpers, structs and order
inside a gap are yours to choose. Seams are the declarations in `src/slots/`, `src/shared/upcall.h` and the callers.

## `src/shared/region.h`, `region.c`

`android.graphics.Region` for every build. Callers: `android_graphics_Region.c`. `region_op`'s body is there.

- **AOSP.** `Region.java` (`Region.Op` has the values of the operations), Skia's `SkRegion::setRect`, `op` and
  `setPath`.
- `enum region_op`: the six operations, `REGION_` plus the name in `Region.Op`, with its values. No comment is needed.
- Doc comments of `region_set_rect`, `region_op` and `region_set_path`: write them for the contracts here.
- `region_set_rect`: the region becomes the rectangle; one without area gives the empty region. `append_band` adds a
  band.
- `region_op`: the result region may be one of the operands.
- `region_set_path`: the region becomes the pixels of `clip` whose centre is inside the path. The fill rule is
  even-odd or winding; an inverse fill takes the outside. `clip` may be NULL: `Path.op` sends none, and
  `RegionTest#testSetPathWithoutClip` fixes the result: a plain fill is not limited, an inverse one gives the empty
  region.
  - The destination may be the clip.
  - A path may reach far outside an `int`'s range, or hold infinities and NaN: no undefined cast. What lies inside the
    clip still counts.
  - The work must be in proportion to the part of the path that the clip can show, not to the path's extent. A tall
    path with many edges must not cost rows times edges; the static functions above the gap do cost that.
  - `path.h` reads a path. The static functions above the gap are free to use or change.
- **Tests.** framework `graphics` (Region).

## `src/backends/device/desktop-linux/sensors.c`

The accelerometer of a Linux host through the kernel's Industrial I/O sysfs. Gaps: finding the device, reading a
sample, `MIN_PERIOD_US`.

- **The kernel's ABI** (`Documentation/ABI/testing/sysfs-bus-iio`; the room can't open it). Per device under
  `/sys/bus/iio/devices`: `in_accel_{x,y,z}_raw`, integers; `in_accel_offset` or, per axis, `in_accel_{x,y,z}_offset`,
  optional, added to the raw value first; `in_accel_scale`: "Units after application of scale and offset are m/s^2";
  the mount matrix, optional, in `in_accel_mount_matrix`, `in_mount_matrix` or `mount_matrix`, as `0, 1, 0; 1, 0, 0;
  0, 0, -1`.
- **Which device.** One that has the three channels and the scale; without a matrix its axes are the screen's. The
  choice doesn't depend on the directory's order.
- **When one is found**, `device` is its directory (NULL: none) and `accelerometer` gets its `name` from the device's
  sysfs `name` without the newline, a fixed one when there is none; `resolution`, the scale; `max_range` from
  `max_range()`.
- **Values.** `tests/device/iio_test.c` fixes sign and matrix order: each axis in m/s², negated, then turned by the
  matrix (as a row vector times the matrix). An event goes out through `atl_upcall_sensor_event` with index 0, the
  time of `atl_elapsed_ns()`, `SENSOR_STATUS_ACCURACY_HIGH` and three values. A sample that can't be read is left out;
  the stream goes on.
- **Period.** `MIN_PERIOD_US` is 10000: `iio_test.c` checks `min_delay_us`. The callers never ask for less.
- **Tests.** native `device-iio` (gtk). Add a device without a mount matrix.

## `src/shared/ninepatch.c`

Gap: `ninepatch_slices` and its helpers. The header holds the contract; parsing is there.

- **AOSP.** `core/jni/android/graphics/NinePatchImpl.cpp` in `out/aosp/android-5.1.1_r38`, or Skia's
  `src/core/SkLatticeIter.cpp` (`platform/external/skia`, `android-10.0.0_r47`, from android.googlesource.com;
  BSD-3-Clause, with a notice if you port from it). The divs are the borders between fixed and stretched sections, the
  first section fixed, possibly empty.
- **Contracts.**
  - Fixed sections keep their size while there's room for them. The stretched ones share the rest in proportion to
    their size. Too little room: the stretched ones vanish and the fixed ones shrink alike. Nothing to stretch: the
    whole picture scales.
  - `colors` has an entry per section that has source pixels, in rows from the top. An entry beyond `n_colors` counts
    as `NINEPATCH_NO_COLOR`.
  - Divs come from an app's file: out of order or outside the bitmap must not give a rectangle outside the bitmap or
    an overflow of `*slices`.
  - Neighbours share an edge exactly, so no seam shows. The callers draw in floats.
- **Tests.** native `gfx-gsk-ninepatch` (gtk), framework `graphics` (NinePatchTest). Add a native test of
  `ninepatch_slices`: an empty and a transparent section, an axis without a stretched one, too little room, divs out
  of order.

## `src/api-impl-jni/graphics/android_atl_ATLCanvas.c`

The gtk build's `ATLCanvas.native_drawRenderNode(canvas, node)`: draws a recorded GSK node (`RenderNode`'s) on a
canvas. `canvas` is a `GtkSnapshot`. A software canvas over a bitmap has a `gsk_painter` (`gsk/canvas.h`), which draws
the node itself; any other snapshot takes the node as it is. The caller keeps its reference.

## `src/shared/input.c`

Gap: `motion_event_new`, the Java `MotionEvent` of a `struct atl_touch`. `jc_MotionEvent_new_pointers` calls the
constructor in `MotionEvent.java`, which says what its two arrays hold. The source is a touch screen
(`InputDevice.SOURCE_TOUCHSCREEN`). The window's origin is the screen's, so raw and window coordinates agree. The
caller has a local frame.

## `src/shared/keys.h`

Android's key codes and meta state bits for C, from AOSP's `KeyEvent.java`: `ATL_KEYCODE_<NAME>` and
`ATL_META_<NAME>`, those that C code here uses, and no others (`grep -rn 'ATL_KEYCODE_\|ATL_META_' src`). Runs of
codes (digits, letters, function keys, the number pad) have the first one only, and the maps add to it.

## `src/backends/shell/desktop-linux/share.c`

`shell_shares` and `shell_share` of `src/slots/shell.h` for GTK. `shell_shares` answers true. `shell_share` asks the
person, over the app's window (`ui_window_host_view(atl_app_window(app))`), what to do with the share. How it asks is
yours. The outcomes:

- **Copy** puts the share on the display's clipboard as a program there would: the text as text, files as a file list
  (`GdkFileList`), both when both are there.
- **Email** opens the person's mail program with subject, text and files, through the Email portal (libportal,
  `xdp_portal_compose_email`; `shell_portal` in `portal.h`). A failure is logged on stderr.

Contracts: the share is valid for the call only. The person sees what is shared: the text, the files' names. Log lines
on stdout, flushed: `shell: share shown` once it asks, then `shell: share dismissed copy`, `email` or `cancel`
(neither, however the question went away). Nothing comes back to the app. Runs on the GTK main thread. No test opens
the real dialog; the user checks it by hand.

## `src/backends/shell/desktop-linux/open.c`

Gap: `shell_portal` (`portal.h`): as `portal.h` says: every call returns the same object, which the callers don't
free.

## `src/backends/shell/desktop-linux/pick.c`

Gaps: `struct pick`, which goes to the callbacks (`answer` reads `pick->request` and frees it with `g_free`), and
`shell_pick` of `src/slots/shell.h`, GTK's part of `ACTION_GET_CONTENT`, `ACTION_OPEN_DOCUMENT` and
`ACTION_CREATE_DOCUMENT`.

- Shows a `GtkFileDialog` over the app's window (`ui_window_host_view`) that blocks it. Three kinds: open one file,
  open several, save. The callbacks `opened_one`, `opened` and `saved` finish them.
- The dialog has a title of your choice. A suggested name is shown. MIME types limit an open dialog to files of any of
  them; no types, or one that means any file, sets no limit.
- `shell: pick shown` on stdout (`log_line`).

## `src/backends/system/desktop-linux/keystore.c`

Secrets in the desktop's Secret Service through libsecret. Gaps: the schema and `system_keystore_put` (contract in
`src/slots/system.h`).

- **What is stored, fixed by items that exist:** the schema's name is the package name; attributes are strings,
  `alias` and `created` (ms since 1970, decimal). Older items lack `created` and still count. The name must match on a
  lookup.
- libsecret replaces an item only when all its attributes are equal; after a put the alias has one item, the new one.
  In a locked collection libsecret's clear may skip items and still report success: the rule holds there too, or put
  returns false.
- The secret is binary. False when the service fails, after a line on stderr (`failed`).
- **Tests.** `test interpreter --gtk -f system` and framework `system` (KeyStoreTest) with `--gtk` run this file on
  libsecret's file backend (`keyring_env` in `tools/py/dine/gtkdrive.py`), which ignores the schema's name: packages
  share their aliases there, and a clear without attributes empties the whole file. A real Secret Service is checked
  by hand.

## Bitmaps: `src/backends/gfx/cairo/painter.c`, `src/backends/gfx/coregraphics/draw.c`

Gaps in `cpainter_draw_bitmap` and in `draw_op`'s bitmap case. `Canvas.drawBitmap(bitmap, src, dst, paint)`: the part
`src` of the bitmap fills `dst`, scaled in each direction on its own; nothing is painted outside `dst`, and at `dst`'s
edges the filter may use the neighbouring texels of the bitmap. `src` may lie partly outside the bitmap: that part
paints nothing. The comments at the gaps say what the code after them expects.

- cairo: the context's user space is the bitmap's pixel space afterwards, inside the `cairo_save`. The pattern repeats
  the bitmap's edge texels without end, so only a clip keeps the part of `src` outside the bitmap empty. Add a test
  with `src` partly outside.
- CoreGraphics: the context is y down; `CGContextDrawImage` puts an image's top at the rectangle's larger y. Checked
  on the phone by the integrator.
- **Tests.** framework `graphics` headless (cairo); the interpreter's `views` and `draw` on the phone.

## `src/backends/ui/uikit/view.m`

Gaps: the class `ATLProgress` and `records_progress_changed`. Android's `ProgressBar` in UIKit, as `slots/ui.h` says:
a bar, or a spinner when indeterminate. A record starts at fraction 0 and determinate, and no change is sent for that
state. Android's thread changes a record and `uikit_enqueue` carries the change to UIKit's thread; a block copies what
it needs, as its neighbours do. The view passes touches on (`FORWARD_TOUCHES`), and is made with `new`. The bar fills
the width, at its own height, in the vertical middle; the spinner is in the centre.
