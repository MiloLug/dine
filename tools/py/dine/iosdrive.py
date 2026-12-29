# SPDX-License-Identifier: MIT
"""The phone suites' driver of Dine (tests/harness: interpreter, apps, runtime, toolchain, framework): Dine's dev
control (apps/Dine/Sources/Dine/Dev/DevControl.swift) and uidrive's agent, both over usbmux, and the
debug server's capture of Dine's syslog."""

import contextlib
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

SETTLES = 5   # s for Dine's presents and dismisses to end before real input

APP = "Dine"
ATTACH_S = 60   # a hung attach leaves the server's lldb stuck
STACKS_S = 30
LET_GO_S = 90   # an attach that was given up may still end in the server, and holds Dine then
TEST_ENV = {"DINE_TEST_PREFIX": "1"}   # no installs and no app data at each launch, and a person's own stay
READY_S = 30   # from the launch until the control answers: the launcher's first appearance
ALIVE_EVERY = 2   # s between process-list checks while nothing answers


class Down(Exception):
    """Nothing answers on the port: no Dine, or one launched without the control."""


class Unsent(Down):
    """usbmux opened no connection in time: Dine never got the request (:=bug-tracker::TOOL-13=:)."""


class NoReply(Down):
    """The connection opened and no reply came in time: Dine's main thread may stand still."""


class Dead(DineError):
    """The launched Dine died, or stood still with a link that works: the row fails with what it logged, since another
    launch would hide it. `silent`: it still runs, and nobody took its stacks."""

    def __init__(self, pid: int, after: int, problem: str, silent: bool = False):
        super().__init__(problem)
        self.pid, self.after, self.silent = pid, after, silent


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
        except uidrive.client.AgentTimeout:
            raise Unsent(f"no usbmux connection to Dine's control within {timeout:g} s") from None
    return connect


def control(line: str, timeout: float = 10, connect: Callable[[float], socket.socket] | None = None) -> dict:
    """Dine's control's reply; CmdError for an error reply, Down when nothing answers. The connection and the
    reply have `timeout` each: a slow link isn't a silent Dine."""
    try:
        sock = (connect or _connect(ios.CONTROL_PORT))(timeout)
        return uidrive.client.request(line, lambda _: sock, timeout)
    except uidrive.client.AgentError as e:
        raise CmdError(str(e)) from None
    except uidrive.client.AgentTimeout:
        raise NoReply(f"Dine's control didn't answer `{line.split(' ', 1)[0]}` within {timeout:g} s") from None
    except (uidrive.client.AgentDown, uidrive.client.AgentClosed) as e:
        raise Down(f"Dine's control didn't answer `{line.split(' ', 1)[0]}` ({type(e).__name__})") from None


def send(line: str, timeout: float, control: Callable[..., dict], note: Callable[[str], None],
         stacks: Callable[[], None]) -> dict:
    """control(line, timeout) for a row whose log `note` writes: once more when it wasn't sent, since the
    phone's link stalls now and then (:=bug-tracker::TOOL-13=:); `stacks` runs when no reply comes, and its
    Abort names the request too."""
    try:
        try:
            return control(line, timeout)
        except Unsent as e:
            note(f"# {e}: `{line.split(' ', 1)[0]}` once more")
            return control(line, timeout)
    except NoReply as e:
        try:
            stacks()
        except Abort as held:
            raise Abort(f"{e}; {held}") from None
        raise


def settle(ask: Callable[[], dict], limit: float) -> str | None:
    """Waits until no present or dismiss runs on Dine's screen, by the control's `settled` that `ask` sends: UIKit drops
    real input meanwhile. What is wrong when one still runs after `limit` s."""
    until = time.monotonic() + limit
    while not ask().get("settled"):
        if time.monotonic() >= until:
            return f"a present or dismiss still ran on Dine's screen after {limit} s"
        time.sleep(0.05)
    return None


def reports(control: Callable[..., dict] = control) -> str:
    """The failure reports in Dine's prefix, the oldest first; a suite's Dine has a prefix of its own."""
    try:
        found = control("reports")["reports"]
    except Down as e:
        raise DineError(f"{e}: a dev build has to run, tools/dine ios launch") from None
    return "\n".join(f"== {r['name']}\n{r['text']}" for r in found) or "no reports"


