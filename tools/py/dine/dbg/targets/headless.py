# SPDX-License-Identifier: MIT
"""Linux headless target: ATL's headless build run by the server under its cli host's `-c`, the run's
output as the log, UI as `-c` lines placed by the view-tree dump, lldb attached to it locally."""

from __future__ import annotations

import itertools
import os
import re
import signal
import subprocess
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

from ... import headless, paths, viewtree
from .. import agent, match
from .base import CmdError, Target
from .linuxatl import LinuxAtl
from .lldbcmds import without_lldb_env

# A `tap` of a text no view has: its `tap: no …` comes after the replies to every line sent before
# it, since ATL's main thread runs posted lines in order.
FENCE = re.compile(r"^tap: no (dbg-fence-\d+)$")
REFUSAL = "commands: "   # printed when ATL reads the line, before the main thread runs earlier ones
DRAG_STEP = 0.016


@dataclass
class _Run:
    """One ATL process: its lines go to the request in flight only while it is the current run."""
    proc: subprocess.Popen | None = None
    eof: bool = False
    dumps: int = 0   # dumps sent whose `viewtree: end` hasn't come
    in_dump: bool = False


@dataclass
class _Request:
    nonce: str
    sent: list[str] = field(default_factory=list)
    host: list[str] = field(default_factory=list)   # ATL's own lines before the fence; also logged
    dump: list[str] = field(default_factory=list)   # dump lines, kept out of the log
    refusal: str | None = None
    done: bool = False
    stopped: str | None = None   # where lldb stopped ATL before the fence came


def _num(v: float) -> str:
    return str(int(v)) if float(v).is_integer() else f"{v:g}"


def _parse(dump: list[str]) -> viewtree.Tree:
    try:
        return viewtree.Tree.parse(dump)
    except ValueError as e:
        raise CmdError(f"ATL's view-tree dump is broken: {e}") from None


def _label(node: viewtree.Node) -> str:
    # one line per view in `ls` and on `screen:`
    return node.text.replace("\n", "\\n") if node.text else f"(empty {node.cls.rpartition('.')[2]})"


