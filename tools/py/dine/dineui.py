# SPDX-License-Identifier: MIT
"""`tools/dine test dine-ui`: an app's dine-ui checks as one deterministic run through the debug server. These
tables are what "dine-ui" means; docs point here instead of listing the steps."""

import json
import re
import time
from dataclasses import dataclass, field
from typing import Callable

import uidrive.client

from . import ios, iosdrive
from .dbg import agent, client
from .paths import ROOT, DineError


@dataclass
class Step:
    title: str
    activate: str | None = None  # an element's accessibility action, no touch
    tap: str | None = None      # a finger tap: label, #N or @X,Y
    quick: tuple[str, str, int] | None = None  # taps on two labels in one gesture, ms between them; the first one's tap is a toggle
    drag: tuple[str, str, int] | None = None  # (from, to, ms): a real drag
    back: bool = False
    action: str | None = None  # an accessibility custom action's name
    dbg: tuple[str, dict] | None = None  # a debug server command and its arguments
    control: str | None = None  # a request to Dine's dev control (Dev/DevControl.swift)
    busy: str | None = None     # a regex: a refusal of the control that means not yet, so the request goes out again
    away: float | None = None   # s with Settings in front of the app
    says: str | None = None     # a regex the reply of dbg or control must hold, control's as JSON
    ok: tuple[str, ...] = ()    # regexes that must all show up in the app's syslog
    ui: tuple[str, ...] = ()    # accessibility labels that must all show up, after ok
    gone: tuple[str, ...] = ()  # whole accessibility labels that must all leave the screen, after ui
    fail: tuple[str, ...] = ()  # any of these fails this step, up to the end of the scenario's next step
    timeout: float = 60


@dataclass
class Scenario:
    name: str
    area: str   # what a task that changes it runs: a folder of app-ui and app-code, `windows`, `launcher` or `debugger`
    steps: list[Step]
    needs_clean: bool = False  # starts in a fresh process
    env: dict[str, str] = field(default_factory=dict)  # its launch's; only with needs_clean
    alive: bool = False     # the app must still run afterwards
    quits: bool = False     # the app must be gone afterwards
    fatal: tuple[str, ...] = ()  # the lines of FATAL's kinds that belong to it: each must come


# The app's own log line that says it started; checked after every relaunch.
STARTUP = {"Dine": r"loaded \d+ apps"}
# never part of a passing scenario, whatever its steps wait for, but for its own `fatal`
FATAL = ("UnsatisfiedLinkError", "JNI DETECTED ERROR", "Runtime aborting", "FATAL EXCEPTION",
         "atl: app exception cleared", "atl: app failed: ", "atl: hung: ", "atl: D02 again, ", "atl: no VM: ",
         r"nav: surface \d+x\d+ size constraints (?!2\b)",
         "the navigation stack will not be updated")
TAP = 60  # ms a finger stays down
GONE_WAIT = 5  # s a `gone` label may take to leave
# the launcher's own button: a container left on the screen takes the escape and hides it
BACK = Step("back", back=True, ui=("Add App",))
QUICK = 15  # s; a step's lines come within 2 s on the phone

# iPhone 13 points (390x844 pt; ATL's window is 390x797 from y 47), against EdgeGesture.swift's strips
# and commit distances; the pan counts from ~10 pt in.
LEFT, RIGHT = 5, 385
LEFT_IN = (f"@{LEFT},400", "@100,400", 300)
LEFT_DOWN = (f"@{LEFT},200", f"@{LEFT},330", 300)
LEFT_DOWN_SHORT = (f"@{LEFT},300", f"@{LEFT},370", 700)
RIGHT_IN = (f"@{RIGHT},400", "@300,400", 300)
RIGHT_IN_SHORT = (f"@{RIGHT},400", "@350,400", 500)
RIGHT_DOWN = (f"@{RIGHT},300", f"@{RIGHT},420", 300)
# the activities APK's B excludes 200-540 px of its window's right edge: 114-227 pt on the screen
RIGHT_IN_EXCLUDED = (f"@{RIGHT},170", "@300,170", 300)
SHEET_DOWN = ("@195,67", "@195,800", 300)  # the apps list's sheet, from just under its top (47 pt)

RUN = time.time_ns()  # the pasteboard still holds the last run's copy


def window(event: str, **values) -> str:
    """The dev control's request for one event of Dine's windows."""
    return "window " + json.dumps({"event": event, **values})


def crash_report(run: str) -> str:
    return "code: A01\nsummary: java.lang.IllegalStateException: no ñandú\n\n" + "\n".join(
        f"\tat dev.dine.Example.method(Example.java:{n}) at line {n}" for n in range(1, 61)) + f"\nrun {run}"


def quick_copies(n: int, gap: int) -> list[Step]:
    """Details, then Copy `gap` ms later, in n windows (:=bug-tracker::DINE-23=:)."""
    steps = []
    for i in range(n):
        run = f"{RUN}-{i}"
        steps += [Step(f"quick {i}: a crash", control=window("failed", app="a", name="Notes", code="A01", report=crash_report(run)),
                       ok=("window: open A01 ",), ui=("Details", "Copy"), timeout=QUICK),
                  Step(f"quick {i}: Details and Copy", quick=("Details", "Copy", gap), ui=("Copied",), timeout=QUICK),
                  Step(f"quick {i}: the copy", control="clipboard", says=f"run {run}\""),
                  Step(f"quick {i}: Close", tap="Close", ok=("window: none open",), timeout=QUICK)]
    return steps


def codes(*shown: str) -> str:
    """A regex for the `windows` reply with exactly these windows, the open one first."""
    return r"^\{[^{]*" + "".join(rf'\{{[^{{}}]*"code": "{code}"[^{{}}]*\}}[^{{}}]*' for code in shown) + r"\}$"


def start(name: str, activity: str, title: str) -> str:
    """The dev control's start of a test APK."""
    manifest = ROOT / "dine-atl/tests/app-ui/apks" / name / "AndroidManifest.xml"
    package = re.search(r'package="([^"]+)"', manifest.read_text())[1]
    return iosdrive.start_line(f"dev/{name}.apk", f"{package.replace('.', '/')}/{activity}", title)


def crash(n: int, activity: str) -> str:
    """An activity of the crashes APK in its n-th run, titled so."""
    return start("crashes", activity, f"crash {n}")


