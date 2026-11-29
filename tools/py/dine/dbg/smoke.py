"""`dine dbg smoke`: an app's smoke checks as one deterministic run through the debug server. These
tables are what "smoke" means; docs point here instead of listing the steps."""

import re
import time
from dataclasses import dataclass
from typing import Callable

from .. import ios
from ..paths import DineError
from . import client


@dataclass
class Step:
    title: str
    activate: str | None = None  # an element's accessibility action, no touch
    tap: str | None = None      # a finger tap: label, #N or @X,Y
    drag: tuple[str, str, int] | None = None  # (from, to, ms): a real drag
    back: bool = False
    action: str | None = None  # an accessibility custom action's name
    dbg: tuple[str, dict] | None = None  # a debug server command and its arguments
    says: str | None = None     # a regex that command's reply must hold
    ok: tuple[str, ...] = ()    # regexes that must all show up in the app's syslog
    ui: tuple[str, ...] = ()    # accessibility labels that must all show up, after ok
    fail: tuple[str, ...] = ()  # any of these ends the step as failed
    network: bool = False
    timeout: float = 60


@dataclass
class Scenario:
    name: str
    steps: list[Step]
    uses_vm: bool = False   # creates the process's one Java VM
    needs_clean: bool = False  # starts in a process that has no VM yet
    alive: bool = False     # the app must still run afterwards


# The app's own log line that says it started; checked after every relaunch.
STARTUP = {"Dine": r"loaded \d+ apps"}
ART_FAIL = ("art main threw", "a run is still active")
ATL_FAIL = ("atl is still starting", "atl needs a process without a VM", "atl: can't attach the app's thread",
            "or a library dir missing", r"atl (app )?main returned (?!0\b)")
# never part of a passing scenario, whatever its steps wait for
FATAL = ("UnsatisfiedLinkError", "JNI DETECTED ERROR", "Runtime aborting", "FATAL EXCEPTION",
         "hacky_uncaught_exception_handler", "atl: app exception cleared",
         r"nav: surface \d+x\d+ size constraints (?!2\b)",
         "the navigation stack will not be updated")
# the launcher's own button: a container left on the screen takes the escape and hides it
BACK = Step("back", back=True, ui=("Add App",))