class HeadlessTarget(LinuxAtl, Target):
    name = "headless"
    rebuild = "tools/dine linux build atl-headless"

    @classmethod
    def build(cls) -> Path:
        return paths.ATL_HEADLESS_BUILD

    @classmethod
    def preflight(cls, app: str) -> None:
        cls.check_build(app, "view-tree dump")

    def __init__(self, store, app):
        super().__init__(store, app)
        self.apk = Path(app).resolve()
        self.proc: subprocess.Popen | None = None
        self.atl: headless.Atl | None = None
        self.host = None
        # kept across launches, as an installed app keeps its data
        self.data = store.dir / "data"
        self._run = _Run()
        self._req: _Request | None = None
        self._cond = threading.Condition()
        # ui commands run on the server's connection threads; one at a time owns the pipe
        self._lock = threading.Lock()
        self._nonces = itertools.count(1)
        self._nodes: list[viewtree.Node] = []   # text views of the last `ls` or screen, for #N

    def setup(self) -> None:
        self.data.mkdir(exist_ok=True)

    def do_launch(self, activity=None, timeout=30):
        if self._running():
            raise CmdError(f"ATL runs already (pid {self.proc.pid}): tools/dine dbg fresh relaunches it")
        if self.atl:
            self.atl.stop()
        run = _Run()

        def spawn(cmd, **kw):
            run.proc = subprocess.Popen(cmd, start_new_session=True, **kw)
            return run.proc
        with self._cond:
            self._run = run
        self._nodes = []
        # the cli host lets the server's lldb, a sibling, attach (main.c)
        env = headless.env(without_lldb_env(dict(os.environ)), self.data, {"ATL_DBG_ATTACH": "1"})
        self.atl = headless.Atl(headless.command(self.apk, activity), self.build(), env,
                                lambda text, t: self._on_line(run, text), spawn, self._end)
        self.proc = run.proc
        return f"launched {self.apk.name}" + (f" -l {activity}" if activity else "") + f" pid {self.proc.pid}"

    def _on_line(self, run: _Run, text: str | None) -> None:
        if text is None:
            status = run.proc.wait()
            how = f"killed by {signal.Signals(-status).name}" if status < 0 else f"exited with status {status}"
            self.store.append("event", "exited", f"pid {run.proc.pid} {how}", status=status)
            with self._cond:
                run.eof = True
                self._cond.notify_all()
            return
        app_line = bool(viewtree.LOG_LINE.match(text))
        with self._cond:
            req = self._req if run is self._run else None
            if run.dumps and (run.in_dump or text.startswith("viewtree: ")) and not app_line \
                    and not text.startswith(REFUSAL):
                run.in_dump = text != viewtree.END
                run.dumps -= not run.in_dump
                if req:
                    req.dump.append(text)
                return
            if m := FENCE.match(text):
                if req and m[1] == req.nonce:
                    req.done = True
                elif req:
                    # a timed-out request's: what came before it was that request's
                    req.host.clear()
                    req.dump.clear()
                self._cond.notify_all()
                return
            if req and not app_line:
                if text.startswith(REFUSAL):
                    if any(text.endswith(f'; not "{line}"') for line in req.sent):
                        req.refusal = text
                else:
                    req.host.append(text)
        self.store.append("syslog", "line", text)

    def do_kill(self, timeout=30):
        if not self._running():
            return "ATL isn't running"
        # its exit is logged before the next launch's mark
        self.atl.stop()
        return f"killed pid {self.proc.pid}"

    def _not_running(self) -> str:
        if self.proc is None:
            return self.no_process
        return f"ATL exited ({self._exit_text()}): tools/dine dbg fresh"

    def _went_away(self) -> str:
        return f"ATL exited ({self._exit_text()}): tools/dine dbg log tail"

    def _send(self, lines: list, timeout: float = 10) -> _Request:
        """Sends `lines` (a number: seconds to sleep between two), then the fence; waits for the fence's
        answer, ATL's exit or a stop."""
        if where := self._stopped_at():
            raise CmdError(f"ATL is stopped at {where} and can't take UI input: tools/dine dbg continue")
        if not self._running():
            raise CmdError(self._not_running())
        deadline = time.monotonic() + timeout
        if not self._lock.acquire(timeout=timeout):
            raise CmdError("another ui command still waits for ATL: retry")
        try:
            req = _Request(f"dbg-fence-{next(self._nonces)}")
            # a relaunch meanwhile gets none of this request's lines
            run, atl = self._run, self.atl
            with self._cond:
                self._req = req
            try:
                for line in [*lines, f"tap {req.nonce}"]:
                    if not isinstance(line, str):
                        time.sleep(line)
                        continue
                    if line == "dump":
                        with self._cond:
                            run.dumps += 1
                    req.sent.append(line)
                    atl.send(line)
                with self._cond:
                    while not req.done and not run.eof:
                        if where := self._stopped_at():
                            req.stopped = where
                            break
                        if (left := deadline - time.monotonic()) <= 0:
                            raise CmdError(f"ATL's main thread didn't answer within {timeout:g}s (busy?): "
                                           "tools/dine dbg log tail")
                        self._cond.wait(min(left, 0.25))
            except headless.Gone:
                pass
            finally:
                with self._cond:
                    self._req = None
        finally:
            self._lock.release()
        if req.refusal:
            raise CmdError(f"ATL refused it: {req.refusal}")
        if not req.done and req.stopped is None:
            if run is not self._run:
                raise CmdError("ATL was relaunched before it answered: retry")
            raise CmdError(self._went_away())
        return req

    def _tree(self, timeout: float = 10) -> viewtree.Tree:
        req = self._send(["dump"], timeout)
        if req.stopped:
            raise CmdError(f"ATL stopped at {req.stopped} before it dumped its views: tools/dine dbg continue")
        return _parse(req.dump)

    def _text_views(self, timeout: float = 10) -> tuple[viewtree.Tree, list[viewtree.Node]]:
        tree = self._tree(timeout)
        self._nodes = [n for n in tree.nodes if n.text is not None]
        return tree, self._nodes

    def do_ui_ls(self, timeout=60):
        # inside the client's own timeout: `dbg fresh` polls with 10 s
        tree, nodes = self._text_views(max(0.1, min(10, timeout - 1)))
        if not tree.nodes:
            return "(no accessibility elements)"
        return "\n".join(f"#{i} {_label(n)}" + (f" ({', '.join(n.states)})" if n.states else "")
                         for i, n in enumerate(nodes)) or "(no text views)"

    def ui_find(self, label: str, timeout: float) -> str | None:
        """None also while ATL can't answer: the wait's own stop and exit checks report those."""
        if self._stopped_at() or not self._running():
            return None
        m = match.loose(label)
        try:
            _, nodes = self._text_views(min(timeout, 2))
        except CmdError:
            return None
        return next((_label(n) for n in nodes if m(_label(n))), None)

    def _pick(self, arg: str) -> viewtree.Node:
        """`#N` from the last `ls` or screen; a label from a dump now."""
        if arg.startswith("#") and arg[1:].isdigit():
            i = int(arg[1:])
            if i >= len(self._nodes):
                raise CmdError(f"no {arg} in the last `ui ls` ({len(self._nodes)} text views)")
            return self._nodes[i]
        _, nodes = self._text_views()
        return nodes[agent.pick([(True, _label(n)) for n in nodes], arg)]

    def _point(self, arg: str) -> tuple[str, tuple[float, float]]:
        """What `arg` names in replies, and its point in window px: `@X,Y` as given, a view's centre."""
        if (point := agent.parse_point(arg)) is not None:
            return arg, point
        node = self._pick(arg)
        return repr(_label(node)), node.centre

    def _settle(self, req: _Request | None = None) -> str:
        """The screen once two dumps 0.1 s apart are the same, for at most 3 s."""
        if req is not None and req.stopped:
            return f"; stopped at {req.stopped}"
        deadline = time.monotonic() + 3
        last = None
        while True:
            req = self._send(["dump"])
            if req.stopped:
                return f"; stopped at {req.stopped}"
            tree = _parse(req.dump)
            now = (tree.nodes, tree.windows)
            if now == last or time.monotonic() > deadline:
                break
            last = now
            time.sleep(0.1)
        self._nodes = [n for n in tree.nodes if n.text is not None]
        screen = " | ".join(dict.fromkeys(_label(n) for n in self._nodes)) or "(no text views)"
        return "\nscreen: " + screen + ("" if now == last else " (still changing after 3 s)")

    def _tap_line(self, node: viewtree.Node) -> str:
        """`tap <text>`, when that names this view alone: ATL then says whether it is on screen."""
        same = [n for n in self._nodes if n.text == node.text]
        if not node.text or "\n" in node.text or len(same) > 1:
            x, y = node.centre
            why = "has no text" if not node.text else "holds a newline" if "\n" in node.text \
                else f"shares its text with {len(same) - 1} more"
            raise CmdError(f"{_label(node)!r} {why}: tap its centre, tools/dine dbg ui tap @{x},{y}")
        return f"tap {node.text}"

    def _tap(self, arg: str, verb: str) -> str:
        if (point := agent.parse_point(arg)) is not None:
            x, y = map(_num, point)
            req = self._send([f"touch down 0 {x} {y}", f"touch up 0 {x} {y}"])
            return f"{verb} {arg}" + self._settle(req)
        node = self._pick(arg)
        req = self._send([self._tap_line(node)])
        reply = next((l for l in req.host if l.startswith("tap: ")), None)
        if reply == f"tap: off screen {node.text}":
            raise CmdError(f"{node.text!r} is off screen (cut off by a parent's bounds): "
                           "scroll it in with tools/dine dbg ui drag, then tap it")
        if reply == f"tap: no {node.text}":
            raise CmdError(f"no view shows {node.text!r} any more: tools/dine dbg ui ls")
        at = reply.removeprefix(f"tap: {node.text} ") if reply else None
        return f"{verb} {node.text!r}" + (f" at {at}" if at else "") + self._settle(req)

    def do_ui_tap(self, arg=None, window=None, timeout=60):
        if not arg or window is not None:
            raise CmdError("usage: tools/dine dbg ui tap <label|#N|@X,Y> (the headless target has one window)")
        return self._tap(arg, "tapped")

    def do_ui_activate(self, arg=None, timeout=60):
        if not arg:
            raise CmdError("usage: tools/dine dbg ui activate <label|#N>")
        return self._tap(arg, "activated")

    def do_ui_drag(self, arg=None, text=None, ms=300, window=None, timeout=60):
        if not arg or not text or not 1 <= ms <= 10000 or window is not None:
            raise CmdError("usage: tools/dine dbg ui drag <from> <to> [--ms 1..10000]")
        a, (x1, y1) = self._point(arg)
        b, (x2, y2) = self._point(text)
        steps = max(1, ms // round(DRAG_STEP * 1000))
        lines = [f"touch down 0 {_num(x1)} {_num(y1)}"]
        for i in range(1, steps + 1):
            lines += [DRAG_STEP, f"touch move 0 {_num(x1 + (x2 - x1) * i / steps)} {_num(y1 + (y2 - y1) * i / steps)}"]
        lines.append(f"touch up 0 {_num(x2)} {_num(y2)}")
        req = self._send(lines, ms / 1000 + 10)
        return f"dragged {a} to {b} in {ms} ms" + self._settle(req)

    def do_ui_press(self, arg=None, timeout=60):
        key = headless.KEYS.get(arg.lower() if arg else arg)
        if key is None:
            raise CmdError("usage: tools/dine dbg ui press <key>: " + ", ".join(sorted(headless.KEYS)))
        code, char = key
        req = self._send([f"key down {code} 0 {char}", f"key up {code} 0 {char}"])
        return f"pressed {arg}" + self._settle(req)

    def do_ui_insert(self, arg=None, text=None, timeout=60):
        if not arg or text is None:
            raise CmdError("usage: tools/dine dbg ui insert <label|#N|@X,Y> <text>")
        what, (x, y) = self._point(arg)
        # the toolkit's own tap on the field, as a tap on a UIKit field: focus and the keyboard
        req = self._send([f"text tap {_num(x)} {_num(y)}"])
        if any(l.startswith("text: no field at ") for l in req.host):
            raise CmdError(f"no text field at {what} ({_num(x)},{_num(y)})")
        self._settle(req)
        req = self._send([headless.wire("text", ("commit", text))])
        if "text: no field" in req.host:
            raise CmdError(f"{what} takes no text (no keyboard came up for it)")
        if "edit: refused" in req.host:
            raise CmdError(f"{what} refuses edits (it has no key listener)")
        return f"inserted {text!r} into {what}" + self._settle(req)

    def do_ui_back(self, timeout=60):
        try:
            req = self._send(["back"])
        except CmdError:
            if self.proc is None or self._running():
                raise
            return f"went back; ATL exited ({self._exit_text()})"
        host = "".join(f"; {l}" for l in req.host if l.startswith("host: "))
        return "went back" + host + self._settle(req)