HOME = Step("Home", action="Home", ok=("nav: container dismissed home", "nav: launcher root"), ui=("Add App",), timeout=QUICK)
CLOSE = Step("Close", tap="Close", ok=("window: none open",), timeout=QUICK)
NO_WINDOW = Step("no window", control="windows", says=codes())
QUESTION = ("window: open A07 hang isn't responding",)
CRASH = r"atl: app failed: {} dev\.dine\.crashes: "
HUNG = (r"atl: hung: dev\.dine\.hangs input", r"atl: app failed: A07 dev\.dine\.hangs: ")


HANGS_AFTER = 2   # s an input may wait in `hang` and `stuck`; Dine's own limit is longer (watchdog.c)
LIMITS = f"{HANGS_AFTER * 1000},30000"   # no start is to hang in them


VM = Step("the VM", dbg=("wait", {"log_re": ["atl vm ready"], "since": "mark"}))   # a first step: from the launch on
NO_VM = (r"atl: app failed: D03 -: ATL can't be set up in the VM", "atl: no VM: ")


def no_vm(step: str, why: str) -> Scenario:
    """The VM can't be made: DINE_FAIL_VM's step fails."""
    return Scenario(f"no-vm-{step}", "startup", [
        Step("English", control=window("override", language="en")),
        Step("no VM", ok=("window: open D03 Dine can't run apps",), timeout=QUICK,
             ui=("Something Dine needs failed to start. Close Dine and open it again.", "Details", "Close")),
        Step("its report", control="windows", says=rf'"report": "code: D03\\n[^"]*summary: {why}\\n'),
        CLOSE,
        Step("an app", control=start("text", "TextActivity", "text"), ok=("window: open D03 ",), fail=("nav: container shown", "atl app start"),
             timeout=QUICK),
        Step("Close again", tap="Close", ok=("window: none open",), ui=("Add App",), timeout=QUICK),
    ], needs_clean=True, env={"DINE_HOLD_VM": "4", "DINE_FAIL_VM": step}, fatal=(f"atl: app failed: D03 -: {why}", f"atl: no VM: {why}"))


def night(style: str, bits: int) -> Scenario:
    """The appearance changes between the VM's making and the first app's start, in Dine's window only: the agent overrides its style."""
    return Scenario(f"night-{style}", "screen", [
        VM,
        Step(style, dbg=("ui_appearance", {"arg": style})),
        Step("the first app", control=start("screen", "ConfigActivity", "config"), ok=(f"night at the start: own {bits}, system {bits}$",),
             timeout=QUICK),
        Step("the phone's own", dbg=("ui_appearance", {"arg": "system"})),
        HOME,
    ], needs_clean=True)