def start_line(bundled: str, activity: str | None, title: str) -> str:
    return "start " + json.dumps({"apk": bundled, "activity": activity, "title": title})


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

    out: Callable[[str], None] = staticmethod(print)

    def __init__(self):
        try:
            st = client.call("status", timeout=10)
        except client.NotRunning:
            self.out("starting the debug server for the syslog (tools/dine dbg start-server; its lldb check can take "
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

    def launch(self, control: Callable[..., dict] = control, env: dict[str, str] | None = None,
               note: Callable[[str], None] = lambda text: None) -> tuple[int, int]:
        """A fresh Dine (one VM per process), with `env` in its environment, whose control answers: its pid, and the
        seq its lines come after. Once more when the phone refuses the launch or its link gives no connection; Dead for a
        Dine that dies or doesn't answer."""
        problem = None
        for attempt in (1, 2):
            if problem:
                self.again(note, problem)
            after = client.call("status", timeout=10)["cursor"]
            try:
                pid = client.launch(APP, env={**TEST_ENV, **(env or {})})
            except DineError as e:
                problem = str(e)
                continue
            started = checked = time.monotonic()
            silent = False
            while True:
                try:
                    control("ping", 2)
                    return pid, after
                except Down as e:
                    last = e
                now = time.monotonic()
                # the link worked, so a stall of it later excuses nothing; a Dine that just opens refuses at first
                silent = silent or isinstance(last, NoReply) or not isinstance(last, Unsent) and now - started >= READY_S / 2
                if now - checked >= ALIVE_EVERY or now - started >= READY_S:
                    checked = now
                    if self.dead(pid):
                        raise Dead(pid, after, f"Dine pid {pid} died before its control answered")
                if now - started >= READY_S:
                    break
                time.sleep(0.2)
            problem = f"Dine pid {pid} launched, but its control didn't answer within {READY_S} s: {last}"
            if silent or not isinstance(last, Unsent):
                raise Dead(pid, after, problem, silent=True)
            problem += self.unsure(pid)
        raise Abort(f"two launches failed; the last: {problem}")

    def start(self, control: Callable[..., dict], env: dict[str, str] | None, note: Callable[[str], None],
              request: Callable[[int], None]) -> tuple[int, int]:
        """`launch`, and the first request to that Dine, by its pid. Once more when the link lets it through to none
        (:=bug-tracker::TOOL-13=:); Dead when Dine doesn't answer it."""
        for attempt in (1, 2):
            pid, after = self.launch(control, env, note)
            note(f"# Dine pid {pid}")
            try:
                request(pid)
                return pid, after
            except Unsent as e:
                if self.dead(pid):
                    raise Dead(pid, after, f"Dine pid {pid} died before its first request") from None
                problem = f"Dine pid {pid} never got its first request: {e}{self.unsure(pid)}"
            except Down as e:
                raise Dead(pid, after, str(e)) from None
            if attempt == 1:
                self.again(note, problem)
        raise Abort(f"{problem}, twice: the phone's link is down")

    def again(self, note: Callable[[str], None], problem: str) -> None:
        """Says in the row's log and in the suite's output that Dine is launched once more."""
        note(f"# {problem}; launched once more")
        self.out(f"Dine is launched once more: {problem}")

    def dead(self, pid: int) -> bool:
        """Whether the phone says that it is gone; False as well while its link is down."""
        try:
            return not self.alive(pid)
        except Abort:
            return False

    def unsure(self, pid: int) -> str:
        """What a message adds when the phone doesn't say whether that Dine runs."""
        try:
            self.alive(pid)
            return ""
        except Abort:
            return "; the phone doesn't say whether it still runs"

    def alive(self, pid: int) -> bool:
        return any(p["pid"] == pid for p in _dvt("process list", ios.processes, APP))

    def away(self, seconds: float) -> None:
        """Dine leaves the screen for iOS's Settings and comes back, the same process."""
        ios.away(APP, seconds)

    def stacks(self, path: Path) -> None:
        """Every thread's stack of the running Dine, through the debug server; or why there is none. Abort when
        Dine stays attached: no other can be launched then."""
        try:
            reply = client.call("attach", timeout=ATTACH_S)
            if not reply["code"]:
                reply = client.call("cmd", {"command": "thread backtrace all"}, timeout=STACKS_S, max_lines=5000)
            text = reply["text"]
        except client.NotRunning:
            text = "the debug server is gone"
        path.write_text(text + "\n")
        with contextlib.suppress(client.NotRunning):
            self._let_go()

    def _let_go(self) -> None:
        """A server whose lldb hangs in the attach is neither attached nor busy: the run goes on, without stacks."""
        until = time.monotonic() + LET_GO_S
        while (left := client.call("detach", timeout=STACKS_S))["code"]:
            status = client.call("status", timeout=10)
            if not status["busy"] and not status["state"]["attached"]:
                return
            if time.monotonic() >= until:
                raise Abort(f"the debug server doesn't let go of Dine: {left['text']}")
            time.sleep(0.5)

    def end(self) -> None:
        for p in _dvt("process list", ios.processes, APP):
            _dvt("kill", ios.kill, p["pid"])


class Run:
    """A fresh Dine that took one control request, and the lines it logs from then on: a suite's test
    with no scenario (runtime, toolchain, apps). `env` is its launch's. `error` says why the request ran nothing: an error
    reply, or a Dine that died or stood still."""

    ALIVE_EVERY = ALIVE_EVERY
    GONE_GRACE = 1   # s for a gone Dine's last lines to reach the capture
    control = staticmethod(control)

    def __init__(self, phone: "Phone", line: str, log: Path, env: dict[str, str] | None = None):
        self.phone = phone
        self._env = env
        self._path = log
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
        if self.error:
            time.sleep(self.GONE_GRACE)   # its last lines go to the log

    def _launch(self, line: str) -> int:
        """The seq the request's Dine logs after."""
        def request(pid: int) -> None:
            self.pid = pid
            try:
                self.request(line)
            except CmdError as e:
                self.error = f"the control refused it: {e}"
        try:
            self.pid, after = self.phone.start(self.control, self._env, self.note, request)
        except Dead as e:
            self.pid, after, self.error = e.pid, e.after, str(e)
            self.note(f"# {e}")
            if e.silent:
                self._stacks()
        return after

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

    def request(self, line: str, log: bool = True) -> dict:
        """One more request to the same Dine; CmdError for an error reply, Down when nothing answers. log False: for a
        request that a poll repeats."""
        if log:
            self.note(f"> control {line}")
        return send(line, 10, self.control, self.note, self._stacks)

    def _stacks(self) -> None:
        path = self._path.with_name(f"stacks-{self.pid}")
        self.note(f"# no reply: every thread's stack goes to {path}")
        self.phone.stacks(path)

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
