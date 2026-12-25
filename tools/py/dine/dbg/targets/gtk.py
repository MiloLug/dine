# SPDX-License-Identifier: MIT
"""Linux gtk target: ATL's gtk build run by the server on its hidden display (display.py), the run's
output as the log, UI through ATL's gtk agent (dine-atl src/backends/ui/gtk/agent.c), lldb attached
to it locally."""

from __future__ import annotations

import json
import signal
import socket
import subprocess
import threading
import time
from pathlib import Path

from ... import display, paths
from ...paths import DineError
from .. import agent
from .agentui import AgentUi
from .base import CmdError, Target
from .linuxatl import LinuxAtl
from .lldbcmds import without_lldb_env

# the agent's `back` result: what Back closed
BACK_CLOSED = {"menu": "the menu closed", "dialog": "the dialog closed", "window": "the popup window closed",
               "activity": "the activity finished", None: "no menu, dialog, window or activity closed"}
DRAG_STEP = 0.016   # s between a drag's moves, as headless's


def _off_screen(what: str) -> CmdError:
    return CmdError(f"{what} is off screen (cut off by a parent's bounds): bring it in with the app's own "
                    "controls; the gtk target can't scroll a ScrollView (TOOL-30)")


class GtkTarget(AgentUi, LinuxAtl, Target):
    name = "gtk"
    rebuild = "tools/dine linux build atl"

    @classmethod
    def build(cls) -> Path:
        return paths.ATL_GTK_BUILD

    @classmethod
    def preflight(cls, app: str) -> None:
        cls.check_build(app, "debug agent")

    def __init__(self, store, app):
        super().__init__(store, app)
        self.apk = Path(app).resolve()
        self.display: display.Display | None = None
        self.proc: subprocess.Popen | None = None
        self._reader: threading.Thread | None = None
        self.host = None
        self._ui: agent.Labels = []
        self._values: list[str | None] = []
        self._frames: list[tuple[float, float, float, float]] = []
        self.socket = store.dir / "agent.sock"
        # kept across launches, as an installed app keeps its data
        self.data = store.dir / "data"

    def setup(self) -> None:
        # on the server's main thread, which outlives it (display.py)
        self.display = display.Display()
        self.data.mkdir(exist_ok=True)
        self.store.append("event", "display", f"hidden display {self.display.socket}")

    def shutdown(self, kill_app: bool) -> str:
        text = super().shutdown(kill_app)
        if self.display:
            self.display.close()
        return text

    def do_launch(self, activity=None, timeout=30):
        if self._running():
            raise CmdError(f"ATL runs already (pid {self.proc.pid}): tools/dine dbg fresh relaunches it")
        from ... import gtkdrive   # not at the top: it imports dbg.agent, which imports the targets
        env = without_lldb_env(self.display.env())
        env.update(RUN_FROM_BUILDDIR="1", DINE_PREFIX=str(self.data), ATL_DBG_AGENT=str(self.socket),
                   **gtkdrive.keyring_env(self.data), **gtkdrive.speech_env())
        cmd = ["./android-translation-layer", str(self.apk), *(["-l", activity] if activity else []), "-X", "-Xint"]
        self.socket.unlink(missing_ok=True)
        self.proc = subprocess.Popen(cmd, cwd=paths.ATL_GTK_BUILD, env=env, stdin=subprocess.DEVNULL,
                                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True)
        self._reader = threading.Thread(target=self._read, args=(self.proc,), daemon=True)
        self._reader.start()
        return f"launched {self.apk.name}" + (f" -l {activity}" if activity else "") + f" pid {self.proc.pid}"

    def _read(self, proc: subprocess.Popen) -> None:
        with proc.stdout:
            for raw in proc.stdout:
                self.store.append("syslog", "line", raw.decode(errors="replace").rstrip("\n"))
        status = proc.wait()
        how = f"killed by {signal.Signals(-status).name}" if status < 0 else f"exited with status {status}"
        self.store.append("event", "exited", f"pid {proc.pid} {how}", status=status)

    def do_kill(self, timeout=30):
        if not self._running():
            return "ATL isn't running"
        self._end(self.proc)
        # its exit is logged before the next launch's mark
        self._reader.join(5)
        return f"killed pid {self.proc.pid}"

    def _connect(self, timeout: float) -> socket.socket:
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.settimeout(timeout)
        try:
            s.connect(str(self.socket))
        except (FileNotFoundError, ConnectionRefusedError):
            s.close()
            raise agent.AgentDown from None
        return s

    def _request(self, line: str, timeout: float) -> dict:
        try:
            return agent.request(line, timeout, self._stopped_at, connect=self._connect)
        except agent.AgentClosed as closed:
            try:
                self.proc.wait(2)
            except subprocess.TimeoutExpired:
                raise closed from None
            raise agent.AgentDown from None

    def _no_agent(self) -> str:
        if self.proc is None:
            return self.no_process
        if not self._running():
            return f"ATL exited ({self._exit_text()}): tools/dine dbg fresh"
        return "ATL's debug agent isn't up yet (its window isn't shown): retry, or tools/dine dbg log tail"

    def _went_away(self) -> str:
        return f"ATL exited after the action ({self._exit_text()}): tools/dine dbg log tail"

    def do_ui_back(self, timeout=60):
        self._agent("back")
        try:
            tail, r = self._settle()
        except CmdError:
            if self._running():
                raise
            # Back closed the last activity
            return f"went back; ATL exited ({self._exit_text()})"
        return "went back" + (f"; {BACK_CLOSED[r['result']]}" if r.get("ran") else "") + tail

    def _point(self, arg: str) -> tuple[str, tuple[float, float]]:
        """What `arg` names in replies, and its point in the app window's px: `@X,Y` as given, an
        element's centre from the agent's `at`."""
        if (point := agent.parse_point(arg)) is not None:
            return arg, point
        i = self._pick(arg)
        label = self._ui[i][1]
        try:
            r = self._agent(f"at {i} {json.dumps(label)}")
        except CmdError as e:
            raise self._refusal(label, e) from None
        if "stopped" in r:
            raise CmdError(f"the app is stopped at {r['stopped']}: tools/dine dbg continue")
        return repr(label), (r["x"], r["y"])

    def _touch(self, what: str, x: float, y: float) -> str | None:
        """Where the app stopped during the event, or None."""
        return self._agent(f"touch {what} 0 {x:.2f} {y:.2f}").get("stopped")

    def _settle_input(self, stopped: str | None) -> str:
        """The screen once two walks 0.1 s apart are the same, for at most 3 s: the agent's `settle`
        waits only for an activate, insert or back."""
        if stopped:
            return f"; stopped at {stopped}"
        deadline = time.monotonic() + 3
        last = None
        while True:
            try:
                r = self._request("ls", 8)
            except agent.AgentDown:
                raise CmdError(self._went_away()) from None
            if "stopped" in r:
                return f"; stopped at {r['stopped']}"
            now = r.get("labels")
            if now == last or time.monotonic() > deadline:
                break
            last = now
            time.sleep(0.1)
        self._ui = agent.labels_of(r)
        self._values = agent.values_of(r)
        return "\nscreen: " + agent.screen(self._ui) + ("" if now == last else " (still changing after 3 s)")

    def _refusal(self, label: str, e: CmdError) -> CmdError:
        return _off_screen(repr(label)) if str(e).startswith("off screen") else e

    def do_ui_tap(self, arg=None, window=None, timeout=60):
        if not arg or window is not None:
            raise CmdError("usage: tools/dine dbg ui tap <label|#N|@X,Y> (the gtk target drives the app window)")
        what, (x, y) = self._point(arg)
        stopped = self._touch("down", x, y) or self._touch("up", x, y)
        at = "" if arg.startswith("@") else f" at {x:g},{y:g}"
        return f"tapped {what}{at}" + self._settle_input(stopped)

    def do_ui_drag(self, arg=None, text=None, ms=300, window=None, timeout=60):
        if not arg or not text or not 1 <= ms <= 10000 or window is not None:
            raise CmdError("usage: tools/dine dbg ui drag <from> <to> [--ms 1..10000]")
        a, (x1, y1) = self._point(arg)
        b, (x2, y2) = self._point(text)
        steps = max(1, ms // round(DRAG_STEP * 1000))
        stopped = self._touch("down", x1, y1)
        for i in range(1, steps + 1):
            if stopped:
                break
            time.sleep(DRAG_STEP)
            stopped = self._touch("move", x1 + (x2 - x1) * i / steps, y1 + (y2 - y1) * i / steps)
        stopped = stopped or self._touch("up", x2, y2)
        return f"dragged {a} to {b} in {ms} ms" + self._settle_input(stopped)

    def do_ui_press(self, arg=None, timeout=60):
        from ... import gtkdrive   # not at the top: it imports dbg.agent, which imports the targets
        key = gtkdrive.KEYS.get(arg.lower() if arg else arg)
        if key is None:
            raise CmdError("usage: tools/dine dbg ui press <key>: " + ", ".join(sorted(gtkdrive.KEYS)))
        keyval, keycode = key
        stopped = (self._agent(f"key down {keyval} {keycode}").get("stopped")
                   or self._agent(f"key up {keyval} {keycode}").get("stopped"))
        return f"pressed {arg}" + self._settle_input(stopped)

    def do_ui_screenshot(self, arg=None):
        d = self.store.dir / "screenshots"
        d.mkdir(exist_ok=True)
        path = Path(arg) if arg else d / f"{self.store.cursor:06d}.png"
        try:
            self.display.screenshot(path, self.proc.pid if self._running() else None)
        except DineError as e:
            raise CmdError(str(e)) from None
        return f"screenshot: {path}"