SCENARIOS = {
    "Dine": [
        Scenario("touch", "input", [
            Step("hello++ by a finger tap", tap="hello++", ok=(r"Dine native: Hello from C\+\+",)),
            # iOS's own pop: the launcher's swipe is off while a dev screen is pushed
            Step("back swipe", drag=("@1,420", "@300,420", 250), ui=("Add App",)),
        ]),
        # no app runs yet; Add App's dialog is only opened: a row added stays in the phone's list (:=general-todo::DINE-15=:)
        Scenario("launcher", "launcher", [
            Step("Add App", tap="Add App", ui=("Name", "Cancel"), timeout=QUICK),
            Step("Cancel", tap="Cancel", ui=("Add App",), gone=("Cancel",), timeout=QUICK),
            # Temporary (:=general-todo::DINE-18=:): only opened; a Reset would delete the phone's stored answers. The
            # confirmation is a popover with no Cancel: a tap below it dismisses it (iPhone 13, default text size).
            Step("More", tap="More", ui=("Reset app permissions",), timeout=QUICK),
            Step("Reset app permissions", tap="Reset app permissions", ui=("Reset app permissions?",), timeout=QUICK),
            Step("dismiss the reset", tap="@195,500", ui=("Add App",), gone=("Reset app permissions?",), timeout=QUICK),
            Step("left edge down", drag=LEFT_DOWN, ok=("nav: swipe left down has no action here",), timeout=QUICK),
            Step("right edge", drag=RIGHT_IN, fail=("nav: swipe right",), timeout=QUICK),
            Step("apps list by the left edge", drag=LEFT_IN, ok=("nav: swipe left inward commits", "nav: apps list shown"),
                 ui=("back to app",), timeout=QUICK),
            # the launcher stays listed under the sheet: only its button's leaving shows the sheet gone
            Step("swipe the list away", drag=SHEET_DOWN, ui=("Add App",), gone=("back to app",), timeout=QUICK),
            # declined while the list's state outlives the sheet
            Step("Recent apps", action="Recent apps", ok=("nav: apps list shown",), ui=("back to app",), timeout=QUICK),
            Step("swipe it away again", drag=SHEET_DOWN, ui=("Add App",), gone=("back to app",), timeout=QUICK),
        ]),
        # The activities APK's A starts B and shows an alert at its third onStop: every move runs on B, A gets
        # only the last Back and Home. Its statics need a fresh process.
        Scenario("gestures", "screen", [
            Step("atl", tap="atl", ui=("activities",), timeout=QUICK),
            Step("activities", tap="activities", ok=("nav: container shown activities", "nav: B onResume", "nav: exclusion left 0 right 1"),
                 timeout=QUICK),
            Step("short Back swipe", drag=RIGHT_IN_SHORT, ok=("nav: swipe right inward cancels",),
                 fail=("nav: B onDestroy",), timeout=QUICK),
            Step("Back swipe over B's excluded span", drag=RIGHT_IN_EXCLUDED, fail=("nav: swipe right", "nav: B onDestroy"),
                 timeout=QUICK),
            Step("short Home swipe", drag=LEFT_DOWN_SHORT, ok=("nav: swipe left down cancels",),
                 fail=("nav: container dismissed",), timeout=QUICK),
            Step("right edge down", drag=RIGHT_DOWN, ok=("nav: swipe right down has no action here",), timeout=QUICK),
            Step("apps list by the left edge", drag=LEFT_IN,
                 ok=("nav: swipe left inward commits", "nav: container dismissed list", "nav: apps list shown"),
                 ui=("back to app",), timeout=QUICK),
            Step("swipe the list away", drag=SHEET_DOWN, ok=("nav: container shown activities", "nav: B onResume"), timeout=QUICK),
            Step("Home by the left edge", drag=LEFT_DOWN,
                 ok=("nav: swipe left down commits", "nav: container dismissed home", "nav: launcher root"),
                 ui=("Add App",), timeout=QUICK),
            Step("apps list from the launcher", drag=LEFT_IN, ok=("nav: apps list shown",), ui=("back to app",),
                 timeout=QUICK),
            Step("back to app", tap="back to app", ok=("nav: container shown activities", "nav: B onResume"), timeout=QUICK),
            Step("Recent apps", action="Recent apps", ok=("nav: container dismissed list", "nav: apps list shown"),
                 ui=("back to app",), timeout=QUICK),
            Step("back to app again", tap="back to app", ok=("nav: container shown activities",), timeout=QUICK),
            Step("Home", action="Home", ok=("nav: container dismissed home", "nav: launcher root"), ui=("Add App",),
                 timeout=QUICK),
            Step("atl again", tap="atl", ui=("activities",), timeout=QUICK),
            Step("its tile again", tap="activities",
                 ok=("nav: activities runs already: front", "nav: container shown activities", "nav: B onResume"), timeout=QUICK),
            Step("Back by the right edge", drag=RIGHT_IN,
                 ok=("nav: swipe right inward commits", "nav: B onDestroy", "nav: A onResume"), timeout=QUICK),
            # where it leaves the launcher: :=general-todo::DINE-16=:
            Step("Back on the task root", action="Back", ok=("nav: A onStop", "nav: container dismissed back"), timeout=QUICK),
            Step("atl for isolation", tap="atl", ui=("isolation",), timeout=QUICK),
            # it ends by itself, and its exit leaves the atl screen up
            Step("isolation", tap="isolation", ok=("nav: container dismissed exit",), ui=("isolation",), timeout=QUICK),
            Step("activities from the atl screen", tap="activities", ok=("nav: activities runs already: front", "nav: container shown activities"),
                 timeout=QUICK),
            # A's third onStop: its list shows at the next front
            Step("Home", action="Home", ok=("nav: A onStop", "nav: launcher root"), ui=("Add App",), timeout=QUICK),
            Step("atl for A's list", tap="atl", ui=("activities",), timeout=QUICK),
            Step("its tile: A's list", tap="activities",
                 ok=("nav: activities runs already: front", "nav: container shown activities", "dialog: presented"), timeout=QUICK),
            # :=general-todo::DINE-16=:'s trap: a path change during the dismissal of a container with an alert over it
            Step("Home with the alert up", action="Home", ok=("nav: container dismissed home", "nav: launcher root"),
                 ui=("Add App",), timeout=QUICK),
        ], needs_clean=True),
        # Dine's own windows with given values, over the activities APK's B: its Back swipe is the touch that must not
        # reach the app under them.
        Scenario("windows", "windows", [
            Step("atl", tap="atl", ui=("activities",), timeout=QUICK),
            Step("activities", tap="activities", ok=("nav: container shown activities", "nav: B onResume"), timeout=QUICK),
            Step("English", control=window("override", language="en")),
            Step("a crash", control=window("failed", app="a", name="Notes", code="A01", report=crash_report(str(RUN))),
                 ok=("window: open A01 Notes has stopped",),
                 ui=("Notes has stopped", "The app closed because of an error.", "A01", "Details", "Copy", "Close"),
                 timeout=QUICK),
            # under the black window that blanks the phone between tests (level 3000)
            Step("above the app, key", dbg=("ui_windows", {}), says=r"level 2500 ctx \d+ key 0,0 390x844"),
            Step("Back swipe on it", drag=RIGHT_IN, fail=("nav: swipe", "nav: B onDestroy"), ui=("Notes has stopped",),
                 timeout=QUICK),
            Step("tap beside it", tap="@195,100", fail=("window: (A01|open|none)",), ui=("Notes has stopped",), timeout=QUICK),
            Step("a hung app waits", control=window("hung", app="b", name="Maps"), timeout=QUICK),
            Step("out of memory in the back: none", control=window("failed", app="c", code="A02", front=False)),
            Step("a hung app in the back: none", control=window("hung", app="c", front=False)),
            Step("another crash waits", control=window("failed", app="d", name="Mail", code="A04", front=False)),
            Step("the first app again: none", control=window("failed", app="a", code="A05")),
            Step("the queue", control="windows", says=codes("A01", "A07", "A04")),
            Step("Details", tap="Details", ui=("Close",), timeout=QUICK),
            Step("the report", dbg=("ui_ls", {}), says=r"Details = code: A01\n(.*\n)*.*IllegalStateException: no ñandú"),
            Step("Copy", tap="Copy", ui=("Copied",), timeout=QUICK),
            Step("the copy", control="clipboard", says=f"IllegalStateException: no ñandú.*run {RUN}"),
            Step("Close", tap="Close", ok=("window: A01 answered Close", "window: open A07 Maps isn't responding"),
                 ui=("You can wait for the app or close it.", "Wait", "Close"), gone=("Copy", "Details"), timeout=QUICK),
            Step("Wait", tap="Wait", ok=("control: window wait b", "window: open A04 Mail has stopped"),
                 fail=("control: window close",), timeout=QUICK),
            Step("the VM stuck", control=window("stuck"), ok=("window: open D01 Dine isn't responding",),
                 ui=("Quit Dine", "Wait"), timeout=QUICK),
            Step("the crash waits", control="windows", says=codes("D01", "A04")),
            Step("the VM answers", control=window("vm-answered"), ok=("window: open A04 Mail has stopped",),
                 ui=("Mail has stopped",), gone=("Quit Dine",), timeout=QUICK),
            Step("Close the last", tap="Close", ok=("window: A04 answered Close", "window: none open"),
                 timeout=QUICK),
            Step("Back swipe reaches the app again", drag=RIGHT_IN,
                 ok=("nav: swipe right inward commits", "nav: B onDestroy", "nav: A onResume"), timeout=QUICK),
            Step("a start that hangs", control=window("hung", app="b", name="Maps", starting=True),
                 ok=("window: open A08 Maps isn't responding",), timeout=QUICK),
            Step("Close it", tap="Close", ok=("control: window close b", "window: none open"),
                 fail=("control: window wait",), timeout=QUICK),
            Step("hung again", control=window("hung", app="b", name="Maps"), ok=("window: open A07 ",), timeout=QUICK),
            Step("it answers", control=window("answered", app="b"), ok=("window: none open",),
                 timeout=QUICK),
            Step("hung once more", control=window("hung", app="b", name="Maps"), ok=("window: open A07 ",), timeout=QUICK),
            Step("and it crashes", control=window("failed", app="b", name="Maps", code="A01"), timeout=QUICK),
            Step("the crash waits behind the question", control="windows", says=codes("A07", "A01")),
            Step("the question goes with the app", control=window("answered", app="b"), ok=("window: open A01 Maps has stopped",), timeout=QUICK),
            CLOSE,
            *quick_copies(10, 200),
            Step("stuck again", control=window("stuck"), ok=("window: open D01 ",), timeout=QUICK),
            Step("Quit", tap="Quit Dine", ok=("control: window quit", "window: none open"), timeout=QUICK),
            Step("a report that is gone", control=window("outside", path="/no/report.txt"),
                 ok=("window: open D02 Error in Dine",), ui=("Details",), timeout=QUICK),
            Step("says why", control="windows", says=r'"report": "[^"]+'),
            Step("Close it too", tap="Close", ok=("window: none open",), timeout=QUICK),
            Step("Spanish", control=window("override", language="es")),
            Step("a crash in Spanish", control=window("failed", app="a", name="Notas", code="A01", report=crash_report(str(RUN))),
                 ok=("window: open A01 Notas se ha detenido",),
                 ui=("La aplicación se ha cerrado debido a un error.", "Detalles", "Copiar", "Cerrar"), timeout=QUICK),
            Step("Cerrar", tap="Cerrar", ok=("window: none open",), timeout=QUICK),
            Step("stuck in Spanish", control=window("stuck"), ok=("window: open D01 Dine no responde",),
                 ui=("Salir de Dine", "Esperar"), timeout=QUICK),
            Step("Esperar", tap="Esperar", ok=("window: D01 answered Esperar", "window: none open"), timeout=QUICK),
            Step("the VM answers after it", control=window("vm-answered")),   # else the window comes back
            Step("English again", control=window("override", language="en")),
            Step("Home", action="Home", ok=("nav: container dismissed home", "nav: launcher root"), ui=("Add App",),
                 timeout=QUICK),
            Step("a crash over the launcher", control=window("failed", app="a", name="Notes", code="A01"),
                 ok=("window: open A01 ",), timeout=QUICK),
            # its container and its alert go on the window with the apps, not on the key one
            Step("an app starts under it", control=iosdrive.start_line("dev/dialogs.apk", "dev/dine/dialogs/LateActivity", "dialogs"),
                 ok=("nav: container shown dialogs", 'dialog: presented "Late test"'), ui=("Notes has stopped",)),
            Step("Close: the app's alert", tap="Close", ok=("window: none open",), ui=("Late test", "Later"), timeout=QUICK),
            Step("the phone's language", control=window("override")),
            Step("the alert's button", tap="Later", ok=("nav: app ended dialogs 0", "nav: container dismissed exit"), ui=("Add App",),
                 timeout=QUICK),
        ], needs_clean=True),
        # A tap on the tile of an app that is still ending. Its spinner shows until the last run is over.
        Scenario("again", "exits", [
            Step("an app", control=start("exits", "AgainActivity", "exits"), ok=("nav: container shown exits", "ends ready"), ui=("hook four seconds",)),
            Step("its long end", tap="hook four seconds", ok=("nav: app ending exits",), timeout=QUICK),
            Step("its tile", control=start("exits", "AgainActivity", "exits 2"),
                 ok=("nav: container shown exits 2", "nav: spinner shown exits 2"), ui=("Starting exits 2",), timeout=QUICK),
            Step("it starts", control="apps", ok=("nav: app ended exits 3", "ends again run 2 rows 2"), ui=("finish",)),
            Step("only after the last run", dbg=("log", {"op": "grep", "pattern": "ends hook done|nav: app ended exits 3|ends again run 2", "text": True, "src": ["syslog"], "n": 20}),
                 says=r"(?s)ends hook done.*nav: app ended exits 3.*ends again run 2"),
            Step("once more", control=start("exits", "AgainActivity", "exits 2"), ok=("nav: exits 2 runs already",), timeout=QUICK),
            Step("the end", tap="finish", ok=("nav: app ended exits 2 0", "nav: container dismissed exit"), ui=("Add App",), timeout=QUICK),
        ], needs_clean=True),
        # An app that ended under an alert which is still coming in: its container covers the launcher until that has.
        Scenario("start-under-alert", "exits", [
            Step("an app", control=start("exits", "AgainActivity", "exits"), ok=("nav: container shown exits", "ends ready"), ui=("end under a new alert",)),
            Step("its end", tap="end under a new alert"),
            Step("the next app", control=start("bystander", "MainActivity", "bystander"), busy="is in front", says='"covered": true',
                 ok=("nav: container shown bystander", "watch ready"), ui=("go",), gone=("Left open",), timeout=QUICK),
            HOME,
        ], needs_clean=True),
        # Its last run never ends: the new one gives up, and starts once that is over.
        Scenario("again-never", "exits", [
            Step("English", control=window("override", language="en")),
            Step("the watch app", control=start("bystander", "MainActivity", "watch"), ok=("nav: container shown watch", "watch ready")),
            HOME,
            Step("an app", control=start("exits", "AgainActivity", "exits"), ok=("nav: container shown exits", "ends ready"), ui=("crash held",)),
            Step("its held end", tap="crash held", ok=("nav: app ending exits", "window: open A01 exits has stopped"), timeout=QUICK),
            CLOSE,
            Step("its tile", control=start("exits", "AgainActivity", "exits 2"), ok=("nav: container shown exits 2", "window: open A11 exits 2 couldn't be started"),
                 ui=("Close",), timeout=40),
            CLOSE,
            Step("its entry", control="apps", says=r'^(?!.*"stopped".*"stopped").*"dev/exits\.apk"[^}]*"stopped": "A11"'),
            Step("the watch app again", control="restore dev/bystander.apk", ok=("nav: container shown watch",), ui=("unblock",), timeout=QUICK),
            Step("the end goes on", tap="unblock", ok=("nav: app ended exits 10",), timeout=QUICK),
            Step("still the one entry", control="apps", says=r'^(?!.*"stopped".*"stopped").*"dev/exits\.apk"[^}]*"stopped": "A11"'),
            HOME,
            Step("its tile again", control=start("exits", "AgainActivity", "exits 3"), ok=("nav: container shown exits 3", "ends again run 2 rows 2"), ui=("finish",)),
            Step("no stopped entry", control="apps", says=r'^(?!.*"stopped": ")'),
            Step("the end", tap="finish", ok=("nav: app ended exits 3 0", "nav: container dismissed exit"), ui=("Add App",), timeout=QUICK),
        ], needs_clean=True, fatal=(r"atl: app failed: A01 dev\.dine\.exits: .*with its end held", "FATAL EXCEPTION: ", r"atl: app failed: A11 ")),
        # An app that crashes, on the screen and in the back; the watch app goes on. Which failure opens a window is WindowPolicy's
        # (tests/launcher/window_queue_test.swift), what an open window does `windows`'.
        Scenario("crash", "crashes", [
            Step("English", control=window("override", language="en")),
            Step("the watch app", control=start("bystander", "MainActivity", "bystander"),
                 ok=("nav: container shown bystander", "watch ready")),
            HOME,
            Step("a crash on the screen", control=crash(1, "CreateActivity"), ok=("window: open A01 crash 1 has stopped",),
                 ui=("The app closed because of an error.", "Details", "Copy", "Close")),
            Step("its report", control="windows", says=r'"report": "[^"]*IllegalStateException: crash in onCreate'),
            CLOSE,
            Step("one for the back", control=crash(2, "BackActivity"), ok=("nav: container shown crash 2", 'dialog: presented "Crash test"')),
            HOME,
            Step("the watch app again", control="restore dev/bystander.apk", ok=("nav: container shown bystander",), ui=("go",), timeout=QUICK),
            Step("a crash in the back", tap="go", ok=("window: open A01 crash 2 has stopped",), fail=("nav: container dismissed",),
                 ui=("crash 2 has stopped",), timeout=QUICK),
            CLOSE,
            Step("the watch app goes on", tap="net", ok=("watch event 1 available",), timeout=QUICK),
            HOME,
            # Navigation.swift tells the window whether the app was on the screen: only this kind shows a wrong answer
            Step("one for the memory", control=crash(3, "StopMemoryActivity"), ok=("nav: container shown crash 3", "crash waits for a stop")),
            HOME,
            Step("out of memory in the back", ok=("nav: app ended crash 3 10",), fail=("window: open",), timeout=30),
            NO_WINDOW,
            # one entry, its last run's
            Step("the stopped app", control="apps", says=r'^(?!.*"stopped".*"stopped").*"dev/crashes\.apk"[^}]*"stopped": "A02"'),
            # its own handler ends it: told in a dev build only
            Step("a stopped app's tile", control=crash(4, "OwnExitActivity"), ok=("nav: container shown crash 4", "window: open A03 crash 4 has stopped")),
            Step("its entry again", control="apps", says=r'^(?!.*"stopped".*"stopped").*"dev/crashes\.apk"[^}]*"stopped": "A03"'),
            Step("once more under its window", control=crash(5, "PostActivity"), ok=("nav: app ended crash 5 10",)),
            Step("a window for each run", control="windows", says=codes("A03", "A01")),
            Step("Close the first", tap="Close", ok=("window: open A01 crash 5 has stopped",), timeout=QUICK),
            Step("Close", tap="Close", ok=("window: none open",), ui=("Add App",), timeout=QUICK),
        ], needs_clean=True, fatal=(
            CRASH.format("A01") + ".*crash in onCreate", CRASH.format("A01") + ".*crash in the back", CRASH.format("A01") + ".*crash in a posted Runnable",
            CRASH.format("A02"), CRASH.format("A03"), "FATAL EXCEPTION: ")),
        # A thread of no app fails again and again beside an app: told once, and the app goes on.
        Scenario("outside", "crashes", [
            Step("English", control=window("override", language="en")),
            Step("an app with failures of no app", control=start("crashes-native", "EndsActivity", "fail"), ok=("nav: container shown fail", "fail ready ends")),
            Step("eight of the like", tap="outside", ok=("window: open D02 Error in Dine",), timeout=QUICK),
            Step("one window", control="windows", says=codes("D02")),
            CLOSE,
            Step("the app goes on", tap="alive", ok=("fail alive",), timeout=QUICK),
            HOME,
        ], needs_clean=True, fatal=("FATAL EXCEPTION: ", r"atl: app failed: D02 -: .*in a delivery", r"atl: D02 again, [248] times: .*in a delivery")),
        # An app that hangs. Time with Dine off the screen doesn't count, whether iOS suspends it or not.
        Scenario("hang", "hangs", [
            Step("English", control=window("override", language="en")),
            Step("one that hangs and crashes", control=start("hangs", "MainActivity", "hang 1"), ok=("nav: container shown hang 1", "hang ready")),
            Step("its question", tap="hang, crash", ok=("window: open A07 hang 1 isn't responding",), timeout=QUICK),
            Step("the question goes with the app", ok=("window: open A01 hang 1 has stopped",), ui=("hang 1 has stopped",), timeout=QUICK),
            CLOSE,
            Step("an app that hangs", control=start("hangs", "MainActivity", "hang"), ok=("nav: container shown hang", "hang ready")),
            Step("for a while", tap="hang a while", ok=QUESTION, ui=("Wait", "Close"), timeout=QUICK),
            Step("it answers", ok=("hang went on", "window: none open"), timeout=QUICK),
            Step("for good", tap="hang", ok=("hang in a click",), timeout=QUICK),
            Step("away", away=2 * HANGS_AFTER, fail=("atl: hung: ",)),
            Step("no question while away", control="windows", says=codes()),
            Step("the question after the return", ok=QUESTION, timeout=QUICK),
            Step("Wait", tap="Wait", ok=("window: A07 answered Wait", "window: none open"), timeout=QUICK),
            Step("not suspended", control="stay"),
            Step("away again", away=2 * HANGS_AFTER, fail=("atl: hung: ",)),
            Step("still no question", control="windows", says=codes()),
            Step("the question again", ok=QUESTION, timeout=QUICK),
            Step("Close it", tap="Close", ok=("window: A07 answered Close", "nav: app ended hang 10"), timeout=30),
            Step("its report: where it hung", control="reports",
                 says=r"code: A07\\n[^\"]*\\nmain \([^\"]*\\n\\tat dev\.dine\.hangs\.Hang\.here\((?!.*\"text\": )"),   # of the newest report, the last one
            NO_WINDOW,
            Step("it left the list", control="apps", says=r"^(?!.*dev/hangs\.apk)", ui=("Add App",)),
        ], needs_clean=True, env={"ATL_WATCH_LIMITS": LIMITS}, fatal=(
            r"atl: app failed: A01 dev\.dine\.hangs: .*crash beside a hang", "FATAL EXCEPTION: ", *HUNG)),
        # the VM is held for 9 s, and the app hangs on after that
        Scenario("stuck", "hangs", [
            Step("English", control=window("override", language="en")),
            Step("hang", control=start("hangs", "MainActivity", "hang"), ok=("nav: container shown hang", "hang ready")),
            Step("the VM stuck", tap="hold collection", ok=("window: open D01 Dine isn't responding",), ui=("Quit Dine", "Wait"), timeout=QUICK),
            Step("Wait", tap="Wait", ok=("window: D01 answered Wait", "window: none open"), timeout=QUICK),
            Step("the VM answers, the app doesn't", ok=("atl: vm answers", *QUESTION), fail=("window: open D01",), timeout=30),
            Step("Close", tap="Close", ok=("window: A07 answered Close", "nav: app ended hang 10"), ui=("Add App",), timeout=30),
        ], needs_clean=True, env={"ATL_WATCH_LIMITS": LIMITS}, fatal=(r"atl: app failed: D01 -: the VM hasn't answered", *HUNG)),
        *(no_vm(step, why) for step, why in (("options", "the VM's options can't be made"), ("setup", "ATL can't be set up in the VM"))),
        Scenario("no-vm-waiting", "startup", [
            Step("English", control=window("override", language="en")),
            Step("an app before the VM", control=start("text", "TextActivity", "text"), ok=("nav: container shown text",), timeout=QUICK),
            Step("in the back", control="minimize", ok=("nav: container dismissed home",), timeout=QUICK),
            Step("a second", control=start("dialogs", "LateActivity", "late"), ok=("nav: container shown late",), timeout=QUICK),
            Step("closed", control="close dev/dialogs.apk", ok=("nav: app ending late", "nav: container dismissed exit"), timeout=QUICK),
            Step("a third", control=start("bystander", "MainActivity", "bystander"), ok=("nav: container shown bystander",), timeout=QUICK),
            Step("no VM", ok=("window: open D03 ", "nav: app ended text 0", "nav: app ended late 0", "nav: app ended bystander 0"), timeout=QUICK),
            Step("one window", control="windows", says=codes("D03")),
            Step("Close", tap="Close", ok=("window: none open",), ui=("Add App",), timeout=QUICK),
        ], needs_clean=True, env={"DINE_HOLD_VM": "15", "DINE_FAIL_VM": "setup"}, fatal=NO_VM),
        Scenario("no-thread", "startup", [
            VM,
            Step("English", control=window("override", language="en")),
            Step("an app", control=start("text", "TextActivity", "text"), ok=("window: open A10 ", "nav: app ended text 1"), timeout=QUICK),
            Step("Close", tap="Close", ok=("window: none open",), ui=("Add App",), timeout=QUICK),
        ], needs_clean=True, env={"DINE_FAIL_VM": "app-thread"}, fatal=(r"atl: app failed: A10 ",)),
        # a failure on a thread of no app, before any app
        Scenario("outside-early", "startup", [
            VM,
            Step("English", control=window("override", language="en")),
            Step("a thread throws", control="throw", ok=("window: open D02 Error in Dine",), ui=("Details", "Close"), timeout=QUICK),
            Step("Close", tap="Close", ok=("window: none open",), ui=("Add App",), timeout=QUICK),
        ], needs_clean=True, fatal=("FATAL EXCEPTION: ", r"atl: app failed: D02 -: .*thrown by the dev control")),
        *(night(style, bits) for style, bits in (("dark", 32), ("light", 16))),
        # held for 20 s
        Scenario("stuck-quits", "hangs", [
            Step("English", control=window("override", language="en")),
            Step("hang", control=start("hangs", "MainActivity", "hang"),
                 ok=("nav: container shown hang", "hang ready")),
            Step("the VM stuck", tap="hold long", ok=("window: open D01 ",), timeout=QUICK),
            Step("its report", control="reports", says=r"code: D01\\n"),
            Step("Wait", tap="Wait", ok=("window: D01 answered Wait",), timeout=QUICK),
            Step("the window again", ok=("window: open D01 ",), timeout=QUICK),
            Step("no answer", ok=("window: D01 unanswered", "nav: Dine quits: the VM is stuck"), timeout=QUICK),
        ], needs_clean=True, env={"ATL_WATCH_LIMITS": LIMITS, "DINE_STUCK_LIMIT": "5"}, quits=True, fatal=(r"atl: app failed: D01 -: the VM hasn't answered",)),
        # last, in a process of its own: the server's lldb on the running app
        Scenario("lldb", "debugger", [
            Step("attach", dbg=("attach", {}), says="attached to pid", timeout=120),
            Step("breakpoint", dbg=("bp", {"op": "add", "spec": "HelloView.swift:23", "once": True}),
                 says=r"breakpoint \d+: .*HelloView\.swift:23"),
            Step("continue", dbg=("continue", {}), says="running"),
            Step("hello++", activate="hello++"),
            Step("stop", dbg=("wait", {"at": "HelloView.swift:23"}), says="matched --stop"),
            # C: a Swift expression needs the system symbols of the phone's iOS (`ios symbols`)
            Step("expression", dbg=("exec", {"expr": "(const char *)dine_hello()", "lang": "c"}), says=r"Hello from C\+\+",
                 timeout=90),
            Step("continue from it", dbg=("continue", {}), says="running"),
            Step("detach", dbg=("detach", {}), says="detached"),
            BACK,
        ], needs_clean=True, alive=True),
    ],
}


