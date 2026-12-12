# :=atl-port::M7b=:: the `shell` and `system` slots

The plan of :=atl-port::M7b=:, done, as written for its run: its paths are those of that run.
Its tasks are in the namespace `M7b` (`notes/README.md`).

Stage :=atl-port::M7b=: of `notes/atl-port.md`: the `shell` slot (open links and files, share, file picker, MIME
lookup) and the `system` slot with its first item, the clipboard (`notes/platform-features.md`
items :=platform-features::18=: to :=platform-features::21=: and :=platform-features::11=:). Written for an orchestrated run (`/orchestrate notes/M7b-shell-system.md`):
one background session per task below, each starting with no context but this file. A task reads
the shared sections (everything before "Tasks") and its own section. Facts carry their evidence
(`path:line`, a command, a fetched AOSP file); what nobody checked is under "Unverified" and is
checked by the task that meets it. Paths without a repo prefix are in the superproject
`/static/projects/mine/dine`; `dine-atl/` is the ATL fork (submodule, branch `dine`); `S` =
`dine-atl/src`.

## Task, in the user's words

- "let's implement m7b"
- On the picked-files question: "why would we need a copy on ios? Re-ask. I don't get it, because in
  my imagination, ios can simply use the file from dine, e.g. apps' files are inside the dine's
  files, so ios can simply use them as normal, no? Or is that a part of the storage plan?"
- On the clipboard question: "does this part mean also full integration with ios clipboard?"
- After the answers: "I see, re-ask"

## Questions for you (the user's answers, verbatim labels)

1. Execution: "Orchestrated run (Recommended)": this file goes to `notes/M7b-shell-system.md`;
   `/orchestrate` runs one background session per task, in order, with a review after each.
2. Picked files: "In place, content:// (Recommended)": the app works on the original file; Dine
   holds iOS's access until the app ends (not across a relaunch: a code for later). Create-document
   on iPhone: the user picks a folder, Dine creates the file there. Pick-folder answers "cancelled"
   on iPhone until :=general-todo::ATL-103=:. Every build hands `content://` URIs through Dine's provider; gtk stops
   giving apps `file://` host paths.
