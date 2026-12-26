# SPDX-License-Identifier: MIT
"""The phone suites' driver of Dine (tests/harness: interpreter, apps, runtime, toolchain): Dine's dev
control (apps/Dine/Sources/Dine/Dev/DevControl.swift) and uidrive's agent, both over usbmux, and the
debug server's capture of Dine's syslog."""

import json
import re
import socket
import threading
import time
from pathlib import Path
from typing import Callable

import uidrive.client

from . import ios
from .dbg import client, logstore, session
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


def reports(control: Callable[..., dict] = control) -> str:
    """The failure reports of the apps Dine ran, the oldest first: those of its launcher's prefix, and those the
    dev control's starts made since this launch."""
    try:
        found = control("reports")["reports"]
    except Down as e:
        raise DineError(f"{e}: a dev build has to run, tools/dine ios launch") from None
    return "\n".join(f"== {r['name']}\n{r['text']}" for r in found) or "no reports"


def start_line(bundled: str, activity: str | None, title: str, env: dict[str, str]) -> str:
    return "start " + json.dumps({"apk": bundled, "activity": activity, "title": title, "env": env})


_SYSLOG_HEAD = re.compile(r"^\S* ([^:/ ]+)/([^: ]*): ")


def parse(text: str, subsystem: str) -> tuple[str, str] | None:
    """A captured syslog line (`LEVEL subsystem/category: message`) as (category, message), when the
    subsystem's; None for the other lines of the process (UIKit's, uidrive's)."""
    m = _SYSLOG_HEAD.match(text)
    return (m[2], text[m.end():]) if m and m[1] == subsystem else None


def read(events: Path, subsystem: str, pid: int, after: int, stop: Callable[[], bool],
         take: Callable[[str | None, str], None]) -> str | None:
    """Hands `take` each line process `pid` logs in the capture after seq `after`: (category, line) for
    the subsystem's, one per line of a message, and (None, the raw line) for its other subsystems'.
    Returns the capture's end when the debug server's syslog ended, None at stop()."""
    for ev in logstore.follow(events, after, stop):
        if ev["src"] == "event" and ev["kind"] == "syslog-ended":
            return f"the debug server's {ev['text']}"
        if ev["src"] != "syslog" or (ev.get("data") or {}).get("pid") != pid:
            continue
        parsed = parse(ev["text"], subsystem)
        if parsed is None:
            take(None, ev["text"])
            continue
        for line in parsed[1].splitlines() or [""]:
            take(parsed[0], line)
    return None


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

    def away(self, seconds: float) -> None:
        """Dine leaves the screen for iOS's Settings and comes back, the same process."""
        ios.away(APP, seconds)

    def end(self) -> None:
        for p in _dvt("process list", ios.processes, APP):
            _dvt("kill", ios.kill, p["pid"])


class Run:
    """A fresh Dine that took one control request, and the lines it logs from then on: a suite's test
    with no scenario (runtime, toolchain, apps). `error` holds an error reply; no answer relaunches once."""

    ALIVE_EVERY = 2   # s between process-list checks while a wait sees nothing
    GONE_GRACE = 1   # s for a gone Dine's last lines to reach the capture
    control = staticmethod(control)

    def __init__(self, phone: "Phone", line: str, log: Path):
        self.phone = phone
        self._log = open(log, "w", errors="surrogateescape")
        self._lines: list[tuple[str | None, str]] = []
        self._cond = threading.Condition()
        self._stopped = False
        self.lost: str | None = None   # the capture ended: nothing can be read
        self.error: str | None = None
        try:
            after = self._launch(line)
        except BaseException:
            self._log.close()
            raise
        self._reader = threading.Thread(target=self._read, args=(after,), daemon=True)
        self._reader.start()

    def _launch(self, line: str) -> int:
        """The seq the request's Dine logs after."""
        for attempt in (1, 2):
            self.pid, after = self.phone.launch(self.control)
            self.note(f"# Dine pid {self.pid}\n> control {line}")
            try:
                self.control(line)
                return after
            except CmdError as e:
                self.error = str(e)
                return after
            except Down as e:
                self.note(f"# {e}")
                if attempt == 2:
                    raise Abort(f"Dine pid {self.pid} took no `{line.split(' ', 1)[0]}` twice: {e}") from None

    def note(self, text: str) -> None:
        with self._cond:
            if not self._log.closed:
                self._log.write(text + "\n")

    def _read(self, after: int) -> None:
        lost = read(self.phone.events, self.phone.subsystem, self.pid, after, lambda: self._stopped, self._take)
        with self._cond:
            self.lost = lost
            self._cond.notify_all()

    def _take(self, category: str | None, line: str) -> None:
        with self._cond:
            self._lines.append((category, line))
            if not self._log.closed:
                self._log.write(f"[{category}] {line}\n" if category is not None else line + "\n")
            self._cond.notify_all()

    def snapshot(self) -> list[tuple[str | None, str]]:
        with self._cond:
            return list(self._lines)

    def request(self, line: str) -> dict:
        """One more request to the same Dine; CmdError for an error reply, Down when nothing answers."""
        self.note(f"> control {line}")
        return self.control(line)

    def alive(self) -> bool:
        return self.phone.alive(self.pid)

    def wait(self, find: Callable[[list[tuple[str | None, str]]], int | None], timeout: float) -> int | None:
        """find's answer once it has one, None when the timeout passed, the capture ended or Dine died."""
        deadline = time.monotonic() + timeout
        checked = time.monotonic()
        while True:
            with self._cond:
                found = find(self._lines)
                if found is not None or self.lost:
                    return found
                left = deadline - time.monotonic()
                if left <= 0:
                    return None
                self._cond.wait(min(left, self.ALIVE_EVERY))
            if time.monotonic() - checked >= self.ALIVE_EVERY:
                checked = time.monotonic()
                if not self.alive():
                    time.sleep(self.GONE_GRACE)
                    with self._cond:   # what it logged before it went
                        return find(self._lines)

    def close(self) -> None:
        self._stopped = True
        self._reader.join(timeout=5)
        with self._cond:
            self._log.close()


def _dvt(what: str, fn: Callable, *args):
    """fn(*args); no tunnel or a DVT error aborts the run."""
    from pymobiledevice3.dtx.exceptions import DTXNsError
    from pymobiledevice3.exceptions import PyMobileDevice3Exception
    try:
        return fn(*args)
    except (DineError, OSError, TimeoutError, DTXNsError, PyMobileDevice3Exception) as e:
        raise Abort(f"the phone's {what} failed: {str(e) or type(e).__name__}") from None