def listing(app: str) -> str:
    lines = []
    for sc in table(app):
        flags = [f for f, on in (("fresh process", sc.needs_clean), ("app stays up", sc.alive), ("app quits", sc.quits)) if on]
        lines.append(f"{sc.name} [{sc.area}]" + (f" ({', '.join(flags)})" if flags else ""))
        for st in sc.steps:
            what = " ".join((st.dbg[0], *map(str, st.dbg[1].values()))) if st.dbg else \
                f"control {st.control}" if st.control else f"activate {st.activate!r}" if st.activate else \
                f"tap {st.tap!r}" if st.tap else f"drag {st.drag[0]!r} to {st.drag[1]!r} in {st.drag[2]} ms" if st.drag else \
                f"tap {st.quick[0]!r}, {st.quick[1]!r} {st.quick[2]} ms later" if st.quick else \
                f"action {st.action!r}" if st.action else f"away {st.away:g} s" if st.away else "back" if st.back else st.title
            lines.append(f"  {what}" + (f"; wait for {', '.join(st.ok)}" if st.ok else "")
                         + (f"; shows {', '.join(map(repr, st.ui))}" if st.ui else "")
                         + (f"; gone {', '.join(map(repr, st.gone))}" if st.gone else "")
                         + (f"; never {', '.join(st.fail)}" if st.fail else ""))
    return "\n".join(lines)


