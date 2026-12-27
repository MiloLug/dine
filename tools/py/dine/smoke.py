# SPDX-License-Identifier: MIT
"""`tools/dine test smoke`: an app's smoke checks as one deterministic run through the debug server. These
tables are what "smoke" means; docs point here instead of listing the steps."""

import json
import re
import time
from dataclasses import dataclass
from typing import Callable

from . import ios, iosdrive
from .dbg import client
from .paths import DineError


@dataclass
class Step:
    title: str
    activate: str | None = None  # an element's accessibility action, no touch
    tap: str | None = None      # a finger tap: label, #N or @X,Y
    drag: tuple[str, str, int] | None = None  # (from, to, ms): a real drag
    back: bool = False
    action: str | None = None  # an accessibility custom action's name
    dbg: tuple[str, dict] | None = None  # a debug server command and its arguments
    control: str | None = None  # a request to Dine's dev control (Dev/DevControl.swift)
    says: str | None = None     # a regex the reply of dbg or control must hold, control's as JSON
    ok: tuple[str, ...] = ()    # regexes that must all show up in the app's syslog
    ui: tuple[str, ...] = ()    # accessibility labels that must all show up, after ok
    gone: tuple[str, ...] = ()  # whole accessibility labels that must all leave the screen, after ui
    fail: tuple[str, ...] = ()  # any of these fails this step, up to the end of the scenario's next step
    timeout: float = 60


@dataclass
class Scenario:
    name: str
    steps: list[Step]
    needs_clean: bool = False  # starts in a fresh process
    alive: bool = False     # the app must still run afterwards


# The app's own log line that says it started; checked after every relaunch.
STARTUP = {"Dine": r"loaded \d+ apps"}
# never part of a passing scenario, whatever its steps wait for
FATAL = ("UnsatisfiedLinkError", "JNI DETECTED ERROR", "Runtime aborting", "FATAL EXCEPTION",
         "atl: app exception cleared", "atl: app failed: ", "atl: hung: ", "atl: D02 again, ",
         r"nav: surface \d+x\d+ size constraints (?!2\b)",
         "the navigation stack will not be updated")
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
# the nav APK's B excludes 200-540 px of its window's right edge: 114-227 pt on the screen
RIGHT_IN_EXCLUDED = (f"@{RIGHT},170", "@300,170", 300)
SHEET_DOWN = ("@195,67", "@195,800", 300)  # the apps list's sheet, from just under its top (47 pt)

RUN = time.time_ns()  # the pasteboard still holds the last run's copy
REPORT = "code: A01\nsummary: java.lang.IllegalStateException: no ñandú\n\n" + "\n".join(
    f"\tat dev.dine.Example.method(Example.java:{n}) at line {n}" for n in range(1, 61)) + f"\nrun {RUN}"


def window(event: str, **values) -> str:
    """The dev control's request for one event of Dine's windows."""
    return "window " + json.dumps({"event": event, **values})


def codes(*shown: str) -> str:
    """A regex for the `windows` reply with exactly these windows, the open one first."""
    return r"^\{[^{]*" + "".join(rf'\{{[^{{}}]*"code": "{code}"[^{{}}]*\}}[^{{}}]*' for code in shown) + r"\}$"


