<!-- SPDX-License-Identifier: MIT -->
# General todo: done

Entries of `notes/general-todo.md` that are done, in its namespace `general-todo`
(`notes/README.md`). Each keeps its heading and is one line: title, date, commit.

## Done

### TOOL-31

**The app-code suite on the phone.** 2026-12-29: `tools/dine test app-code --ios` (dine-atl 50fc13db, dine fa7b659).

### DINE-9

**The AtlView dev screen's run states.** 2026-12-29: no button needs one, since an ended app starts again.

### ATL-148

**Callbacks that printed an app's exception and went on.** 2026-12-27, :=MA3::T14=:: they end the app, as on Android.

### ATL-409

**:=atl-port::M7e=: checks that need a person.** 2026-12-24, by the user on the phone and the PC, no commit: all
fine except a "ts" on the phone where sound stops or restarts (:=bug-tracker::ATL-395=:); the PC's crackles are
taken for WSLg's (:=general-todo::ATL-384=:).

### ATL-302

**No MediaCodec on headless and iOS.** 2026-12-24, :=M7e::T7=: and :=M7e::T9=:: iOS decodes audio through the media
slot, headless answers as a machine with no codecs, and the two expected failures are gone (dine-atl
61b87811, e6df71d3).

### ATL-218

**Save Image in the iOS share sheet.** 2026-12-08, :=M7c::T2=:: `NSPhotoLibraryAddUsageDescription` in
Dine's Info.plist fragment and the exclusion gone (dine 19bc895, dine-atl 5be19e47); saved to Photos
by hand (:=M7c::T10=:).

### TOOL-28

**The gtk target's `dbg ui` can't drive a canvas, and `activate` misses a row out of view.**
2026-11-29, :=new-test-suite::TS2b=: (`notes/done/new-test-suite.md`): `ui tap`, `drag`, `press` on gtk; `activate` and `at`
answer `off screen` for a centre an ancestor cuts off; scrolling it in is :=general-todo::TOOL-30=:.

### TOOL-5

**gtk `ui back` reports only whether ATL's main loop was up.** 2026-11-26, dine-atl e01f2b40,
dine-uidrive 167b9a3.

### TOOL-25

**Pin uidrive to its git source before Dine's `main` goes up.** 2026-11-25, dine
`dine: pin uidrive`, at dine-uidrive a25614a.

### TOOL-8

**Real touches and keys for phone UI checks without XCUITest: uidrive (`../dine-uidrive`),
injected into dev builds.** 2026-11-25, dine 0efd5d5, 4558682, 59bd868; dine-uidrive
af1c3de..35b68ea.

### TOOL-4

**Return can't be pressed in a field** (`dbg ui press return`). 2026-11-25, dine 154d4de,
dine-uidrive 35b68ea.

### ATL-147

**`dbg smoke atl-text` reads no field's own text.** 2026-11-21, overhaul A6: the UI agent lists a
field's text as its `accessibilityValue`, `atl-text` asserts it, and `text-gtk` does for gtk.

### ATL-18

**A CTFont cache on iOS.** 2026-11-01, dine-atl 4fd8005c.

### ATL-23

**BitmapShader and ComposeShader didn't shade.** 2026-11-03, :=atl-port::M6b1=:, dine-atl cff73b6f.

### DINE-11

**An app's screen brightness on iOS.** 2026-11-04, a no-op: no public API withdraws an app's
request (findings: `~/.claude/plans/dine-brightness-restore.md`); dine-atl 73077776.

### ATL-204

**The NDK's `ASensorManager` answered no sensors; it lists the `device` slot's, and an
`ASensorEventQueue` is one more queue of the shared sensor service.** 2026-12-17,
dine-atl c0805798. What is left: :=general-todo::ATL-273=:.

### ATL-268

**Generate the C code's calls into Java.** 2026-12-17, our own clean-room generator
(`notes/GPL-purge/jni-calls-spec.md`), dine-atl 566bb558.

### ATL-134

**`ColorStateListDrawable` drew nothing.** 2026-12-25, :=GPL-parallel::P8=:, dine-atl 7888acf0: AOSP's file.

### ATL-359

**`AnimationUtils.loadInterpolator(Context, int)` answered null.** 2026-12-25, :=GPL-parallel::P8=:, dine-atl 7888acf0.

### ATL-74

**`WindowInsets.java`'s AOSP blocks had no notice.** 2026-12-25, :=GPL-parallel::P8=:, dine-atl 16efe935.

### ATL-340

**`Instrumentation.startActivitySync` made the activity off the main thread.** 2026-12-25, :=GPL-parallel::P8=:, dine-atl 1525b197 (`StartSyncTest`).

### ATL-65

**`Dialog.create`.** 2026-12-25, :=GPL-parallel::P8=:, dine-atl 1525b197 (`DialogTest#testCreateMakesTheContentBeforeShow`).

### ATL-126

**`Region.setPath` walked every pixel row and every edge on each row.** 2026-12-25, :=GPL-parallel::P11=:, dine-atl ba614ecd (`RegionTest`).

### ATL-438

**`LinearLayout`'s dividers take their space but aren't drawn.**
- State: discarded (2026-12-25): the same defect as :=bug-tracker::ATL-414=:, whose entry has its facts.

### ATL-166

**uikit: present only the topmost plain alert.**
- State: discarded (2026-12-29, the user): on Android the lower alert stays shown under the upper one, as it does here
  (`dialogs:stacked-ios`), so hiding it would add a fault. The blinking is :=bug-tracker::ATL-535=:.

UIKit stacks `UIAlertController`s in the order they
present, so `dialog.m` puts an alert under another by taking the upper one down and presenting it
again (`uppers_of`, the lift in `present`, `take_down`), which blinks. On the phone (2026-11-21,
dialogs APK `AlertsActivity`): "Show second" shows Second, First flashes on top for a moment, then
goes under it. "Later" (First rebuilt at 1.5 s and dismissed at 6 s, under Second) blinks Second
twice. The order is right in each case. Plan, chosen over drawing every alert ourselves (that would
mean rebuilding UIAlertController's accessibility, Dynamic Type, keys, iPad popover and system look):
- A plain alert with any window above it in the registry, another plain alert included, waits
  dismissed, as `covered` does for windows with a view. It presents again when the windows above
  it go.
- The stacking code goes. A lower alert's rebuild or close changes only the model, and a tap
  presents only the new top.
- Content dialogs and panels are views in the overlay, already in z-order: unchanged. gtk's plain
  alerts (separate windows, :=bug-tracker::ATL-162=:) can take the same rule.
- Where: `dine-atl/src/backends/ui/uikit/dialog.m`, `view.m` (`records_roots_changed`).

### DINE-20

**dine-atl's `LICENSE.txt` was still the GPL's text.** MIT since the commit that added `licensing/` to the three repos, approved by the user
2026-12-25. What is under which license: each repo's `licensing/README.md`.

### DINE-22

**No source offer for the OpenJDK code in the app's bundle.** 2026-12-25: `licenses/Notices.txt` links the dine-art commit that
`ios build-art` built (the third field of a line in `apps/Dine/notices.list`); a release build stops when that commit isn't pushed.