def table(app: str) -> list[Scenario]:
    if app not in SCENARIOS or app not in STARTUP:
        raise DineError(f"no dine-ui checks for {app} in {__file__}")
    return SCENARIOS[app]


def pick(scenarios: list[Scenario], names: list[str]) -> list[Scenario]:
    """Those of these names and areas, in table order; no names: all."""
    known = {n for sc in scenarios for n in (sc.name, sc.area)}
    if unknown := [n for n in names if n not in known]:
        raise DineError(f"no dine-ui scenario or area {', '.join(unknown)}; there are: {', '.join(sc.name for sc in scenarios)}; "
                        f"areas: {', '.join(sorted({sc.area for sc in scenarios}))}")
    return [sc for sc in scenarios if not names or sc.name in names or sc.area in names]


def listed(text: str) -> list[str]:
    """The labels of a `ui ls` reply (`#N label`, `#N label = value`; a label's further lines follow it)."""
    labels: list[str] = []
    for line in text.splitlines():
        if m := re.match(r"#\d+ (.*?)(?: = .*)?$", line):
            labels.append(m[1])
        elif labels:
            labels[-1] += "\n" + line
    return labels


def gone_problem(label: str) -> str | None:
    """None once a listing that shows a screen lacks the label; an empty or failed listing proves nothing."""
    deadline = time.monotonic() + GONE_WAIT
    while True:
        resp = client.call("ui_ls", {}, timeout=10)
        labels = [] if resp["code"] else listed(resp["text"])
        if labels and label not in labels:
            return None
        if time.monotonic() > deadline:
            return f"{label!r} is still on screen" if labels else f"no screen to read: {resp['text']}"
        time.sleep(0.25)