SCENARIOS = {
    "Dine": [
        Scenario("touch", [
            Step("hello++ by a finger tap", tap="hello++", ok=(r"Dine native: Hello from C\+\+",)),
            # iOS's own pop: the launcher's swipe is off while a dev screen is pushed
            Step("back swipe", drag=("@1,420", "@300,420", 250), ui=("Add App",)),
        ]),
        # no app runs yet; Add App's dialog is only opened: a row added stays in the phone's list (:=general-todo::DINE-15=:)
        Scenario("launcher", [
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
        # The nav APK's A starts B and shows an alert at its third onStop: every move runs on B, A gets
        # only the last Back and Home. Its statics need a fresh process.
        Scenario("gestures", [
            Step("atl", tap="atl", ui=("nav",), timeout=QUICK),
            Step("nav", tap="nav", ok=("nav: container shown nav", "nav: B onResume", "nav: exclusion left 0 right 1"),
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
            Step("swipe the list away", drag=SHEET_DOWN, ok=("nav: container shown nav", "nav: B onResume"), timeout=QUICK),
            Step("Home by the left edge", drag=LEFT_DOWN,
                 ok=("nav: swipe left down commits", "nav: container dismissed home", "nav: launcher root"),
                 ui=("Add App",), timeout=QUICK),
            Step("apps list from the launcher", drag=LEFT_IN, ok=("nav: apps list shown",), ui=("back to app",),
                 timeout=QUICK),
            Step("back to app", tap="back to app", ok=("nav: container shown nav", "nav: B onResume"), timeout=QUICK),
            Step("Recent apps", action="Recent apps", ok=("nav: container dismissed list", "nav: apps list shown"),
                 ui=("back to app",), timeout=QUICK),
            Step("back to app again", tap="back to app", ok=("nav: container shown nav",), timeout=QUICK),
            Step("Home", action="Home", ok=("nav: container dismissed home", "nav: launcher root"), ui=("Add App",),
                 timeout=QUICK),
            Step("atl again", tap="atl", ui=("nav",), timeout=QUICK),
            Step("nav's tile again", tap="nav",
                 ok=("nav: nav runs already: front", "nav: container shown nav", "nav: B onResume"), timeout=QUICK),
            Step("Back by the right edge", drag=RIGHT_IN,
                 ok=("nav: swipe right inward commits", "nav: B onDestroy", "nav: A onResume"), timeout=QUICK),
            # resets the launcher as Home does until :=general-todo::DINE-16=: tells them apart
            Step("Back on the task root", action="Back",
                 ok=("nav: A onStop", "nav: container dismissed back", "nav: launcher root"), ui=("Add App",),
                 timeout=QUICK),
            Step("atl for looper", tap="atl", ui=("looper",), timeout=QUICK),
            # it ends by itself, and its exit leaves the atl screen up
            Step("looper", tap="looper", ok=("nav: container dismissed exit",), ui=("looper",), timeout=QUICK),
            Step("nav from the atl screen", tap="nav", ok=("nav: nav runs already: front", "nav: container shown nav"),
                 timeout=QUICK),
            # A's third onStop: its list shows at the next front
            Step("Home", action="Home", ok=("nav: A onStop", "nav: launcher root"), ui=("Add App",), timeout=QUICK),
            Step("atl for A's list", tap="atl", ui=("nav",), timeout=QUICK),
            Step("nav's tile: A's list", tap="nav",
                 ok=("nav: nav runs already: front", "nav: container shown nav", "dialog: presented"), timeout=QUICK),
            # :=general-todo::DINE-16=:'s trap: a path change during the dismissal of a container with an alert over it
            Step("Home with the alert up", action="Home", ok=("nav: container dismissed home", "nav: launcher root"),
                 ui=("Add App",), timeout=QUICK),
        ], needs_clean=True),
        # Dine's own windows with given values, over the nav APK's B: its Back swipe is the touch that must not
        # reach the app under them.
        Scenario("windows", [
            Step("atl", tap="atl", ui=("nav",), timeout=QUICK),
            Step("nav", tap="nav", ok=("nav: container shown nav", "nav: B onResume"), timeout=QUICK),
            Step("English", control=window("override", language="en")),
            Step("a crash", control=window("failed", app="a", name="Notes", code="A01", report=REPORT),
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
            Step("Copy", tap="Copy", ui=("Close",), timeout=QUICK),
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
            Step("hung, then closed from its question", control=window("hung", app="b", name="Maps"), ok=("window: open A07 ",),
                 timeout=QUICK),
            Step("which shows no window", control=window("failed", app="b", name="Maps", code="A07"), ok=("window: none open",),
                 timeout=QUICK),
            Step("hung once more", control=window("hung", app="b", name="Maps"), ok=("window: open A07 ",), timeout=QUICK),
            Step("it crashes instead", control=window("failed", app="b", name="Maps", code="A01"),
                 ok=("window: open A01 Maps has stopped",), timeout=QUICK),
            Step("only its crash", control="windows", says=codes("A01")),
            Step("Close the crash", tap="Close", ok=("window: none open",), timeout=QUICK),
            Step("stuck again", control=window("stuck"), ok=("window: open D01 ",), timeout=QUICK),
            Step("Quit", tap="Quit Dine", ok=("control: window quit", "window: none open"),
                 fail=("control: window wait",), timeout=QUICK),
            Step("a report that is gone", control=window("outside", path="/no/report.txt"),
                 ok=("window: open D02 Error in Dine",), ui=("Details",), timeout=QUICK),
            Step("says why", control="windows", says=r'"report": "[^"]+'),
            Step("Close it too", tap="Close", ok=("window: none open",), timeout=QUICK),
            Step("Spanish", control=window("override", language="es")),
            Step("a crash in Spanish", control=window("failed", app="a", name="Notas", code="A01", report=REPORT),
                 ok=("window: open A01 Notas se ha detenido",),
                 ui=("La aplicación se ha cerrado debido a un error.", "Detalles", "Copiar", "Cerrar"), timeout=QUICK),
            Step("Cerrar", tap="Cerrar", ok=("window: none open",), timeout=QUICK),
            Step("stuck in Spanish", control=window("stuck"), ok=("window: open D01 Dine no responde",),
                 ui=("Salir de Dine", "Esperar"), timeout=QUICK),
            Step("Esperar", tap="Esperar", ok=("control: window wait", "window: none open"), timeout=QUICK),
            Step("English again", control=window("override", language="en")),
            Step("Home", action="Home", ok=("nav: container dismissed home", "nav: launcher root"), ui=("Add App",),
                 timeout=QUICK),
            Step("a crash over the launcher", control=window("failed", app="a", name="Notes", code="A01"),
                 ok=("window: open A01 ",), timeout=QUICK),
            # its container and its alert go on the window with the apps, not on the key one
            Step("an app starts under it", control=iosdrive.start_line("dev/dialog.apk", "dev/dine/dialog/LateActivity", "dialog", {}),
                 ok=("nav: container shown dialog", 'dialog: presented "Late test"'), ui=("Notes has stopped",)),
            Step("Close: the app's alert", tap="Close", ok=("window: none open",), ui=("Late test", "Later"), timeout=QUICK),
            Step("the phone's language", control=window("override")),
            Step("the alert's button", tap="Later", ok=("nav: app ended dialog 0", "nav: container dismissed exit"), ui=("Add App",),
                 timeout=QUICK),
        ], needs_clean=True),
        # last, in a process of its own: the server's lldb on the running app
        Scenario("lldb", [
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
        flags = [f for f, on in (("fresh process", sc.needs_clean), ("app stays up", sc.alive)) if on]
        lines.append(f"{sc.name}" + (f" ({', '.join(flags)})" if flags else ""))
        for st in sc.steps:
            what = " ".join((st.dbg[0], *map(str, st.dbg[1].values()))) if st.dbg else \
                f"control {st.control}" if st.control else f"activate {st.activate!r}" if st.activate else \
                f"tap {st.tap!r}" if st.tap else f"drag {st.drag[0]!r} to {st.drag[1]!r} in {st.drag[2]} ms" if st.drag else \
                f"action {st.action!r}" if st.action else "back" if st.back else st.title
            lines.append(f"  {what}" + (f"; wait for {', '.join(st.ok)}" if st.ok else "")
                         + (f"; shows {', '.join(map(repr, st.ui))}" if st.ui else "")
                         + (f"; gone {', '.join(map(repr, st.gone))}" if st.gone else "")
                         + (f"; never {', '.join(st.fail)}" if st.fail else ""))
    return "\n".join(lines)


def table(app: str) -> list[Scenario]:
    if app not in SCENARIOS or app not in STARTUP:
        raise DineError(f"no smoke checks for {app} in {__file__}")
    return SCENARIOS[app]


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


def run(app: str, names: list[str], relaunch: Callable[[], int], out=print) -> int:
    """Relaunches before the first scenario and before one that needs a fresh process; exit 1 at the
    first failure."""
    debugged: list[tuple[str, dict]] = []
    try:
        return _run(app, names, relaunch, out, debugged)
    finally:
        # a failure in between would leave the app stopped, the next relaunch refused and the breakpoint set
        for cmd, args in debugged:
            client.call(cmd, args)


def _run(app: str, names: list[str], relaunch: Callable[[], int], out, debugged: list[tuple[str, dict]]) -> int:
    scenarios = table(app)
    known = {sc.name: sc for sc in scenarios}
    unknown = [n for n in names if n not in known]
    if unknown:
        raise DineError(f"no smoke scenario {', '.join(unknown)}; there are: {', '.join(known)}")
    chosen = [known[n] for n in names] if names else scenarios
    begin = time.monotonic()
    pid, ran = None, False
    for sc in chosen:
        if pid is None or (sc.needs_clean and ran):
            t = time.monotonic()
            pid, ran = relaunch(), False
            resp = client.call("wait", {"log_re": [STARTUP[app]], "since": "mark"}, timeout=30)
            if resp["code"]:
                out(f"relaunch: FAILED waiting for {STARTUP[app]!r}\n{resp['text']}")
                return 1
            out(f"relaunched {app} pid {pid} ({time.monotonic() - t:.1f} s)")
        start = client.call("status")["cursor"]
        carried: tuple[Step, int] | None = None  # the last step's forbidden lines, from its start
        for st in sc.steps:
            t = time.monotonic()
            step_start = client.call("status")["cursor"]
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
                client.call("note", {"kind": "smoke", "text": st.title, "mark": True})
                try:
                    reply = json.dumps(iosdrive.send(st.control, 10, iosdrive.control, out, lambda: None), ensure_ascii=False, sort_keys=True)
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
            else:
                # it waits for what earlier steps set off: lines from before it would match too early
                client.call("note", {"kind": "smoke", "text": st.title, "mark": True})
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
        problem = None
        if hit := logged(FATAL, start):
            problem = hit
        if sc.alive and not any(p["pid"] == pid for p in ios.processes(app)):
            problem = f"{app} pid {pid} is gone"
        if problem:
            out(f"{sc.name}: FAILED: {problem}")
            return 1
        ran = True
    out(f"smoke passed: {', '.join(sc.name for sc in chosen)} ({time.monotonic() - begin:.0f} s)")
    return 0