SCENARIOS = {
    "Dine": [
        Scenario("hello", [
            Step("hello++", activate="hello++", ok=(r"Dine native: Hello from C\+\+",)),
            BACK,
        ]),
        Scenario("touch", [
            Step("hello++ by a finger tap", tap="hello++", ok=(r"Dine native: Hello from C\+\+",)),
            Step("back swipe", drag=("@1,420", "@300,420", 250), ui=("Add App",)),
        ]),
        Scenario("probe", [
            Step("probe", activate="probe", ok=(r"probe done \d+ ok 0 fail",), fail=(r"probe done \d+ ok [1-9]",)),
            BACK,
        ]),
        Scenario("atl-gd", [
            Step("atl", activate="atl"),
            Step("run gravity", activate="gravity", ok=("- onResume - yay!", "nav: container shown gravity"),
                 fail=ATL_FAIL + ("UnsatisfiedLinkError", "JNI DETECTED ERROR"), timeout=120),
            # the GameView redraws itself: the records draw pass's stats (test_hooks)
            Step("frames", ok=("atl frames ",), fail=ATL_FAIL + ("UnsatisfiedLinkError",), timeout=30),
            Step("Home", action="Home", ok=("nav: launcher root",), ui=("Add App",)),
        ], uses_vm=True, needs_clean=True, alive=True),
        Scenario("art", [
            Step("art", activate="art", ok=("art probe done",)),
            Step("run hello", activate="run hello", ok=("Hello from dine runtime tests", "art main returned"),
                 fail=ART_FAIL),
            Step("run jni args", activate="run jni args", ok=("jni args ok", "art main returned"),
                 fail=("jni args failed", *ART_FAIL)),
            Step("run https", activate="run https", ok=("https ok", "art main returned"),
                 fail=("https failed", *ART_FAIL), network=True, timeout=120),
            Step("run park", activate="run park", ok=("park ok", "art main returned"),
                 fail=("park failed", *ART_FAIL)),
            Step("run cleanup", activate="run cleanup", ok=("cleanup ok", "art main returned"),
                 fail=("cleanup failed", *ART_FAIL), timeout=90),
            Step("run cpu time", activate="run cpu time", ok=("thread cpu time ok", "art main returned"),
                 fail=("thread cpu time failed", *ART_FAIL)),
            Step("run netif", activate="run netif", ok=("netif ok", "art main returned"),
                 fail=("netif failed", *ART_FAIL)),
            BACK,
        ], uses_vm=True, needs_clean=True),   # as a run of it alone: it creates the VM itself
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
            what = " ".join((st.dbg[0], *map(str, st.dbg[1].values()))) if st.dbg else f"activate {st.activate!r}" if st.activate else \
                f"tap {st.tap!r}" if st.tap else f"drag {st.drag[0]!r} to {st.drag[1]!r} in {st.drag[2]} ms" if st.drag else \
                f"action {st.action!r}" if st.action else "back" if st.back else st.title
            lines.append(f"  {what}" + (f"; wait for {', '.join(st.ok)}" if st.ok else "")
                         + (f"; shows {', '.join(map(repr, st.ui))}" if st.ui else "")
                         + (" [--network]" if st.network else ""))
    return "\n".join(lines)


def table(app: str) -> list[Scenario]:
    if app not in SCENARIOS or app not in STARTUP:
        raise DineError(f"no smoke checks for {app} in {__file__}")
    return SCENARIOS[app]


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


def run(app: str, names: list[str], network: bool, relaunch: Callable[[], int], out=print) -> int:
    """Relaunches before the first scenario and before ATL ones that need a clean process; exit 1 at
    the first failure."""
    debugged: list[tuple[str, dict]] = []
    try:
        return _run(app, names, network, relaunch, out, debugged)
    finally:
        # a failure in between would leave the app stopped, the next relaunch refused and the breakpoint set
        for cmd, args in debugged:
            client.call(cmd, args)


def _run(app: str, names: list[str], network: bool, relaunch: Callable[[], int], out,
         debugged: list[tuple[str, dict]]) -> int:
    scenarios = table(app)
    known = {sc.name: sc for sc in scenarios}
    unknown = [n for n in names if n not in known]
    if unknown:
        raise DineError(f"no smoke scenario {', '.join(unknown)}; there are: {', '.join(known)}")
    chosen = [known[n] for n in names] if names else scenarios
    begin = time.monotonic()
    pid, dirty = None, False
    for sc in chosen:
        if pid is None or (sc.needs_clean and dirty):
            t = time.monotonic()
            pid, dirty = relaunch(), False
            resp = client.call("wait", {"log_re": [STARTUP[app]], "since": "mark"}, timeout=30)
            if resp["code"]:
                out(f"relaunch: FAILED waiting for {STARTUP[app]!r}\n{resp['text']}")
                return 1
            out(f"relaunched {app} pid {pid} ({time.monotonic() - t:.1f} s)")
        start = client.call("status")["cursor"]
        for st in sc.steps:
            if st.network and not network:
                out(f"{sc.name}: {st.title}: skipped (needs --network)")
                continue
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
            # the waits end at their first match: a forbidden line after it, or in a step with no
            # `ok`, shows only here
            if hit := logged(st.fail, step_start):
                out(f"{sc.name}: {st.title}: FAILED ({hit})")
                return 1
            out(f"{sc.name}: {st.title}: ok ({time.monotonic() - t:.1f} s)")
        problem = None
        if hit := logged(FATAL, start):
            problem = hit
        if sc.alive and not any(p["pid"] == pid for p in ios.processes(app)):
            problem = f"{app} pid {pid} is gone"
        if problem:
            out(f"{sc.name}: FAILED: {problem}")
            return 1
        dirty = dirty or sc.uses_vm
    out(f"smoke passed: {', '.join(sc.name for sc in chosen)} ({time.monotonic() - begin:.0f} s)")
    return 0