def fail_hit(text: str, fail: tuple[str, ...]) -> str | None:
    lines = text.splitlines()
    return next((f for f in fail if any(line.startswith(f"matched --log-re {f!r}") for line in lines)), None)


def logged(patterns: tuple[str, ...], since: int) -> str | None:
    """The first of the patterns the app's syslog shows after `since`, with its line."""
    for pattern in patterns:
        resp = client.call("log", {"op": "grep", "pattern": pattern, "since": since, "src": ["syslog"],
                                   "text": True, "n": 1})
        head, _, rest = resp["text"].partition("\n")
        if not head.startswith("0 matches"):
            return f"{pattern!r}: {rest.partition(chr(10))[0]}"
    return None


def fatal_problem(since: int, pid: int, own: tuple[str, ...]) -> str | None:
    """The first line of FATAL's kinds that `pid` logged after `since` and that isn't one of `own`, else one of `own` that didn't come."""
    any_of = "|".join(f"(?:{p})" for p in FATAL)
    resp = client.call("log", {"op": "grep", "pattern": any_of, "since": since, "src": ["syslog"], "pid": pid, "text": True, "n": 1000}, max_lines=1001)
    if resp["code"]:
        return f"no look at the log: {resp['text']}"
    lines = [line for line in resp["text"].splitlines()[1:] if re.search(any_of, line, re.I)]
    for line in lines:
        if not any(re.search(p, line) for p in own):
            return f"{next(p for p in FATAL if re.search(p, line, re.I))!r}: {line}"
    return next((f"no line {p!r}" for p in own if not any(re.search(p, line) for line in lines)), None)


