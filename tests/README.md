<!-- SPDX-License-Identifier: MIT -->
# Tests

Two worlds: the code that runs Android apps (`android-compat`), and Dine itself (`launcher`,
`toolchain`).
Each suite lives in the repo that owns the code it tests; the engine stays here.

| Suite | Lives in | Status |
|---|---|---|
| runtime: ART interpreter + libcore (AOSP ART run-tests, `tools/dine test runtime`); on the phone `corpus.toml`'s `[ios]` list, authored tests, in Dine's VM (`--ios`) | `dine-art/tests/runtime/` | working (Linux; iOS) |
| native: an ATL build's meson tests (`tools/dine test native`, `--gtk`): the loop slot's own test on the poll and glib backends (`tests/loop/loop_test.c`), what `MessageQueue`'s native poll answers once the thread's app has ended (`tests/loop/queue_test.c`), the pointer tracker gtk and uikit share (`tests/loop/pointers_test.c`: ids, action codes, a table that stays right when the app ends a gesture during a delivery) and the device slot's parts (`tests/device/`: the `none` backend, the delivery threads on a fake VM, the test hooks, the shared sensor, vibrator, connectivity, host access and location services on fakes; on gtk only the `desktop-linux` IIO accelerometer on a fake sysfs tree and its location portal against a fake portal on a private bus), the system slot's `none` backend (the clipboard, keystore, wallpaper and push) and its test hooks (`tests/system/`), the failure codes' texts and reports (`tests/shared/failure_test.c`), an app's end on a fake VM (`tests/shared/app_end_test.c`), the shell slot's `none` backend, test hooks, `atl_fd_path` and the picked files' grants and picks (`tests/shell/`), libandroid's sensor, configuration and trace functions (`tests/libandroid/`), and the media slot's `none` backend, its test hooks and test sink, the shared media service's blocking write, static feeder and app end on a fake backend, the shared player service's states and events on a fake backend, the queue of the host's interruptions, the voice mixer gtk and iOS share, and the shared speech service on a fake backend, on gtk also the `desktop-linux` sounds and player on a fake output stream, its audio decoders and extractor on made files, and its speech against a fake speech-dispatcher (`tests/media/`) | `dine-atl/tests/native/` | working (Linux headless, gtk) |
| app-ui: Android apps on ATL and ART as graded scenarios: the headless build over its `-c` (`tools/dine test app-ui`), the headless build for several apps in one process (`--one-process`: the same rows and those with two apps), the gtk build through its debug agent (`--gtk`) and Dine on the phone (`--ios`); one folder per area, its README lists them, with the targets and the format; an exception trace or a missing native in ATL's output fails a row | `dine-atl/tests/app-ui/` | working (Linux headless, gtk; iOS) |
| app-code: `android.*` APIs (ATL's api-impl), JUnit 3 in-VM on the headless build (`tools/dine test app-code`), the gtk one (`--gtk`, on a hidden display), as apps side by side in one VM of the one-process headless build (`--one-vm`) or as apps of one Dine on the phone (`--ios`); one folder per area, its README lists them; a run whose stderr has a line of an app exception that an upcall printed and cleared fails | `dine-atl/tests/app-code/` | working (Linux headless, gtk; iOS) |
| package: install, query and removal through the registry on the headless build (`tools/dine test package`): CLI installs, uninstalls, path and `--package` runs graded on the registry's rows and files, a second app refused; a JUnit suite of `PackageManager` queries over installed fixtures (signatures, uids, `reqFeatures`, resolution across packages, the stored manifest's round trip, an extension's class loading); keystore keys and permission answers cleared at uninstall and at a row-less install, kept by a replace (`KeystoreTest`, `PermissionsTest`); an installer app's sessions and intents, one process each with scripted dialog answers | `dine-atl/tests/package/` | working (Linux headless) |
| apps: real APKs to `onResume` and their log markers, no fatal line, still running after; an expected failure's reason names the app's stop and the stage that owns it, so a run is the ATL port's triage (`tools/dine test apps`, `--gtk`, and in Dine on the phone `--ios`) | `tests/android-compat/apps/` | working (Linux headless, gtk; iOS) |
| launcher: Dine's logic: the edge swipe classifier and which windows of Dine's open in what order, built with swiftc (in `tools/dine test unit`); Dine's own UI on the phone is dine-ui (`tools/dine test dine-ui`: the launcher with the temporary permission reset's menu opened and dismissed, the edge swipes, the apps list, the crash, hung and stuck windows with given values and over apps that fail, hang or stop the VM; no app added yet, :=general-todo::DINE-15=:) | `tests/launcher/`, `tools/py/dine/dineui.py` | working (Linux) for the classifier and the windows; dine-ui on iOS |
| toolchain: what Dine's iOS toolchain built, in Dine on the phone (`tools/dine test toolchain`): the native C++ library `native/dev/hello` and accord's asset catalog, started through Dine's dev control and graded from the syslog | `tests/toolchain/` | working (iOS) |
| probes: measurements behind a design, not graded; :=multi-app::MA0=:: two apps in one host-ART VM, stopping one app's threads (`storm-stop`: 100 times with `art_stop_app`, ends with "ok" or "FAILED"), a thread that waits for a database connection, interrupted and stopped (`wait-sqlite`, `stop-sqlite`), dropping and reloading it (`tests/probes/multi-app/run.sh` builds the probes in every mode; `check` and `all` stop when their check fails; results in `out/probes/multi-app/results/`); speed: interpreter loops, locks, libcore calls, global references, GC, app starts and scrolling a list, before and after a change (`tests/probes/speed/README.md`); memory: what an ended app leaves in malloc (`tests/probes/memory/README.md`) | `tests/probes/` | Linux (host ART); speed and memory also on iOS |

## Where a test goes

Three suites test apps on Dine, each check in the cheapest one that can fail for the right reason:

| Suite | What it checks | Example |
|---|---|---|
| `app-code` | what an app's own Java code gets back from the Android API; no screen, no finger | an alert's button count, the answer to a denied permission |
| `app-ui` | what only a screen, a finger or the system shows of an app: a script drives a test app and reads its log | a drag that scrolls the inner list, a crash that leaves no thread of the app behind |
| `dine-ui` | Dine's own screens and what connects them to an app | the window over an app that crashed, the apps list's swipe |

- Expected values come from Android (its source, its documentation, CTS), never from what ATL prints. A difference is an expected failure that names
  its ticket.
- Each part is tested by itself, and one place holds the connection: on the phone `app-ui`'s `crashes` has each kind of crash with that app alone (on Linux also beside
  another app), dine-ui's `windows`
  has Dine's windows with given values, and dine-ui's `crash` has a real crash that opens its window.
- An area is a topic, and the first folder in `app-code` and `app-ui` (`crashes`, `dialogs`); their READMEs list them. A dine-ui scenario names its area in
  `tools/py/dine/dineui.py`: one of those, or `windows`, `launcher`, `debugger`. `tools/dine test phone <area>` runs an area in all three on the phone.

`tests/harness/` is the engine (`tools/dine test runtime`, `test app-code`, `test apps`, `test package`,
`test app-ui`, `test native`, `test toolchain`).
The runtime suite's corpus is **harvested** (AOSP ART run-tests) with a few authored tests for what
it misses; the apps suite runs other people's APKs; the app-ui, native, app-code, package and
toolchain suites are our own tests.
