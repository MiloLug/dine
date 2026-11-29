"""The interpreter suite's driver of Dine on the phone (tests/harness/interpreter.py, target ios): Dine's
dev control (apps/Dine/Sources/Dine/Dev/DevControl.swift) and uidrive's agent, both over usbmux, and the
debug server's capture of Dine's syslog."""

import json
import re
import socket
import time
from pathlib import Path
from typing import Callable

import uidrive.client

from . import ios
from .dbg import client, session
from .dbg.targets.base import CmdError
from .paths import DineError

APP = "Dine"
READY_S = 30   # from the launch until the control answers: the launcher's first appearance


class Down(Exception):
    """Nothing answers on the port: no Dine, or one launched without the control."""


class Abort(DineError):
    """The phone failed the run itself (no launch, no control): no row is graded."""


def _connect(port: int) -> Callable[[float], socket.socket]:
    def connect(timeout: float) -> socket.socket:
        import uidrive.ios   # pymobiledevice3's modules are slow to import
        try:
            return uidrive.ios.connect(port, timeout)
        except uidrive.ios.NoDevice:
            raise Abort("no phone on usbmux: tools/dine ios tunnel status") from None
        except uidrive.ios.UsbmuxUnreachable:
            raise Abort("usbmuxd isn't reachable: tools/dine ios tunnel status") from None
    return connect


def control(line: str, timeout: float = 10, connect: Callable[[float], socket.socket] | None = None) -> dict:
    """Dine's control's reply; CmdError for an error reply, Down when nothing answers."""
    try:
        return uidrive.client.request(line, connect or _connect(ios.CONTROL_PORT), timeout)
    except uidrive.client.AgentError as e:
        raise CmdError(str(e)) from None
    except (uidrive.client.AgentDown, uidrive.client.AgentClosed, uidrive.client.AgentTimeout) as e:
        raise Down(f"Dine's control didn't answer `{line.split(' ', 1)[0]}` ({type(e).__name__})") from None


def start_line(bundled: str, activity: str | None, title: str, env: dict[str, str]) -> str:
    return "start " + json.dumps({"apk": bundled, "activity": activity, "title": title, "env": env})


_SYSLOG_HEAD = re.compile(r"^\S* ([^:/ ]+)/[^: ]*: ")


def message(text: str, subsystem: str) -> str | None:
    """A captured syslog line (`LEVEL subsystem/category: message`) as its message, when the
    subsystem's; None for the other lines of the process (UIKit's, uidrive's)."""
    m = _SYSLOG_HEAD.match(text)
    return text[m.end():] if m and m[1] == subsystem else None


class Phone:
    """A run's hold on the phone: the debug server's ios session, started when none runs, and its syslog
    capture, which the rows read from the session's events.jsonl."""

    def __init__(self, out: Callable[[str], None] = print):
        try:
            st = client.call("status", timeout=10)
        except client.NotRunning:
            out("starting the debug server for the syslog (tools/dine dbg start-server; its lldb check can take "
                "minutes after an update)")
            code, text = client.start_server("ios", APP, 900)
            if code:
                raise Abort(text)
            st = client.call("status", timeout=10)
        if (st.get("target"), st.get("app")) != ("ios", APP):
            raise Abort(f"the debug server runs target {st.get('target')} for {st.get('app')}: "
                        "tools/dine dbg stop-server first")
        if st["text"].startswith(session.STALE):
            raise Abort(st["text"].partition("\n")[0])
        if (st.get("state") or {}).get("attached"):
            raise Abort("the debug server is attached, which blocks a relaunch: tools/dine dbg detach first")
        resp = client.call("syslog_start", {"debug": False, "subsystem": None})
        if resp["code"]:
            raise Abort(resp["text"])
        self.events = Path(client.call("log", {"op": "path"})["text"].splitlines()[0]) / "events.jsonl"
        self.subsystem = ios.bundle_base(APP)

    def launch(self, control: Callable[..., dict] = control) -> tuple[int, int]:
        """A fresh Dine (one VM per process) whose control answers: its pid, and the seq its lines come
        after. Once more on a failure (a launch the phone refuses, a process without the control)."""
        problem = None
        for _ in range(2):
            after = client.call("status", timeout=10)["cursor"]
            try:
                pid = client.launch(APP)
            except DineError as e:
                problem = str(e)
                continue
            deadline = time.monotonic() + READY_S
            while time.monotonic() < deadline:
                try:
                    control("ping", 2)
                    return pid, after
                except Down as e:
                    problem = f"Dine pid {pid} launched, but its control didn't answer within {READY_S} s: {e}"
                    time.sleep(0.2)
        raise Abort(f"two launches failed; the last: {problem}")

    def alive(self, pid: int) -> bool:
        return any(p["pid"] == pid for p in _dvt("process list", ios.processes, APP))

    def end(self) -> None:
        for p in _dvt("process list", ios.processes, APP):
            _dvt("kill", ios.kill, p["pid"])


def _dvt(what: str, fn: Callable, *args):
    """fn(*args); no tunnel or a DVT error aborts the run."""
    from pymobiledevice3.dtx.exceptions import DTXNsError
    from pymobiledevice3.exceptions import PyMobileDevice3Exception
    try:
        return fn(*args)
    except (DineError, OSError, TimeoutError, DTXNsError, PyMobileDevice3Exception) as e:
        raise Abort(f"the phone's {what} failed: {str(e) or type(e).__name__}") from None