def tap_quickly(first: str, second: str, gap: int) -> dict:
    """Taps `first`, and `second` `gap` ms after the lift, where it is by then: read with `first` tapped and tapped back."""
    screen = agent.screen_size(agent.request("windows")["windows"])

    def place(label: str) -> tuple[int, int]:
        reply = agent.request("ls")
        frames = [f for (_, name), f in zip(agent.labels_of(reply), agent.frames_of(reply)) if name == label]
        if not frames:
            raise agent.CmdError(f"no {label!r} on screen: {agent.screen(agent.labels_of(reply))}")
        return agent.centre(label, min(frames, key=lambda f: f[1]), screen)   # the open report has its button's label, below it
    closed = place(first), place(second)
    x1, y1 = closed[0]
    if (resp := client.call("ui_tap", {"arg": f"@{x1},{y1}"}, timeout=30))["code"]:
        return resp
    (xb, yb), (x2, y2) = place(first), place(second)
    if (resp := client.call("ui_tap", {"arg": f"@{xb},{yb}"}, timeout=30))["code"]:
        return resp
    if (back := (place(first), place(second))) != closed:
        return {"code": 1, "text": f"{first} and {second} are at {back} after a second tap on {first}, were at {closed}"}
    client.call("note", {"kind": "dine-ui", "text": f"{first}, {second}", "mark": True})
    agent.request(uidrive.client.gesture_line([[(x1, y1, 0), (x1, y1, TAP)], [(x2, y2, TAP + gap), (x2, y2, 2 * TAP + gap)]]))
    return {"code": 0, "text": ""}


def asked(st: Step, out) -> dict:
    """The control's reply to the step's request."""
    deadline = time.monotonic() + st.timeout
    while True:
        try:
            return iosdrive.send(st.control, 10, iosdrive.control, out, lambda: None)
        except iosdrive.CmdError as e:
            if not st.busy or not re.search(st.busy, str(e)) or time.monotonic() > deadline:
                raise
        time.sleep(0.02)


def gone(app: str, pid: int) -> bool:
    """Whether the process ends within GONE_WAIT."""
    deadline = time.monotonic() + GONE_WAIT
    while any(p["pid"] == pid for p in ios.processes(app)):
        if time.monotonic() > deadline:
            return False
        time.sleep(0.25)
    return True