3. Clipboard: "AOSP 10, text+links+HTML cross": ClipData, ClipDescription and ClipboardManager
   ported from AOSP 10; plain text, links and HTML cross both ways between Android apps and iOS
   (iOS's URL and HTML types); `content://` URIs and intents stay inside Dine; only the app in front
   reads the clipboard and gets change notices, as Android 10.
4. D-Bus intents: "gtk host backend (Recommended)": the Intent-to-GVariant helpers and their parcel
   natives move to the gtk host backend; starting another app's service becomes a host call: gtk
   sends it over D-Bus as today, headless and the iPhone answer null.
5. iOS links: "Known schemes, else throw (Recommended)": the iPhone opens the schemes iOS itself
   handles (http, https, mailto, tel, sms, facetime and similar); any other scheme throws
   `ActivityNotFoundException` at once.
6. Own links: "App first, fix ATL-34 (Recommended)": port AOSP 10's intent-filter data matching and
   its parser; an app's own links and deep links open in the app, everything else goes to the host;
   `resolveActivity` and `startActivity` give the same answer.

7a. Share sheet (from the plan review): "Hide them until M7c (Recommended)": the share sheet leaves
   out the activities that need a privacy text (Save Image at least); a code records turning them
   on with :=atl-port::M7c=:'s Info.plist merge.

Defaults taken without asking (the user may object at the gate):
7. Test APKs: one per slot, `dine-atl/tests/interpreter/apks/system/` and `.../shell/`, each with
   a `ByHandActivity` and a tile, as `device` has.
8. MIME lookup follows item :=platform-features::21=: as written: a `shell` slot call (GIO on desktop-linux, UTType on
   iOS); `none` has no type registry, so shared Java answers from `MimeTypeMap`. This matches the
   user's standing preference for per-platform implementations with each platform's best library.
   ATL's own 301-entry `MimeTypeMap` table is replaced by AOSP 10's `MimeTypeMap`, which reads
   libcore's `MimeUtils` (one table, the one Android uses).
9. Phone checks of the share sheet and the picker: :=M7b::T1=:'s probe decides whether `dbg ui ls`/`ui
   windows` sees them. If not, the backend logs `shell: <feature> shown` and `shell: <feature>
   dismissed <how>`, the row grades those lines, and the contents are checked by hand. The spec's
   Done-when lines change accordingly (:=M7b::T10=:).
10. No Info.plist key in :=atl-port::M7b=:: no `canOpenURL`, no `LSApplicationQueriesSchemes`, no document types.
    A task that finds it needs one stops and asks (the merge is :=atl-port::M7c=:'s).

## Approach

### Naming

- Slots `system` (C prefix `system_`) and `shell` (`shell_`), headers `S/slots/system.h` and
  `S/slots/shell.h`, backend dirs `S/backends/{system,shell}/{desktop-linux,ios,none}/`, meson
  options `system` and `shell` with choices `desktop-linux`, `ios`, `none`. No `system_` or `shell_`
  C identifier exists today (grep 2026-12-05: only the field `system_gestures` and libc `system()`).
- `none` lines: `system: none <feature> <call>` and `shell: none <feature> <call>`, once per process
  (:=general-todo::ATL-205=: keeps per-app for later). The device helper `device_none_log_once`
  (`S/backends/device/none/log.c:3-9`, `none.h:6-7`) becomes one helper the three `none` backends
  share, printing `<slot>: none <what>`; its readers (`tests/device/none_test.c:46-55`,
  `meson.build:362-376`) follow.
- Host activities in resolution: today `PackageManager.browser` answers `atl.browser` for http and
  https VIEW (`S/api-impl/android/content/pm/PackageManager.java:3708-3733`). They become one
  family, each a `ResolveInfo` the shell answers: `atl.browser` (links the host opens),
  `atl.viewer` (files the host opens), `atl.share` (SEND, SEND_MULTIPLE), `atl.picker`
  (OPEN_DOCUMENT, GET_CONTENT, CREATE_DOCUMENT, OPEN_DOCUMENT_TREE).
- The provider for picked files: `android.atl.ATLPickedFiles`, authority `atl.picked`, URIs
  `content://atl.picked/<grant>/<display name>`. It is not a DocumentsProvider (that is :=general-todo::ATL-103=:).

### `system` slot: the clipboard

AOSP 10 has one clipboard per user in system_server (`ClipboardService`); ATL has one VM, so one
process-wide clipboard service in shared Java plays that role, with the host clipboard as the
backing store.

- `system.h` (all calls any thread):
  - `struct system_clip { char *text, *html, *uri; }`: one host item; NULL fields absent;
    `system_clip_free`.
  - `uint64_t system_clipboard_count(void)`: the host clipboard's change count; moves when anyone
    copies.
  - `void system_clipboard_kinds(bool *text, bool *html, bool *uri)`: what the host holds, without
    reading contents (iOS: `hasStrings`, `hasURLs`, `types`; no paste prompt per Apple's docs).
  - `bool system_clipboard_read(struct system_clip *out)`: the contents (iOS may prompt).
  - `uint64_t system_clipboard_write(const struct system_clip *clip)`: returns the count after the
    write, synchronously; the backend's own write never shows up later as an outside change
    (gtk: its own GdkContentProvider is local content, the mirror updates from the written item at
    once and `changed` for local content moves nothing; iOS: `changeCount` read right after
    `setItems:` on the same thread).
  - Upcall `atl_upcall_clipboard_changed(void)` in `S/shared/upcall.h`, any thread: the host
    clipboard changed.
- Shared C `S/shared/clipboard_service.{h,c}`: apps with at least one listener are watchers
  (as `connectivity_service_watch`, `S/shared/connectivity_service.c`); the upcall posts
  `hostChanged` to each watcher's main thread with `loop_main_post(atl_app_loop(app), …)`; no JNI on
  the backend's thread. `atl_app_end` (`S/shared/app.c:105-112`) drops the app's watch.
- Shared Java: AOSP 10 ports of `ClipData` (items: text, htmlText, intent, uri; `coerceToText`),
  `ClipDescription`, `android.content.ClipboardManager` and `android.text.ClipboardManager`, at
  tag `android-security-10.0.0_r75` (fetch: `curl -s "https://android.googlesource.com/platform/frameworks/base/+/refs/tags/android-security-10.0.0_r75/<path>?format=TEXT" | base64 -d`).
  The service role (`android.atl.ATLClipboard`, process-wide): the primary `ClipData` an app set,
  plus the host count right after that write. Reads: count unchanged, the stored clip whole
  (intents and `content://` URIs included); count moved, a clip built from the host item (text,
  htmlText, uri as `Uri.parse`). Writes: store the clip, write the first item's text
  (`coerceToText`), htmlText and a non-`content` uri to the host, record the count. An own write's
  host notice (same count) notifies nobody twice.
- Focus rule, AOSP 10 `ClipboardService.clipboardAccessAllowed` (fetched, lines 741-801): reads
  (`getPrimaryClip`, `getPrimaryClipDescription`, `hasPrimaryClip`, `hasClipboardText`) need the
  calling app's window focused, else they answer null/false and log `Denying clipboard access to
  <pkg>, application is not in focus …`; writes need no focus; listeners are notified only while
  their app is focused (`:590`). "Focused" here: one of the app's activities has window focus, read
  from Java `Activity.windowFocus`, which `atlWindowFocusChanged` sets before it calls
  `onWindowFocusChanged` (`S/api-impl/android/app/Activity.java:350-356`), so a read inside
  `onWindowFocusChanged(true)` is allowed. Not `app->activity_current`: `activity_update_current`
  focuses the new activity before it assigns `activity_current` (`S/shared/activity.c:145-148,
  166-172`). The task checks how a shown dialog moves that field.
- `getSystemService("clipboard")`: one manager per app on `ATLLoadedApp`, as the device managers
  (`S/api-impl/android/atl/ATLLoadedApp.java:77-135`); today `ContextImpl.java:165-166` makes a new
  one per call. `Intent.getClipData`/`setClipData` (`Intent.java:835,914`, stubs) keep a real field.
- `ClipData.Item.coerceToText` needs what ATL lacks: `Intent.toUri(URI_INTENT_SCHEME)` (absent from
  `S/api-impl/android/content/Intent.java`) and `ContentResolver.openTypedAssetFileDescriptor`.
  :=M7b::T2=: ports `toUri` from AOSP 10 and gives `openTypedAssetFileDescriptor` the own-provider path
  `openAssetFileDescriptor` already has; a part that grows beyond the clipboard gets a code.
- Backends:
  - `desktop-linux` (meson requires the desktop build): the display's GdkClipboard. Reads are async
    and the Android main thread is the glib main thread on gtk, so it keeps a mirror (text/plain
    utf-8, text/html, text/uri-list) refreshed on GdkClipboard `changed`; the count moves when the
    refresh lands, then the upcall. Writes set a GdkContentProvider union of the three.
  - `ios`: `UIPasteboard.generalPasteboard`; one item with `public.utf8-plain-text`,
    `public.html`, `public.url`; `changeCount`. Reads on the calling thread if :=M7b::T1=:'s probe shows
    that works, else `dispatch_sync` to UIKit's thread (Android waits for UIKit, never the
    reverse). Change notices: `UIPasteboardChangedNotification` and, for other apps' copies, a
    `changeCount` compare when Dine becomes active (:=M7b::T1=: probes which fires).
  - `none`: an in-process host item and count; nothing reaches outside.
- Selection Copy/Paste in text fields already uses the toolkit's clipboard (uikit's UITextField,
  UITextView, `ATLSelectableText`, `S/backends/ui/uikit/view.m:118,2035,2130-2144`; gtk's own),
  the same host clipboard; nothing changes there.

### Resolution: one answer for `resolveActivity` and `startActivity` (:=bug-tracker::ATL-34=:, :=bug-tracker::ATL-172=:)

- Port AOSP 10 `IntentFilter` matching (actions, categories, data: schemes, scheme-specific parts,
  authorities, paths, types; `match`, `matchData`, `AuthorityEntry`) into
  `S/api-impl/android/content/IntentFilter.java` (152 lines today; `addDataAuthority` and
  `addDataPath` are no-ops at `:64-66`), and `PackageParser`'s `<data>` attributes as AOSP 10's `parseIntent`
  (today only `scheme`, `PackageParser.java:2266-2268`). ATL's `PatternMatcher` lacks
  `PATTERN_ADVANCED_GLOB`, so it is not AOSP 10's: port it too. `Intent.resolveTypeIfNeeded`
  (`Intent.java:852`) returns only the explicit type; port AOSP 10's `resolveType` through
  `ContentResolver.getType`, so a VIEW of a typeless `content://` URI matches `mimeType` filters.
  Broadcast resolution uses the same match, so broadcast suites are part of the check.
- `PackageManager.query` (`PackageManager.java:3741-3785`) searches every installed package
  (`registry.packagesWithAction`, or all rows) and sorts with `RESOLVE_PRIORITY_SORTER`. It keeps
  that, with `IntentFilter.match` and the type above, and adds the host family, each present only
  when its shell query says so: `atl.browser` iff `shell_opens_scheme(scheme)`; `atl.viewer` iff
  `shell_opens_files()` (VIEW of `file`/`content` data); `atl.share` iff `shell_shares()`;
  `atl.picker` always (AOSP always has DocumentsUI; `none` answers RESULT_CANCELED). Order: for the
  host-first actions (SEND, SEND_MULTIPLE, OPEN_DOCUMENT, GET_CONTENT, CREATE_DOCUMENT,
  OPEN_DOCUMENT_TREE), where the host's sheet or picker plays Android's chooser or DocumentsUI, the
  host entry sorts first; for every other action it sorts after every package's entries (today
  package `atl` can win a tie against `dev.*`).
- `ContextImpl.startActivity` (`S/api-impl/android/app/ContextImpl.java:350-441`) and
  `Activity.startActivityForResult` (`S/api-impl/android/app/Activity.java:440-466`):
  `ATLInstallerUi.startActivity` first (`ATLInstallerUi.java:39-52`); CHOOSER unwrapped as today
  (`ContextImpl.java:354`); an explicit component of package `atl` (an app that built its own
  chooser from `queryIntentActivities`), or `setPackage("atl")`, goes to that host entry's shell
  call; another explicit component is checked against the package's declared activities before
  anything is posted (AOSP's "Unable to find explicit activity class …; have you declared this
  activity in your AndroidManifest.xml?", the task fetches the text), since the class loads only
  inside the posted runnable (`ContextImpl.java:425-430`); an implicit intent takes the first entry
  of the one sorted list that it can start: the caller's own package, or a host entry. Another
  package's entry is skipped until :=multi-app::MA7=: starts activities across apps (`resolveActivity`
  still lists it, as today). Nothing startable:
  `throw new ActivityNotFoundException("No Activity found to handle " + intent)` (AOSP 10's
  `Instrumentation.checkStartActivityResult`; the task fetches it). The user's "App first" so
  covers links and every action but the host-first ones, as the option said ("an app's own links
  and deep links open in the app, everything else goes to the host"); an app that is its own share
  target still reaches the share sheet. That replaces the log-and-return at
  `ContextImpl.java:417-418`, the inline RESULT_CANCELED at `Activity.java:464-465` (:=bug-tracker::ATL-130=:'s
  first bullet) and the class-not-found one at `:456-457`. The scheme NPE at
  `ContextImpl.java:395` goes with the old branch. Callers that relied on the old silent answer:
  `PendingIntent.send` (`S/api-impl/android/app/PendingIntent.java:38-39`) answers an unresolved
  intent with `CanceledException` as AOSP 10 does (the task fetches `PendingIntent.java` at the
  tag), and `Instrumentation.startActivitySync` (`Instrumentation.java:186-193`) is checked
  against the new answers.
- `shell_open_*` and `shell_share` are called on the app's main thread: Java posts there when
  called from another thread, as today's SEND branch does (`ContextImpl.java:383-387`).

### `shell` slot

`shell.h`; calls that show something take the app (`struct atl_app *app`, called on its Android
main thread); queries any thread:
- `bool shell_opens_scheme(const char *scheme)`: desktop-linux: GIO's default handler for the
  scheme (`g_app_info_get_default_for_uri_scheme`); ios: a fixed list of schemes iOS itself handles
  (http, https, mailto, tel, sms, facetime, facetime-audio; the task checks Apple's "Apple URL
  Scheme Reference" and adds only system ones); none: false.
- `void shell_open_uri(struct atl_app *app, const char *uri)`: desktop-linux: libportal OpenURI
  (today `S/api-impl-jni/app/android_app_Activity.c:14-24`); ios: `UIApplication.open` with no
  wait (`openURL:options:completionHandler:`; a failure is logged); none: never reached.
- `bool shell_opens_files(void)`; `void shell_open_file(struct atl_app *app, const char *path,
  const char *mime)`: desktop-linux: the OpenURI portal's OpenFile with an fd it opens on the path
  (today `S/api-impl-jni/content/android_content_Context.c:19-30`); ios: the open-in sheet
  (`UIDocumentInteractionController presentOpenInMenuFromRect:inView:animated:`; not deprecated in
  the iOS 27 SDK header).
- `bool shell_shares(void)`; `void shell_share(struct atl_app *app, const struct shell_share
  *share)` with text, subject and files (path, display name, mime): desktop-linux: today's GTK
  dialog (Cancel, Copy, Email portal; `android_content_Context.c:48-126`), its Copy writing the
  GdkClipboard directly as a host app's own Copy does (the `system` mirror sees `changed`; slots
  stay independent); ios: `UIActivityViewController` with the text and file URLs, its
  `excludedActivityTypes` holding the activities that need an Info.plist privacy key Dine lacks
  (at least `UIActivityTypeSaveToCameraRoll`, which needs `NSPhotoLibraryAddUsageDescription`:
  iOS ends an app that saves to Photos without it; the task checks Assign to Contact and the
  others on the phone) until :=atl-port::M7c=:'s Info.plist merge.
- `void shell_pick(struct atl_app *app, uint64_t request, int kind, const char *const *mimes, int
  n_mimes, const char *name, bool multiple)`; upcall `atl_upcall_shell_picked(uint64_t request, int
  status, const struct shell_picked *files, int n)` (path plus an opaque access token per file);
  `void shell_release(uint64_t token)`. Shared C keeps the request-to-app table the glue fills, so
  the upcall knows which app's loop to post to. Kinds are Java `static final int`s on the class
  whose native takes them, read in C from the generated JNI header, not hand-copied (:=bug-tracker::ATL-157=::
  build Linux before `ios build-atl` and check the constant is in the generated header): OPEN
  (OPEN_DOCUMENT, GET_CONTENT, and `ATLMediaContentProvider`'s pick, which is one file:
  `gtk_file_dialog_open` titled "Open Media Folder",
  `S/api-impl-jni/content/android_atl_ATLMediaContentProvider.c:24-31`; item :=platform-features::20=:'s "media folder"
  wording is corrected in :=M7b::T1=:), CREATE (CREATE_DOCUMENT). desktop-linux: GtkFileDialog
  open/open_multiple/save (today `android_app_Activity.c:37-97`); ios:
  `UIDocumentPickerViewController forOpeningContentTypes:asCopy:NO` (MIME to UTType:
  `typeWithMIMEType`, `*/*` to `public.item`, `image/*` to `public.image`),
  `startAccessingSecurityScopedResource` kept open per token until `shell_release`; CREATE: a
  folder picker (`UTTypeFolder`), then the file `<name>` created inside (`name (1)` and so on when
  taken); none: cancelled. Every request completes exactly once: picked, cancelled, the sheet
  dismissed from outside, or the app ended (then nothing is delivered and tokens are released).
- Where a sheet or dialog goes: a new ui slot call `void *ui_window_host_view(struct ui_window
  *window)` returns the platform view of an app's window: gtk its toplevel `GtkWindow`, uikit the
  surface `UIView` (`ui_window_new`'s `surface`, `S/slots/ui.h:45-47`), headless NULL. The shell
  backends reach it with `atl_app_window(app)` (`S/shared/upcall.h:63`); today's GTK dialogs use
  the `extern GtkWindow *window` global instead (`android_content_ClipboardManager.c:8` and the
  other legacy files), which the moved code drops.
- `bool shell_mime_of(const char *path, char **mime)`: false when the backend has no type registry
  (none: shared Java then answers from `MimeTypeMap` by extension); true with `*mime` NULL for an
  unknown type. desktop-linux: `g_file_query_info` content type to MIME (today
  `S/api-impl-jni/content/android_content_ContentResolver.c:7-42`); ios: `UTType
  typeWithFilenameExtension:` `.preferredMIMEType`. Display names are base names in every build.
- Upcalls from UIKit's thread go to shared C, which copies the data and posts to the app's main
  thread (`loop_main_post(atl_app_loop(app), …)`, false after quit: free and drop), as
  `S/backends/ui/uikit/dialog.m:176-190` does for dialogs.
- Requests in Java (`android.atl.ATLShell`, per app on `ATLLoadedApp`): id to {caller activity,
  requestCode, kind}; a recreated caller hands its requests to the new instance as
  `resultActivity` does (`Activity.java:706-710`); the result reaches
  `Activity.dispatchActivityResult` (`Activity.java:424`), posted, never inside the caller's call.
  Result Intent as AOSP's DocumentsUI: data the first URI, a ClipData of all when `multiple`,
  `FLAG_GRANT_READ_URI_PERMISSION | FLAG_GRANT_WRITE_URI_PERMISSION |
  FLAG_GRANT_PERSISTABLE_URI_PERMISSION`.
- OPEN_DOCUMENT_TREE answers RESULT_CANCELED (posted) on every build with a log line naming
  :=general-todo::ATL-103=:: a tree URI needs a DocumentsProvider. Today gtk returns a `file://` tree that
  `DocumentsContract` can't use (`notes/filesystem/findings.md` "Picker and URIs").
- `ATLPickedFiles` (registered in every app beside `media`, `S/api-impl/android/content/ContentProvider.java:22-24`):
  grants {app, path, token, mode}; only the grant's app opens it (else `SecurityException`);
  `openFile` by mode; `query` answers `_display_name`, `_size`, `mime_type` (the MIME lookup
  above), `getType` the same. `ContentResolver.takePersistableUriPermission`,
  `releasePersistableUriPermission` (missing today) and `getPersistedUriPermissions` (a stub today,
  `ContentResolver.java:158-160`) keep a
  grant for the process's life; across a relaunch is a new code (bookmarks). App end releases its
  grants' tokens.
- `ContentResolver`'s `file://` branch of `query` (`native_query_file_info`,
  `S/api-impl/android/content/ContentResolver.java:92-123`) goes: AOSP 10 answers null for a
  `file` URI (`ContentResolver.java:741,2063` at the tag, fetched by the anticipator); the picker no
  longer hands out `file://`.
- Files to the host (open file, share): the app gives a URI; shared Java opens it
  (`ContentResolver.openFileDescriptor`), shared C turns the fd into a path (`atl_fd_path`:
  `/proc/self/fd` readlink on Linux as `fd_get_path` does today, `android_content_Context.c:32-44`;
  `fcntl(F_GETPATH)` on Apple); an fd with no path (a pipe) is copied to the app's cache dir under
  its display name. Backends get paths, display names and MIME types.
- iOS presenter: per app, never the global key window. From the app's surface
  (`ui_window_host_view`, above) up the responder chain to its `AppContainerController`
  (`apps/Dine/Sources/Dine/Navigation.swift:432-467`), then the topmost presented controller not
  being dismissed, as `dialog.m:226-240`. An app whose surface has no window (not in front): pick
  and share answer cancelled at once with a log line; open link and open file still go to iOS.
  A dialog `dialog.m` takes down while a sheet sits above it dismisses the sheet: the request
  completes cancelled (:=M7b::T1=: checks the delegate fires).

### D-Bus intents: the gtk host backend

`intent_serialize`, `intent_deserialize`, `intent_actionname_from_type`
(`S/api-impl-jni/gtk_util.c:76-199`, `gtk_util.h:13-17`) and the parcel natives
(`S/api-impl-jni/os/android_atl_GVariantBuilderParcel.c`, `android_atl_GVariantIterParcel.c`) move to
`S/backends/host/gtk/` (built into `libtranslation_layer_main` with `backend_libs`,
`meson.build:315-316`). Users follow: `S/api-impl-jni/app/android_app_NotificationManager.c:102-144`
(legacy, `.so`) and `S/main-executable/actions.c:16-40` (the gtk executable, which reaches them in
the `.so` as it reaches `gtk_util.c` today; the task checks the symbols resolve).
`atl_safe_gtk_*` stay in `gtk_util.c`. The Java classes `GVariantBuilderParcel`/`GVariantIterParcel`
stay in api-impl.jar: `S/api-impl-jni/handle_cache.c:172-176` looks them up in every build.
`Context.nativeStartExternalService` (`android_content_Context.c:222-236`) becomes shared glue
calling `bool host_start_external_service(struct atl_app *app, struct atl_ref *intent)` (host.h
stays C-typed: the intent travels as an opaque `atl_ref`, `S/shared/upcall.h:16-17`; the gtk host
backend may call JNI); as built, the query `host_starts_external_services` and a send that returns
nothing (item :=platform-features::18=: of `notes/platform-features.md`). Unlike the rest of host.h ("Called on the
app's Android main thread", `S/slots/host.h:6`), both are called on any thread: their callers are
`ContextImpl.startService` (`ContextImpl.java:296-302`) and `bindService` (`:336`). `cli` and `embedded` return false and
both callers return what Android returns when no app has the service (`startService` null; the
task fetches `bindService`'s answer at the tag). `atl_host_gtk` (`meson.build:315-316`) gains
`jni_dep` and `jni_headers_dep` for the moved natives. Item :=platform-features::18=:'s notes are corrected (they put the helpers in
`shell`'s desktop-linux, which would put JNI in a non-host backend).

### Legacy native inventory (each one moved or coded; none lost)

| Native (Java declaration) | C today | Goes to |
|---|---|---|
| `Activity.nativeOpenURI` (`Activity.java:775`) | `android_app_Activity.c:14` | shell `shell_open_uri` |
| `Activity.nativeFileChooser` (`Activity.java:776`) | `android_app_Activity.c:68` | shell `shell_pick` |
| `Context.nativeOpenFile` (`Context.java:130`) | `android_content_Context.c:19` | shell `shell_open_file` |
| `Context.nativeShareFile` (`Context.java:131`) | `android_content_Context.c:109` | shell `shell_share` |
| `Context.nativeStartExternalService` (`Context.java:134`) | `android_content_Context.c:222` | host `host_start_external_service` |
| `ATLMediaContentProvider.native_open_media_folder` (`:149`) | `android_atl_ATLMediaContentProvider.c:24` | shell `shell_pick` OPEN, one file |
| `ContentResolver.native_query_file_info` (`:192`) | `android_content_ContentResolver.c:7` | removed (AOSP: null for `file://`); MIME via `shell_mime_of` in `ATLPickedFiles` |
| `ClipboardManager.native_set_clipboard` (`:129`) | `android_content_ClipboardManager.c:10` | system slot |
| GVariant parcel natives | `os/android_atl_GVariant{Builder,Iter}Parcel.c` | gtk host backend |
| `Context.nativeExportUnifiedPush`, `nativeRegisterUnifiedPush` | `android_content_Context.c:77,90` | stay in legacy `android_content_Context.c` (push is :=atl-port::M7c=:'s item :=platform-features::17=:) |

`android_content_Context.c` is split, not moved whole. Removed files leave `legacy_srcs`
(`meson.build:231-282`; `portal_openuri`/`portal_email` codegen at `:176-181` follow their users).
`ATLMediaContentProvider`: a cancelled pick answers a null cursor (today `selectedFile` stays null
and `query`/`getType` dereference it, `ATLMediaContentProvider.java:84,101,119`); its `query`
waiting on the calling thread while the pick runs on the main looper (`:32-50`) deadlocks when
called on the main thread: pre-existing, gets a code, not fixed here.

### Test hooks (shared code in front of the backends, `ATL_TEST_HOOKS`, as `S/shared/device_hooks.{h,c}`)

- `system`: a test host clipboard (`ATLTestHooks.takeClipboard`/`releaseClipboard`,
  `hostCopy(text, html, uri)`: another app's copy, count moved, the upcall; `hostItem()`: what Dine
  last wrote). Without it headless sees only `none`'s in-process store and the count logic, the
  host mapping, the listener on an outside copy and the focus rule go unchecked.
- `shell`: a test shell (`takeShell`/`releaseShell`; scripted `opensScheme`, `opensFiles`,
  `shares`; a scripted pick answer (status, files); a log of open/share/pick calls). It drives
  `RESULT_OK` delivery, grants, `ATLPickedFiles` and exactly-once on headless, and keeps gtk rows
  from opening a real browser, portal or file dialog.
- Process-wide, so a suite under `--one-vm` takes them and releases them in `tearDown`'s `finally`,
  as the device hooks (`ATLTestHooks.java:50-95`).

### Tests

- APKs (`tests/harness/apk.py`): `apks/system/` (`dev.dine.system`) and `apks/shell/`
  (`dev.dine.shell`, declares a small ContentProvider of its own files for share and open-file).
  `MainActivity` runs the sections, logs `<slot>: <feature> <step> <result>`, ends `<slot> done`,
  finishes. `ByHandActivity`: system: an EditText, copy text/link/HTML buttons, a paste button
  printing the items and description, the listener's lines; shell: open https://example.com, open
  a file of its own, share text, share a file, pick a file (name, type, size, first bytes), create
  a document (writes `dine`), pick a folder. Lines `<slot>: by-hand …`.
- Interpreter rows (`dine-atl/tests/interpreter/{system,shell}.py`, as `device.py`): `main` on
  headless (every `none` answer plus the hook-driven sections) and gtk (no fault, `<slot> done`;
  the shell sections under the test shell; the clipboard on the hidden display's real
  GdkClipboard); `main-ios` on the phone. `build-ios-dev.sh:31`'s list gains `system shell`;
  `apps/Dine/Sources/Dine/Dev/AtlView.swift:54-55` gains four tiles.
- Framework suites (`dine-atl/tests/framework/`): `system` (ClipData/ClipDescription/
  ClipboardManager behaviours, the focus rule with a launched activity, as `HapticActivity`),
  `intents` (AOSP 10 IntentFilter matching; CTS's `IntentFilterTest` at the tag where it runs
  without CTS infrastructure, else own cases), `shell` (resolution answers per hook, results,
  grants, provider columns, ActivityNotFoundException texts).
- Native tests (`meson.build`, `if not apple`): `system-none`, `system-hooks`, `shell-none`,
  `shell-hooks`, and the renamed shared `none` log in `device-none`.

## Rejected

- One `shell_start(intent)` downcall for every host intent with a generic result upcall: flattening
  an Intent into C loses extras (ClipData, `EXTRA_INITIAL_URI`), and an unknown action fails
  silently in a backend instead of in Java.
- Copy picked files into Dine (`asCopy:YES`): the user chose in place.
- Dine's Swift presents sheets through new `atl_embedded_listener` callbacks: ATL's iOS backends
  already present from ObjC (`dialog.m`); it would grow the embedded API per feature and tie two
  repos in lockstep with no ATL-only test.
- Persisted security-scoped bookmarks now: a schema, migration and stale-bookmark handling for a
  need nothing reaches yet; a code for later.
- A host sheet as a paused pseudo-activity in the backlog (AOSP's DocumentsUI order: pause, result,
  resume): lifecycle risk to every activity for apps that refresh in `onResume`; results are posted
  directly instead. Revisit if an app needs the order (a code).
- MIME in shared Java only (anticipator's default): contradicts item :=platform-features::21=: and the user's
  per-platform preference.
- The GVariant helpers in `shell`'s desktop-linux backend (the notes' plan): JNI outside a host
  backend.
- Keeping intents with data host-first: the user chose app first with :=bug-tracker::ATL-34=: fixed.

## Facts from the code (checked 2026-12-05 by reading)

- Routing today (`ContextImpl.java:350-441`): explicit component; ATLInstallerUi; CHOOSER unwrap;
  SEND to `nativeShareFile` (EXTRA_TEXT, EXTRA_STREAM through ContentResolver); any data to the
  host (`content` with an fd to `nativeOpenFile`, else `nativeOpenURI`); else the app's activities
  by action alone; nothing matched: log and return. `ActivityNotFoundException` is thrown nowhere
  in `S` (only `URLSpan.java:35` catches it). `Intent.createChooser` returns the target
  (`Intent.java:779-785`).
- Picker today (`Activity.java:428-466`, `android_app_Activity.c:37-97`): GtkFileChooserAction ints
  (comment "the order must match GtkFileChooserAction enum"); EXTRA_TITLE used as the initial file
  name; one MIME filter when the type has no `*`; EXTRA_MIME_TYPES and EXTRA_ALLOW_MULTIPLE ignored;
  result `file://` host path via `fileChooserResultCallback` calling `onActivityResult` directly.
- The headless `.so` and the iOS `.a` contain none of the seven shell natives (`nm`, recon); the
  docs say a call throws `UnsatisfiedLinkError` (not run).
- Headless links with `-Wl,--no-undefined` (`meson.build:410-412`): a slot function missing in a
  backend fails the link.
- Options: `meson_options.txt:14-15` (`device`), checks `meson.build:56-61`, device chain
  `:362-374`; headless options `tools/libexec/build-linux-stack.sh:46` (configure reruns every
  time, `:48-53`); iOS options `tools/libexec/build-ios-atl.sh:53-54`; `docs/first-run.md:326`.
- Clipboard today: `ClipboardManager.java:79-129` stubs (`getPrimaryClip` null, `hasPrimaryClip`
  false, listeners no-ops); `ClipData.java` 48 lines of stubs (`getItemAt` null);
  `ClipDescription.getMimeType` returns `"FIXME"`; the native writes GdkClipboard through the
  `window` global (`android_content_ClipboardManager.c:8-16`). No `UIPasteboard` anywhere.
- iOS: dine-atl's iOS backends are ObjC with ARC (`meson.build:52-54`); Dine links frameworks in
  `apps/Dine/Sources/CArtBridge/module.modulemap:41-50` (no UniformTypeIdentifiers yet: :=atl-port::M7b=: adds
  it); Info.plist is accord's partial plist (`apps/Dine/xtool.yml`), no document keys.
- `dbg ui ls` walks the key window's views and accessibility elements only
  (the sibling repo `/static/projects/mine/dine-uidrive`, `src/uidrive/agent/ax.mm:22-60,243-250`); `ui windows` lists every window
  including internal ones (`touch.mm`); out-of-process sheet contents are not known to show.
- `libcore/net/MimeUtils.java` is in core-libart (`dine-art/libcore/non_openjdk_java_files.mk:268`).
- No triage APK reaches any :=atl-port::M7b=: feature (anticipator's dexdump of `third_party/apks`): no order
  inside :=atl-port::M7b=: from reach.

## Unverified (the task that meets one checks it and records the answer)

- iOS 27.2, sideloaded, free Apple ID (:=M7b::T1=:, :=M7b::T6=: and :=M7b::T8=:): reading `UIPasteboard` off UIKit's thread; the
  paste prompt for another app's copy and whether the reading thread blocks while it shows;
  whether `UIPasteboardChangedNotification` fires for other apps' copies; whether `ui ls` or `ui
  windows` sees the share sheet and the picker, and how a row can close them (uidrive `back`, a
  dismiss hook); whether the picker's delegate fires when its presenter is dismissed from outside;
  in-place picks: `open(2)` on the path while the scope is held, for iCloud Drive and On My iPhone;
  creating a file inside a picked folder.
- Wayland: GdkClipboard reads while Dine's window is unfocused (by hand on gtk).
- Whether the desktop portals (OpenURI, Email, FileChooser) run on this machine's hidden sway (:=M7b::T1=:).
- iOS: which share-sheet activities need a privacy key (Save Image: `NSPhotoLibraryAddUsageDescription`, iOS knowledge) (:=M7b::T6=:).
- Whether `actions.c` in the gtk executable resolves the moved helpers from the `.so` (:=M7b::T5=:).
- Whether CTS's IntentFilterTest at the tag runs without CTS infrastructure.

## Rules every task follows

- `/static/projects/mine/dine/CLAUDE.md` in full, in particular:
  - Never build the two Linux ATL builds at once (`tools/dine linux build atl`, then
    `tools/dine linux build atl-headless`; both write `src/api-impl-jni/generated_headers`).
    `tools/dine ios build-atl` needs the Linux build first.
  - Both forks keep building and passing on Linux; `tools/dine test runtime` shows no regressions;
    `tools/dine test apps --gtk -f '^gd$'` passes.
  - Phone and Linux-build debugging only through `dine-peek` (fully specified reads) and
    `dine-debugger` (diagnosis), never raw lldb/pymobiledevice3 with sleeps. Reinstall the app
    (`tools/dine ios run`) before phone runs.
  - After a fix makes tests pass or after adding tests: rerun with `--update-expectations`.
  - No commits in the forks without asking; the orchestrator commits per the user's answer.
- `notes/atl-port.md` "Backend slots", "Interface rules", "How the interface grows": backends
  contain no JNI (host backends excepted); shared JNI glue converts Java arguments and calls the
  slot; a slot function lands with an implementation in every backend; one backend per slot per
  build at link time; the shared library includes no GTK, and no glib outside the desktop build.
- UIKit's thread never waits for an Android thread; results reach an Android main thread through
  `loop_main_post`; each uikit entry point that makes ObjC objects on an Android thread wraps
  itself in `@autoreleasepool`.
- Posted code runs in the Android thread's base JNI frame, which never pops: free local refs.
  In ported AOSP code that describes an exception and goes on, call `exit_on_exception`.
- A test or check counts only after a run where it fails without its change (mutate the guarded
  line, run, see it fail, restore). Name that run in the result file.
- Comments state only what the code can't show (`~/.claude/rules/comments.md`); sweep every
  touched file before finishing.
- No shims or fallbacks for replaced code: each legacy native and file is removed in the task that
  proves its replacement. A renamed thing: grep its readers in both repos (code, notes, docs,
  tests, tools) and update each.
- An Info.plist key turning out necessary, or a probe answer that breaks a decision above (in-place
  picks, folder-then-create): stop and ask the orchestrator, which asks the user.
- AOSP ports cite the tag `android-security-10.0.0_r75` and get rows in `dine-atl/doc/AOSP.md`.

## Tasks

Order: :=M7b::T1=: to :=M7b::T10=:, one at a time (shared `meson.build`, `upcall.h`, `ATLTestHooks`, resolution
code, the test APKs and rows). Every task that builds holds the Linux build slot; :=M7b::T1=:, :=M7b::T8=: and :=M7b::T9=:
also hold the phone. Each task starts by rereading the result files of the tasks before it, and
ends with both Linux builds green, its checks run, and, when it touched an `ios` backend or
anything the iOS build compiles, `tools/dine ios build-atl` green (no phone needed). A framework an
`ios` backend uses goes into `apps/Dine/Sources/CArtBridge/module.modulemap` in the same task
(linking happens only at `ios run`, so a missing one shows first in :=M7b::T9=:). Every expectation an
`--update-expectations` run changes gets a reason in the result file (the IntentFilter port and
the new exceptions change answers on purpose; nothing else should move).

### T0 (main session, before the run): this file becomes `notes/M7b-shell-system.md`

Copy this plan to `notes/M7b-shell-system.md`; `notes/steps.md`'s M7b line and the M7b row of
`notes/atl-port.md` point at it. Then `/orchestrate notes/M7b-shell-system.md`.

### T1: Baseline, phone probe, spec corrections

Repos: superproject (notes), no fork edits. Holds the Linux build slot and the phone.
1. Baseline with counts, recorded in the result file: `tools/dine test runtime`, `test framework`
   (+`--gtk`, `--one-vm`), `test interpreter` (+`--gtk`), `test native` (+`--gtk`), `test apps`
   (+`--gtk`), `test package`, `test unit`; on the phone `test interpreter --ios`, `test smoke`.
   Name pre-existing failures.
2. Phone probe through `dine-debugger` on the installed dev build, with lldb expressions (no new
   code): `UIPasteboard` reads (`string`, `hasStrings`, `types`, `changeCount`) on a stopped
   Android main thread, with text copied in Notes (does the prompt show, for which calls, does the
   thread block until it is answered, what a denial returns); whether
   `UIPasteboardChangedNotification` is posted for another app's copy or only `changeCount` moves;
   present a `UIActivityViewController` with a string over the top controller and run `dbg ui ls`
   and `dbg ui windows`, then try uidrive `back`; the same for a `UIDocumentPickerViewController`.
   What lldb can't do (a delegate needs code) is recorded and moves to the start of :=M7b::T6=: (sheet) and
   :=M7b::T8=: (picker), which probe it with their first backend code before writing rows on it.
3. Whether the xdg-desktop-portal OpenURI, Email and FileChooser services run for the gtk build on
   this machine (WSL2, the hidden sway): :=M7b::T4=:'s, :=M7b::T6=:'s and :=M7b::T9=:'s gtk by-hand checks need them.
4. Spec corrections in items :=platform-features::11=: and :=platform-features::18=: to :=platform-features::21=: (item :=platform-features::20=:'s "media folder"
   is a one-file pick) and `notes/atl-port.md` (`:217-218` GVariant helpers, `:224` content-type
   lookup, `:246` and `:249` the Java table rows, the :=atl-port::M7=: section `:1811`) from "Questions for you"
   and the probe; stale cites the recon found (`notes/M7-base.md:525-529`,
   `notes/multi-app-support/findings-framework.md:93`, `notes/filesystem/findings.md:111`;
   `notes/platform-features.md:527-530`'s UnifiedPush caller is `ATLLoadedApp.start()` at
   `ATLLoadedApp.java:216`).
Done when: the baseline and every probe answer are in the result file; a probe answer that breaks a
decision went to the orchestrator; the notes say what this file decided.

### T2: The `system` slot and the clipboard

Repos: dine-atl, superproject (build scripts, docs/first-run.md, AtlView, build-ios-dev.sh).
1. Plumbing: option `system` in `meson_options.txt`; `error()`s (`desktop-linux` needs the desktop
   build, `ios` needs `ui=uikit`); backend libs; `-Dsystem=none` in `build-linux-stack.sh:46`,
   `-Dsystem=ios` in `build-ios-atl.sh:54`; `docs/first-run.md:326`. The shared `none` log helper
   (Naming).
2. `system.h`, `clipboard_service.{h,c}`, the upcall, the hooks, the three backends (Approach).
3. Java: the AOSP 10 ports (with `Intent.toUri` and `openTypedAssetFileDescriptor`), `ATLClipboard`,
   the per-app manager, the focus rule, `Intent.get/setClipData`.
4. Remove `android_content_ClipboardManager.c` from `legacy_srcs` and the tree.
5. Tests: `apks/system/` with `ByHandActivity`; `system.py` rows `main` (headless, gtk) and
   `main-ios` (writes its own clip with text, link and HTML and reads it back, the listener; it
   never reads before its own write, since a read of another app's copy shows iOS's prompt and an
   unattended row would wait on it); the framework suite `system`, every read from a launched,
   focused activity (as the device suite's `HapticActivity`), unfocused through
   `moveTaskToBack(true)` (`S/shared/activity.c:422-431`; the task checks it sends focus false);
   native tests `system-none` and `system-hooks`; `build-ios-dev.sh` list; tiles "system" and
   "system by hand".
Done when: headless sets a clip, reads it back whole and gets the listener once; the hook's
outside copy reaches a focused app's listener and not one moved to the back; a read in
`onWindowFocusChanged(true)` is allowed; gtk's row passes; every new check failed once on its
mutation.

### T3: Intent filters (:=bug-tracker::ATL-34=:)

Repos: dine-atl.
1. AOSP 10 `IntentFilter` (matching, data parts), `PatternMatcher`, `Intent.resolveType`,
   `PackageParser` `<data>` (Approach). No routing change yet.
2. The framework suite `intents`; rerun every suite: broadcast and resolution answers may change.
   An app in `third_party/apks` whose resolution changes is listed in the result file.
Done when: :=bug-tracker::ATL-34=:'s cases (host, port, path, type, a typeless `content://` VIEW) match as AOSP 10;
no suite regresses; :=bug-tracker::ATL-34=: is marked fixed in `notes/bug-tracker.md`.

### T4: The `shell` slot, resolution, open links and files

Repos: dine-atl, superproject (scripts, docs, AtlView, build-ios-dev.sh).
1. Plumbing as :=M7b::T2=: step 1 for `shell` (desktop-linux needs the desktop build);
   `ui_window_host_view` in the three ui backends.
2. `shell.h` with `shell_opens_scheme`, `shell_open_uri`, `shell_opens_files`, `shell_open_file`;
   the shell hooks (scheme answers, open log); the three backends; `atl_fd_path`.
3. Resolution and routing (Approach): the host family and its order in `PackageManager.query`,
   package `atl` components, the declared-activity check, one path in `ContextImpl.startActivity`
   and `Activity.startActivityForResult`, `ActivityNotFoundException` (:=bug-tracker::ATL-172=: and :=bug-tracker::ATL-130=:'s first
   bullet fixed), `PendingIntent.send`, `Instrumentation.startActivitySync`. Until :=M7b::T6=: and :=M7b::T8=:,
   SEND keeps today's `nativeShareFile` branch and the document actions keep `nativeFileChooser`
   (gtk keeps working; headless and iOS throw `UnsatisfiedLinkError` there as today); `atl.share`
   and `atl.picker` arrive with :=M7b::T6=: and :=M7b::T8=:.
4. Remove `nativeOpenURI` and `nativeOpenFile` from their legacy homes.
5. Tests: `apks/shell/` skeleton with the open section and `ByHandActivity`'s open buttons;
   `shell.py` rows `main` (headless: https throws, `market:` throws, an own custom scheme opens the
   app's activity, a deep link for another host goes to the host, `resolveActivity` agrees with
   each; gtk: under the test shell); the framework suite `shell` (resolution part); native tests
   `shell-none`, `shell-hooks`; tiles "shell" and "shell by hand".
Done when: headless gets the exception for an https link and opens an own-scheme link in the app;
gtk opens a link through the portal by hand (if :=M7b::T1=: found the portal); `tools/dine test apps --gtk
-f '^gd$'` passes.

### T5: D-Bus intents to the gtk host backend

Repos: dine-atl.
1. The helpers and parcel natives to `S/backends/host/gtk/`, with `jni_dep` and `jni_headers_dep`
   on `atl_host_gtk`; `NotificationManager.c` and `actions.c` include the new header; the gtk
   executable resolves them (check with `nm -D` on the `.so` and a run of the windows row, which
   uses the private bus).
2. `host_start_external_service` in the three host backends; the shared glue; `startService` and
   `bindService` answers.
3. Remove `nativeStartExternalService`, the helpers from `gtk_util.c`, and the parcel files from
   `legacy_srcs`; split `android_content_Context.c` (UnifiedPush stays).
Done when: starting an external service on headless returns null; the gtk build's D-Bus actions
still resolve (`nm`); notifications on gtk still build and show by hand.

### T6: Share

Repos: dine-atl, superproject (modulemap if needed).
1. On the phone first, if :=M7b::T1=: couldn't: the share sheet's visibility to `ui ls`/`ui windows`, how a
   row closes it, Save Image and Assign to Contact with no privacy key.
2. `shell_shares`, `shell_share`, the share hook's log; backends (Approach); `atl_fd_path` for
   EXTRA_STREAM, the cache copy for pipes; SEND and SEND_MULTIPLE through `atl.share`.
3. Remove `nativeShareFile` and `fd_get_path`.
4. Tests: the share section (headless: `ActivityNotFoundException`; under the hook: the text,
   subject, file paths, names and types the backend got; an app that is its own SEND target still
   reaches the host), framework cases.
Done when: headless gets the exception; the hook sees what the app shared; gtk's dialog shows by
hand.

### T7: MIME lookup and `ATLPickedFiles`

Repos: dine-atl, superproject (UniformTypeIdentifiers in the modulemap).
1. `shell_mime_of` and its backends; AOSP 10 `MimeTypeMap` on libcore `MimeUtils` replacing ATL's
   table (`S/api-impl/android/webkit/MimeTypeMap.java`).
2. `ATLPickedFiles`, grants, the persistable-permission methods, app-end release; `ContentResolver`
   loses its `file://` query and `native_query_file_info` goes.
3. Tests: the MIME section through hook-made grants over files the APK wrote (`a.png`, `b.txt`,
   `c.zzz`): `getType` and `query` give `image/png`, `text/plain`, null, and the display names;
   another app's grant throws `SecurityException` (framework suite).
Done when: headless answers as item :=platform-features::21=: says; `MimeTypeMap` answers `png` and `txt` as before
(checked against the old table's lines `:394`, `:435-439`).

### T8: File picker

Repos: dine-atl. Holds the phone for its probe.
1. Probe first, on the phone with the task's first backend code or `dine-debugger`: an in-place
   pick from iCloud Drive and from On My iPhone, `open(2)` on the path while the scope is held,
   creating a file in a picked folder, the delegate after an outside dismissal, and what :=M7b::T1=: left.
   A failure that breaks decision 2 stops the task: ask the orchestrator.
2. `shell_pick`, `atl_upcall_shell_picked`, `shell_release`; the request-to-app table; the request
   table in `ATLShell`; exactly-once; the result Intent; `atl.picker` in resolution;
   OPEN_DOCUMENT_TREE cancelled with the :=general-todo::ATL-103=: line; `ATLMediaContentProvider` through OPEN, its
   null cursor on cancel, and a code for its main-thread wait.
3. Backends (Approach).
4. Remove `nativeFileChooser`, `native_open_media_folder`, the GTK ints in `Activity.java`.
5. Tests: the pick section (headless: RESULT_CANCELED, posted after `startActivityForResult`
   returned; under the hook: RESULT_OK with a `content://atl.picked/…` URI the app reads, multiple
   picks in a ClipData, a recreated caller gets the result, an ended app gets nothing and its
   tokens are released).
Done when: headless gets RESULT_CANCELED; the hook-driven picks pass; on the phone the picker shows
and a file picked by hand is read (by hand, through the orchestrator).

### T9: Phone runs and expectations

Repos: dine-atl, superproject. Holds the phone and the Linux build slot.
1. iOS dev: `tools/dine ios build-atl`, `tools/dine ios run`; `test interpreter --ios`
   (`system:main-ios`, `shell:main-ios`: resolution answers, MIME through hook grants (UTType),
   share sheet and picker shown and closed per the probes), `test apps --ios`, `test smoke`,
   `test runtime --ios`.
2. iOS release: `DINE_RELEASE=1 tools/dine ios build-atl`, `DINE_RELEASE=1 tools/dine ios run`
   (links UniformTypeIdentifiers, passes the bundle check); reinstall the dev build after.
3. By hand, through the orchestrator to the user, on the phone: text, a link and HTML copied in the
   app paste in Notes and the other way (the prompt appears for Notes' copy); an Android app's
   Copy/Paste in a text field; share text and a file (no Save Image); open https in Safari; open a
   file in another app; pick a file from iCloud Drive and from On My iPhone and read it; create a
   document in a folder; pick-folder answers cancelled. On gtk: the same through GTK dialogs and
   the portals, where :=M7b::T1=: found them.
4. Expectations with `--update-expectations` per `tests/harness/README.md` "Baselines", each
   changed entry with its reason.
5. Full Linux run of :=M7b::T1=:'s baseline set and `tools/dine test apps --gtk -f '^gd$'`.
Done when: every row named passes on the phone, the release build installs and passes its check,
the by-hand answers are recorded, and the expectation files hold no stale entry.

### T10: Docs as built

Repos: dine-atl, superproject.
1. `dine-atl/doc/AOSP.md` rows for every port; `dine-atl/doc/Architecture.md` slot list;
   `dine-atl/doc/DBusIntentApi.md` if the helpers' home is named there.
2. items :=platform-features::11=: and :=platform-features::18=: to :=platform-features::21=:: "as built" with what differs from this file;
   `notes/atl-port.md`: :=atl-port::M7b=:'s row and status, the slot and build tables (`system` and `shell`
   columns), the Java table rows; `notes/decisions.md` entries for the moved upstream code;
   `notes/filesystem/proposal.md` "Picker" (content URIs, in place); `tests/README.md`.
3. Codes (`notes/general-todo.md`, `notes/bug-tracker.md`, per their headers): grants across a
   relaunch (bookmarks); OPEN_DOCUMENT_TREE until :=general-todo::ATL-103=:; ATLMediaContentProvider's main-thread
   wait; the pause/result/resume order for host sheets; starting another package's activity
   (:=multi-app::MA7=:); the share sheet's excluded activities until :=atl-port::M7c=:'s Info.plist merge; anything :=M7b::T1=: to :=M7b::T9=:
   recorded.
4. A reread of Unverified against the result files: each answered item moves to the notes with its
   evidence.
Done when: every link resolves and every code has an entry.

## Checks for the whole stage

- `tools/dine linux build atl`, then `tools/dine linux build atl-headless`; `tools/dine ios
  build-atl` (dev and `DINE_RELEASE=1`).
- `tools/dine test runtime`, `test framework` (+`--gtk`, `--one-vm`), `test interpreter`
  (+`--gtk`, `--ios`), `test native` (+`--gtk`), `test apps` (+`--gtk`, `--ios`), `test package`,
  `test unit`, `test smoke`, `test runtime --ios`: no regressions against :=M7b::T1=:'s baseline; the new
  rows pass; each new check failed once on its mutation (catches a check that can't fail).
- `tools/dine test apps --gtk -f '^gd$'` (the milestone rule).
- The iOS release build installs and passes its bundle check (catches a dev-only part leaking).
- `nm` of the headless `.so` and the iOS `.a`: the shell and clipboard natives resolve (catches a
  native left gtk-only).

## Review focus

Naming first (the slots, the host activity family, `ATLPickedFiles`/`atl.picked`, `ATLShell`,
`ATLClipboard`). Then: JNI only in shared glue and host backends; UIKit's thread never waits for an
Android one; each request completes exactly once and nothing reaches an ended app; grants checked
per app; one resolution answer for `resolveActivity` and `startActivity`; AOSP 10 behaviour where
this file says so, quoted from the tag; each check failing on its mutation.

## State

- Frame HEADs (2026-12-05): dine `fcf236c`, dine-atl `247dfabc`, dine-art `bd1d1f4a`; all three
  clean, so no changes snapshot.
- This plan: `/home/liava/.claude/plans/nifty-wondering-codd-of-92e0f69e-84fc-4900-92ba-6f65c89c1f99.md`;
  after :=M7b::T0=:, `/static/projects/mine/dine/notes/M7b-shell-system.md`.
- AOSP 10 `ClipboardService.java` fetched to
  `/tmp/claude-1000/s/926928065339/scratchpad/aosp/ClipboardService.java` (scratch; tasks refetch).

## Review notes

Reviewer round 1 (verdict "fix first"), all 17 findings applied: resolution over every package
with the host family's order and package `atl` components (1); host-first actions per the option
text, not a new question (2); `ui_window_host_view` for the backends' window (3); focus from
`Activity.windowFocus` (4); a synchronous count from `system_clipboard_write` (5); the media pick
is one file, the FOLDER kind dropped (6); `ios build-atl` per task, the modulemap with its first
user (7); share-sheet activities needing a privacy key excluded (8); interim SEND and picker paths
in :=M7b::T4=: (9); `bindService`, any-thread host call, jni deps (10); `PendingIntent.send` (11); the
declared-activity check (12); the request-to-app table and main-thread posting (13);
`resolveType` (14); `toUri` and `openTypedAssetFileDescriptor` (15); citations (16); the
framework suite's focus and unfocus (17). Pre-mortem: :=M7b::T4=: split (D-Bus is :=M7b::T5=:); reasons for every
changed expectation; probe items lldb can't reach move to the start of :=M7b::T6=: and :=M7b::T8=:; phone rows never
read before their own write.