def run(app: str, names: list[str], relaunch: Callable[[dict[str, str]], int], out=print) -> int:
    """relaunch takes the variables of the launch. It runs before the first scenario and before one that needs a fresh process or other variables;
    exit 1 at the first failure."""
    debugged: list[tuple[str, dict]] = []
    try:
        return _run(app, names, relaunch, out, debugged)
    finally:
        # a failure in between would leave the app stopped, the next relaunch refused and the breakpoint set
        for cmd, args in debugged:
            client.call(cmd, args)


def _run(app: str, names: list[str], relaunch: Callable[[dict[str, str]], int], out, debugged: list[tuple[str, dict]]) -> int:
    scenarios = table(app)
    chosen = pick(scenarios, names)
    begin = time.monotonic()
    pid, ran, env = None, False, {}
    for sc in chosen:
        if pid is None or (sc.needs_clean and ran) or sc.env != env:
            t = time.monotonic()
            start = client.call("status")["cursor"]   # what goes wrong as Dine opens is this scenario's
            pid, ran, env = relaunch(sc.env), False, sc.env
            resp = client.call("wait", {"log_re": [STARTUP[app]], "since": "mark"}, timeout=30)
            if resp["code"]:
                out(f"relaunch: FAILED waiting for {STARTUP[app]!r}\n{resp['text']}")
                return 1
            out(f"relaunched {app} pid {pid} ({time.monotonic() - t:.1f} s)")
        else:
            start = client.call("status")["cursor"]
        carried: tuple[Step, int] | None = None  # the last step's forbidden lines, from its start
        for st in sc.steps:
            t = time.monotonic()
            step_start = client.call("status")["cursor"]
            if st.tap or st.drag or st.quick:
                try:
                    problem = iosdrive.settle(lambda: iosdrive.send("settled", 10, iosdrive.control, out, lambda: None), iosdrive.SETTLES)
                except (iosdrive.CmdError, iosdrive.Down) as e:
                    problem = str(e)
                if problem:
                    out(f"{sc.name}: {st.title}: FAILED: {problem}")
                    return 1
            if st.dbg:
                if st.dbg[0] == "attach":
                    debugged.append(("detach", {}))
                resp = client.call(*st.dbg, timeout=st.timeout)
                if resp["code"] or (st.says and not re.search(st.says, resp["text"])):
                    out(f"{sc.name}: {st.title}: FAILED\n{resp['text']}")
                    return 1
                if set_at := re.match(r"breakpoint (\d+):", resp["text"]):
                    debugged.append(("bp", {"op": "rm", "spec": set_at[1]}))
                if st.dbg[0] == "detach":
                    debugged.clear()   # a one-shot breakpoint went at its stop
            elif st.control:
                client.call("note", {"kind": "dine-ui", "text": st.title, "mark": True})
                try:
                    reply = json.dumps(asked(st, out), ensure_ascii=False, sort_keys=True)
                except (iosdrive.CmdError, iosdrive.Down) as e:
                    out(f"{sc.name}: {st.title}: FAILED: {e}")
                    return 1
                if st.says and not re.search(st.says, reply):
                    out(f"{sc.name}: {st.title}: FAILED: no {st.says!r} in\n{reply}")
                    return 1
            elif st.activate or st.tap or st.drag or st.back or st.action:
                resp = client.call("ui_activate", {"arg": st.activate}, timeout=30) if st.activate else \
                    client.call("ui_tap", {"arg": st.tap}, timeout=30) if st.tap else \
                    client.call("ui_drag", {"arg": st.drag[0], "text": st.drag[1], "ms": st.drag[2]},
                                timeout=30 + st.drag[2] / 1000) if st.drag else \
                    client.call("ui_action", {"arg": st.action}, timeout=30) if st.action else \
                    client.call("ui_back", {}, timeout=30)
                if resp["code"]:
                    out(f"{sc.name}: {st.title}: FAILED\n{resp['text']}")
                    return 1
            elif st.quick:
                try:
                    resp = tap_quickly(*st.quick)
                except (agent.CmdError, agent.AgentDown) as e:
                    resp = {"code": 1, "text": str(e)}
                if resp["code"]:
                    out(f"{sc.name}: {st.title}: FAILED\n{resp['text']}")
                    return 1
            elif st.away:
                client.call("note", {"kind": "dine-ui", "text": st.title, "mark": True})
                ios.away(app, st.away)
            else:
                # it waits for what earlier steps set off: lines from before it would match too early
                client.call("note", {"kind": "dine-ui", "text": st.title, "mark": True})
            for ok in st.ok:
                resp = client.call("wait", {"log_re": [ok, *st.fail], "since": "mark"}, timeout=st.timeout)
                hit = fail_hit(resp["text"], st.fail)
                if resp["code"] or hit:
                    out(f"{sc.name}: {st.title}: FAILED" + (f" ({hit})" if hit else f" waiting for {ok!r}")
                        + f"\n{resp['text']}")
                    return 1
            for label in st.ui:
                resp = client.call("wait", {"ui": [label]}, timeout=st.timeout)
                if resp["code"]:
                    out(f"{sc.name}: {st.title}: FAILED waiting for {label!r} on screen\n{resp['text']}")
                    return 1
            for label in st.gone:
                if problem := gone_problem(label):
                    out(f"{sc.name}: {st.title}: FAILED: {problem}")
                    return 1
            # the waits end at their first match: a forbidden line after it, or in a step with no
            # `ok`, shows only here
            if hit := logged(st.fail, step_start):
                out(f"{sc.name}: {st.title}: FAILED ({hit})")
                return 1
            # a forbidden line of the step before may come late: this step's line, logged after that
            # step's touch, brings it along
            if carried and (hit := logged(carried[0].fail, carried[1])):
                out(f"{sc.name}: {carried[0].title}: FAILED ({hit}) by the end of the next step")
                return 1
            carried = (st, step_start) if st.fail else None
            out(f"{sc.name}: {st.title}: ok ({time.monotonic() - t:.1f} s)")
        problem = fatal_problem(start, pid, sc.fatal)
        if sc.quits:
            if not gone(app, pid):
                problem = f"{app} pid {pid} still runs"
            pid = None
        if sc.alive and not any(p["pid"] == pid for p in ios.processes(app)):
            problem = f"{app} pid {pid} is gone"
        if problem:
            out(f"{sc.name}: FAILED: {problem}")
            return 1
        ran = True
    out(f"dine-ui passed: {', '.join(sc.name for sc in chosen)} ({time.monotonic() - begin:.0f} s)")
    return 0

