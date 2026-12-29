#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""tools/dine test app-ui: dine-atl's test APKs as scenarios on the headless ATL build over its -c,
with --one-process on the headless build for several apps in one process, with --gtk on the gtk build
through its agent, or with --ios in Dine on the phone.

The scenarios are the modules in the area folders of dine-atl/tests/app-ui/ (its README has the format);
each runs as one ATL process, a row `<area>:<scenario>` graded pass, fail or timeout against the suite's
expectations/ for the target.
"""

import argparse
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import apk
import common
import expect
import scenario
from common import JOBS, ROOT, new_run_dir, parallel, stop_on_signals
import uidrive.client

from dine import gtkdrive, headless, iosdrive
from dine.dbg import agent
from dine.dbg.targets.base import CmdError
from dine.paths import ATL_GTK_BUILD, ATL_HEADLESS_BUILD, ATL_HEADLESS_ONE_BUILD, DineError
from scenario import (GOLDENS, GTK, HEADLESS, HEADLESS_ONE, IOS, SUITE, TARGETS, Apk, At, Command, Ctx, Failed, Scenario, Start, Stream,
                      Sweep, Target, TimedOut)

OUT = ROOT / "out/tests/app-ui"
BUILDS = {"headless": ATL_HEADLESS_BUILD, "headless-one": ATL_HEADLESS_ONE_BUILD, "gtk": ATL_GTK_BUILD,
          "ios": ROOT / "out/ios/build/dine-atl"}


NO_AREAS = {"apks", "desktop", "expectations", "goldens"}   # the suite's folders without row modules


def load(suite: Path) -> dict[str, Scenario | Sweep]:
    """The rows of every module in an area folder, as <area>:<name>."""
    rows = {}
    if str(suite) not in sys.path:
        sys.path.insert(0, str(suite))   # the modules' `shared`
    for path in sorted(p for p in suite.glob("*/*.py") if p.parent.name not in NO_AREAS):
        area = path.parent.name
        spec = importlib.util.spec_from_file_location(f"appui_{area}_{path.stem}", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        for sc in module.SCENARIOS:
            name = f"{area}:{sc.name}"
            if name in rows:
                sys.exit(f"{path}: a second scenario {name}")
            for t in sc.targets:
                if t not in TARGETS:
                    sys.exit(f"{path}: {sc.name} names target {t}; there are: {', '.join(TARGETS)}")
            rows[name] = sc
    return rows


def apk_file(a: Apk, apks: Path) -> Path:
    return a.file or apks / f"{a.name}.apk"


def command(starts: tuple[Start, ...], apks: Path) -> list[str]:
    first, *later = starts
    return [*first.wrap, *headless.command(apk_file(first.apk, apks), first.activity, first.dpi, first.back, first.vm_args,
                                          first.jit, [(apk_file(s.apk, apks), s.activity) for s in later])]


def gtk_command(start: Start, apks: Path) -> list[str]:
    return [*start.wrap, *gtkdrive.command(apk_file(start.apk, apks), start.activity, start.vm_args, start.jit)]


class Process:
    """A row's ATL with its output in `stream`, `lines` and the row's `log` (sent commands as
    `> <line>`, replies as `< <json>`)."""

    def __init__(self, argv: list[str], work: Path, build: Path, env: dict[str, str]):
        self.stream = Stream()
        self.lines: list[str] = []
        self._lock = threading.Lock()
        self._log = open(work / "log", "wb")

        def on_line(text: str | None, t: float) -> None:
            if text is None:
                self.stream.close()
                return
            self.note(text)
            with self._lock:
                self.lines.append(text)
            self.stream.feed(text)

        try:
            self.atl = headless.Atl(argv, build, env, on_line, spawn=common.spawn, end=common.end)
        except BaseException:
            self._log.close()
            raise

    def note(self, text: str) -> None:
        with self._lock:
            self._log.write(text.encode(errors="surrogateescape") + b"\n")

    def wait(self, timeout: float) -> int | None:
        return self.atl.wait(timeout)

    def stop(self) -> int | None:
        """The status ATL had ended with by itself, else None."""
        status = self.atl.stop()
        self._log.close()
        return status


class HeadlessSession(Process):
    """A row's ATL under the cli host's -c."""

    def __init__(self, sc: Scenario, work: Path, apks: Path, build: Path):
        super().__init__(command(sc.starts, apks), work, build,
                         headless.env(os.environ, work / "data",
                                      {**sc.starts[0].env, "DINE_TEST_FIXTURES": str(apks)}))
        self._apks = apks
        self.prefix = work / "data"

    centre = staticmethod(scenario.tree_centre)

    def file(self, a: Apk) -> Path:
        return apk_file(a, self._apks)

    def reports(self) -> list[str]:
        return [p.read_text() for p in sorted((self.prefix / "reports").glob("*.txt"))]

    def send(self, cmd: Command) -> None:
        args = cmd.args
        if cmd.verb == "freeze":
            self.note(f"> freeze {args[0]:g} s")
            self.atl.freeze(args[0])
            return
        if cmd.verb == "start":
            if not args[1]:
                raise Failed(f"start({args[0].name}) names no activity")
            args = (args[1], self.file(args[0]))
        line = headless.wire(cmd.verb, args, cmd.app)
        self.note(f"> {line}")
        try:
            self.atl.send(line)
        except headless.Gone as e:
            raise Failed(str(e)) from None

    def ended(self, app: int) -> str:
        return rf"^atl: app {app} ended: \S+ (-?\d+)$"


class GtkSession(Process):
    """A row's ATL gtk build on the run's display, driven through its agent."""

    def __init__(self, sc: Scenario, work: Path, apks: Path, build: Path):
        self.dir = Path(tempfile.mkdtemp(prefix="dine-gtk-"))   # a run dir is too long for sun_path's 107 bytes
        sock = self.dir / "agent.sock"
        try:
            super().__init__(gtk_command(sc.start, apks), work, build,
                             gtkdrive.env(os.environ, work / "data", sock, sc.start.env))
        except BaseException:
            shutil.rmtree(self.dir, ignore_errors=True)
            raise
        self.agent = gtkdrive.Agent(sock, self._gone)
        a = self.agent
        self._verbs = {
            "back": a.back, "touch": a.touch, "activate": a.activate, "state": a.state, "settle": a.settle,
            "gdkkey": a.key, "dump": a.dump, "ls": lambda: a.ask("ls"),
            "insert": lambda hint, text, *key: a.insert(hint, text, tuple(key) or None),
        }

    def _gone(self) -> str | None:
        rc = self.atl.poll()
        return None if rc is None else f"ATL ended, exit status {rc}"

    def send(self, cmd: Command) -> dict:
        self.note(f"> {' '.join([cmd.verb, *map(str, cmd.args)])}")
        try:
            reply = self._verbs[cmd.verb](*cmd.args)
        except gtkdrive.AgentError as e:
            raise Failed(str(e)) from None
        self.note(f"< {json.dumps(reply)}")
        return reply

    def centre(self, at: At, ctx: Ctx) -> tuple[float, float]:
        if at.cls or at.nth is not None or at.tree:
            raise Failed("on gtk, at() takes a label: the agent's at")
        try:
            return self.agent.at(at.text)
        except gtkdrive.AgentError as e:
            raise Failed(str(e)) from None

    @property
    def crash_agent(self) -> Path:
        """The agent's socket of the crash window's process: there once the window is shown."""
        return self.agent.path.with_name(self.agent.path.name + ".crash-window")

    def close_crash_window(self, *shown: str, close: str) -> None:
        """Waits for the crash window with these labels, clicks `close`, waits for its process to end."""
        window = gtkdrive.Agent(self.crash_agent, lambda: None)
        try:
            labels = [label for _, label in window.wait_label(shown[0])]
            self.note(f"# crash window: {labels}")
            if missing := [label for label in shown if label not in labels]:
                raise Failed(f"the crash window shows no {missing}, but {labels}")
            window.activate(close)
        except gtkdrive.AgentError as e:
            raise Failed(f"the crash window: {e}") from None
        if not window.wait_end(20):
            raise Failed("the crash window's process still runs after its close")

    def stop(self) -> int | None:
        status = super().stop()
        shutil.rmtree(self.dir, ignore_errors=True)
        return status


_ENDED = re.compile(r"^nav: app ended .* (-?\d+)$")
_ENDING = "nav: app ending "
_EXIT = "nav: container dismissed exit"
_DUMPED = "artbridge: dump done"   # native/artbridge/dev.cpp's, behind the sent dump's lines
GONE = -1000   # stop()'s status when Dine's process is gone: no exit status
END_GRACE = 1.5   # s: ART aborts Dine just after an app's end when its thread exits attached
DUMP_ARRIVES = 10   # s from the dump's reply until its lines reached the capture


class IosSession:
    """A row's Dine on the phone, launched fresh (one VM per process), its APK started through Dine's dev
    control; system verbs through the control, input through uidrive's agent, output the debug server's
    capture of Dine's syslog."""

    phone: iosdrive.Phone | None = None   # the run's, set by main
    request = staticmethod(agent.request)   # uidrive's agent
    control = staticmethod(iosdrive.control)

    def __init__(self, sc: Scenario, work: Path, apks: Path, build: Path):
        self.stream = Stream()
        self.lines: list[str] = []
        self._lock = threading.Lock()
        self._work = work
        self._log = open(work / "log", "wb")
        self._stopped = threading.Event()
        self._started: list[tuple[str, str]] = []   # the row's apps: bundle path, title
        self._ends: list[int] = []   # the ended apps' statuses
        self._goes = False   # an app ends and its container may still be there
        self._status: int | None = None
        self._close_at: float | None = None
        self._closed = False   # the stream: lines read after it still go to `lines`, for faults()
        self._ended_at: float | None = None
        self._dumps = 0
        self._lost: str | None = None   # the capture ended: no row can be read
        self._ls: dict = {"labels": [], "values": [], "frames": []}
        self._screen: tuple[float, float] | None = None
        try:
            try:
                after = self._launch(sc.start)
            except iosdrive.Dead as e:
                self._keep_last_lines(e)
                raise Failed(str(e)) from None
        except BaseException:
            with self._lock:
                self._log.close()
            raise
        self._reader = threading.Thread(target=self._read, args=(after,), daemon=True)
        self._reader.start()

    def _launch(self, start: Start) -> int:
        """A fresh Dine with the row's APK started: the seq its lines come after. The variables come with the launch: the
        VM reads some before an app starts."""
        env = dict(start.env)
        if "DINE_TEST_SCENARIO" in env:
            env["DINE_TEST_FIXTURES"] = str(Path(start.apk.bundled).parent)

        def request(pid: int) -> None:
            self.pid = pid
            self._started.clear()   # an earlier try's
            self._start(start.apk, start.activity, None, quiet=True)
        self.pid, after = self.phone.start(self.control, env, self.note, request)
        return after

    def _keep_last_lines(self, dead: iosdrive.Dead) -> None:
        self.pid = dead.pid
        self.note(f"# {dead}")
        if dead.silent:
            self._stacks()
        reader = threading.Thread(target=self._read, args=(dead.after,), daemon=True)
        reader.start()
        time.sleep(iosdrive.Run.GONE_GRACE)
        self._stopped.set()
        reader.join(1)

    def note(self, text: str) -> None:
        with self._lock:
            if not self._log.closed:
                self._log.write(text.encode(errors="surrogateescape") + b"\n")

    def _read(self, after: int) -> None:
        lost = iosdrive.read(self.phone.events, self.phone.subsystem, self.pid, after, self._done, self._take)
        if lost:
            self._lost = lost
            self.note(f"# {self._lost}")
            self.stream.close()

    def _take(self, category: str | None, line: str) -> None:
        if category is None:   # other subsystems' (UIKit, SwiftUI, uidrive): for faults() alone, no row reads them
            self.note(line)
            with self._lock:
                self.lines.append(line)
            return
        self._line(line)

    def _line(self, line: str) -> None:
        self.note(line)
        with self._lock:
            self.lines.append(line)
        text = scenario.strip(line)
        if text == _DUMPED:
            self._dumps += 1
        if self._closed:
            return
        self.stream.feed(line)
        # Dine logs an app's end ahead of its last relayed lines: the output reads on a little past it. The
        # container goes from the start of the end on, before it or after it; an app in the back has none
        if text.startswith(_ENDING):
            self._goes = True
        elif text == _EXIT:
            self._goes = False
            if self._status is not None:
                self._close_at = time.monotonic()
        elif m := _ENDED.match(text):
            self._ends.append(int(m[1]))
            if self._started and len(self._ends) >= len(self._started):
                self._status = next((s for s in self._ends if s), 0)   # the cli host's rule
                self._ended_at = time.monotonic()
                self._close_at = self._ended_at + (2 if self._goes else 0.3)

    def _done(self) -> bool:
        if self._close_at is not None and time.monotonic() >= self._close_at and not self._closed:
            self._closed = True
            self.stream.close()
        return self._stopped.is_set()

    def _start(self, apk: Apk, activity: str | None, title: str | None, quiet: bool = False) -> dict:
        runs = sum(bundled == apk.bundled for bundled, _ in self._started)
        title = title or (f"{apk.name} {runs + 1}" if runs else apk.name)   # Dine's lines about an app name it by its title
        self._started.append((apk.bundled, title))   # before: its end may come before the reply
        return self._control(iosdrive.start_line(apk.bundled, activity, title), quiet=quiet)

    def _control(self, line: str, timeout: float = 10, quiet: bool = False) -> dict:
        """quiet: no answer raises Down, for iosdrive.Phone.start."""
        self.note(f"> control {line}")
        reply = self._ask(line, timeout, quiet)
        self.note(f"< {json.dumps(reply)}")
        return reply

    def _ask(self, line: str, timeout: float = 10, quiet: bool = False) -> dict:
        verb = line.split(" ", 1)[0]
        try:
            return iosdrive.send(line, timeout, self.control, self.note, self._stacks)
        except iosdrive.Down as e:
            if quiet:
                raise
            if isinstance(e, iosdrive.Unsent):
                raise iosdrive.Abort(f"`{verb}`: {e}, twice: the phone's link is down") from None
            raise Failed(f"`{verb}`: {e}") from None
        except CmdError as e:
            raise Failed(f"`{verb}`: {e}") from None

    def _stacks(self) -> None:
        path = self._work / f"stacks-{self.pid}"
        self.note(f"# no reply: every thread's stack goes to {path}")
        self.phone.stacks(path)

    def _agent(self, line: str, timeout: float = 10) -> dict:
        self.note(f"> agent {line}")
        verb = line.split(" ", 1)[0]
        for attempt in (1, 2):
            try:
                reply = self.request(line, timeout)
                break
            except agent.AgentUnreachable as e:   # unsent: the phone's link stalls now and then (:=bug-tracker::TOOL-13=:)
                self.note(f"# {e}")
                if attempt == 2:
                    raise iosdrive.Abort(f"uidrive `{verb}`: {e}, twice: the phone's link is down") from None
            except (CmdError, agent.AgentDown) as e:
                raise Failed(f"uidrive `{verb}`: {e or 'nothing listens'}") from None
        self.note(f"< {json.dumps(reply)}"[:2000])
        return reply

    def _act(self, line: str, timeout: float = 10) -> dict:
        """An agent action, then the screen it led to (`settle`): its reply."""
        self._agent(line, timeout)
        r = self._agent("settle 3000", 8)
        self._ls = r
        if not r.get("ran"):
            raise Failed(f"Dine's main thread didn't run `{line.split(' ', 1)[0]}` within 3 s")
        return r

    def _index(self, label: str) -> int:
        """The element with exactly that label, an accessibility element before a container."""
        self._ls = self._agent("ls")
        hits = [i for i, l in enumerate(agent.labels_of(self._ls)) if l[1] == label]
        if not hits:
            raise Failed(f"no {label!r} on screen; labels: {agent.screen(agent.labels_of(self._ls))}")
        return next((i for i in hits if agent.labels_of(self._ls)[i][0]), hits[0])

    def _window_button(self, i: int) -> str:
        """The label, in the phone's language, of button `i` of Dine's open window."""
        shown = self._control("windows")["windows"]
        if not shown:
            raise Failed("no window of Dine's is open")
        return shown[0]["buttons"][i]

    def _point(self, label: str) -> tuple[int, int]:
        i = self._index(label)
        if self._screen is None:
            self._screen = agent.screen_size(self._agent("windows")["windows"])
        try:
            return agent.centre(label, agent.frames_of(self._ls)[i], self._screen)
        except (CmdError, IndexError) as e:
            raise Failed(str(e) or f"no frame for {label!r}") from None

    def _app(self, app: int) -> tuple[str, str]:
        """The bundle path and the title of the row's app `app`."""
        if app > len(self._started):
            raise Failed(f"app {app} hasn't started")
        return self._started[app - 1]

    def _in_front(self, app: int, verb: str) -> None:
        """Input goes to the screen: the app has to be on it."""
        apk, _ = self._app(app)
        front = next((a["apk"] for a in self._control("apps")["apps"] if a["front"]), None)
        if front != apk:
            raise Failed(f"{verb} for app {app}, {apk}, but {front or 'no app'} is in front")

    def ended(self, app: int) -> str:
        return rf"^nav: app ended {re.escape(self._app(app)[1])} (-?\d+)$"

    def reports(self) -> list[str]:
        return [r["text"] for r in self._control("reports")["reports"]]

    def send(self, cmd: Command) -> dict:
        verb, args = cmd.verb, cmd.args
        if verb == "start":
            self._settled()   # an ended app's container may still go
            return self._start(args[0], args[1], args[2])
        if verb in ("back", "minimize", "restore", "close", "wait", "dump"):
            line = f"{verb} {self._app(cmd.app)[0]}" if cmd.app else verb
            return self._dump(line) if verb == "dump" else self._control(line)
        if cmd.app:
            self._in_front(cmd.app, verb)
        if verb == "away":
            self.note(f"> away {args[0]:g} s")
            try:
                self.phone.away(args[0])
            except DineError as e:
                raise Failed(f"away: {e}") from None
            return {"ok": True}
        if verb == "ls":
            self._ls = self._agent("ls")
            return self._ls
        if verb in ("activate", "declined"):
            label = args[0]
            r = self._act(f"activate {self._index(label)} {json.dumps(label)}")
            if agent.declined(r) != (verb == "declined"):
                raise Failed(f"{label!r} " + ("declined the activation" if verb == "activate" else
                                              "took the activation, want it declined"))
            return r
        if verb == "insert":
            hint, text = args[0], args[1]
            r = self._act(f"insert {self._index(hint)} {json.dumps([hint, text])}")
            if agent.declined(r):
                raise Failed(f"{hint!r} takes no text")
            return r
        if verb in ("tap", "tap_window"):
            self._settled()
            x, y = self._point(args[0] if verb == "tap" else self._window_button(args[0]))
            return self._act(uidrive.client.gesture_line([[(x, y, 0), (x, y, 60)]]))
        if verb == "drag":
            x1, y1, x2, y2, ms = args
            self._settled()
            return self._act(uidrive.client.gesture_line([[(x1, y1, 0), (x2, y2, ms)]]), ms / 1000 + 10)
        if verb == "press":
            usage = uidrive.client.KEYS[args[0]]
            self._settled()
            self._agent(f"key down {usage}")
            return self._act(f"key up {usage}")
        if verb == "appearance":
            return self._act(f"appearance {args[0]}")
        raise Failed(f"{verb} isn't a verb of the ios session")

    def _settled(self) -> None:
        """Real input, or a next app, once Dine's screen takes it: UIKit drops touches and keys while a present or
        dismiss runs, as the container's present after a start or restore."""
        self.note("> control settled (polled)")
        if problem := iosdrive.settle(lambda: self._ask("settled"), iosdrive.SETTLES):
            raise Failed(problem)

    def _dump(self, line: str) -> dict:
        """The control's dump, once its lines reached `lines`: the barrier faults() reads to. A first layout's
        dump ends with the same line, so the wait is for artbridge's line behind the sent one."""
        before = self._dumps
        reply = self._control(line)
        until = time.monotonic() + DUMP_ARRIVES
        while self._dumps == before and not self._lost:
            if time.monotonic() >= until:
                raise Failed(f"the dump's {_DUMPED!r} didn't reach the syslog in {DUMP_ARRIVES} s")
            time.sleep(0.05)
        return reply

    def centre(self, at: At, ctx: Ctx) -> tuple[int, int]:
        if at.cls or at.nth is not None or at.tree:
            raise Failed("on ios, at() takes a label: its frame in the agent's ls")
        return self._point(at.text)

    def wait(self, timeout: float) -> int | None:
        until = time.monotonic() + timeout
        while not self.stream.ended and time.monotonic() < until:
            time.sleep(0.05)
        return self._status if self.stream.ended else None

    def stop(self) -> int | None:
        """The status the row's apps ended with, all of them, or GONE for a Dine that died; else None."""
        if self._ended_at is not None:
            time.sleep(max(0.0, self._ended_at + END_GRACE - time.monotonic()))
        self._stopped.set()
        self._reader.join(1)
        try:
            if self._lost:
                raise iosdrive.Abort(self._lost)
            status = self._status
            if not self.phone.alive(self.pid):
                self.note(f"# Dine pid {self.pid} is gone")
                status = GONE
            return status
        finally:
            with self._lock:
                self._log.close()


SWEEP_TRIES = 3   # of a sweep's run in which another call than the counted one came at its n

SESSIONS = {HEADLESS.name: HeadlessSession, HEADLESS_ONE.name: HeadlessSession, GTK.name: GtkSession, IOS.name: IosSession}


def run_row(name: str, sc: Scenario, target: Target, work: Path, apks: Path, build: Path,
            update_goldens: bool) -> tuple[str, str, str | None]:
    """(name, status, problem)"""
    reason = scenario.unsupported(sc, target)
    if reason:
        return name, "fail", reason
    sc = sc.for_target(target)
    work.mkdir(parents=True)
    (work / "data").mkdir()
    try:
        session = SESSIONS[target.name](sc, work, apks, build)
    except Failed as e:
        return name, "fail", f"{e} (log: {work / 'log'})"
    status, problem = "pass", None
    try:
        scenario.play(sc, session, GOLDENS, build, time.monotonic() + (sc.timeout or target.timeout or scenario.TIMEOUT), update_goldens,
                      target.line_timeout)
    except Failed as e:
        status, problem = "fail", str(e)
    except TimedOut as e:
        status, problem = "timeout", str(e)
    finally:
        rc = session.stop()
    if status == "pass" and rc == GONE:
        status, problem = "fail", "Dine's process is gone"
    elif status == "pass" and rc is not None and not scenario.ends_by_itself(sc):
        status, problem = "fail", f"ATL ended by itself, exit status {rc}"
    if status == "pass":
        fault = scenario.faults(session.lines, sc.forbid, sc.allow, target.faults, scenario.endings(sc))
        if fault:
            status, problem = "fail", f"in the log: {fault}"
    return name, status, problem and f"{problem} (log: {work / 'log'})"


def run_rows(rows: dict[str, Scenario], run: Callable[[str], tuple], jobs: int) -> list[tuple]:
    """`serial` rows one at a time after the others: a row whose checks read a clock runs alone."""
    names = sorted(rows)
    together, alone = [n for n in names if not rows[n].serial], [n for n in names if rows[n].serial]
    return ((parallel(run, together, jobs, "app-ui") if together else [])
            + (parallel(run, alone, 1, "app-ui (serial)") if alone else []))


def run_sweeps(sweeps: dict[str, Sweep], run: Callable[[str, Scenario], tuple], runs: Path, jobs: int) -> list[tuple]:
    """run(name, scenario) plays one into runs/<name>. A run that passed leaves no directory."""
    def play(name: str, n: int) -> tuple[scenario.FailRun | None, str | None]:
        work = runs / name.replace(":", "-") / str(n)
        shutil.rmtree(work, ignore_errors=True)   # an earlier try's
        _, status, problem = run(f"{name}/{n}", sweeps[name].run(n))
        lines = (work / "log").read_text(errors="replace").splitlines() if (work / "log").exists() else []
        return scenario.fail_run(lines), problem

    counted = {}
    problems: dict[str, list[str]] = {name: [] for name in sweeps}
    for name, (found, problem) in parallel(lambda name: (name, play(name, 0)), sorted(sweeps), jobs, "sweeps, counting"):
        counted[name] = found.members if found else ()
        if problem or not found:
            problems[name].append(f"0: {problem or 'no count'}")
        elif found.calls < sweeps[name].at_least:
            problems[name].append(f"0: {found.calls} calls, want at least {sweeps[name].at_least}")

    def fail_one(item: tuple[str, int, str]) -> tuple[str, int, int, str | None, str | None]:
        name, n, member = item
        for tries in range(1, SWEEP_TRIES + 1):
            found, problem = play(name, n)
            other = scenario.fail_run_problem(sweeps[name], member, found)
            if problem or not found or found.hit == member:   # else a call moved: the loop's own come as messages do
                break
        problem = problem or other
        if not problem:
            shutil.rmtree(runs / name.replace(":", "-") / str(n))
        return name, n, tries, found and found.ended, problem and f"{n} ({member}): {problem}"

    items = [(name, n, member) for name, members in sorted(counted.items()) if not problems[name]
             for n, member in enumerate(members, 1)]
    ended: dict[str, list[str]] = {name: [] for name in sweeps}
    again = dict.fromkeys(sweeps, 0)
    for name, _, tries, end, problem in sorted(parallel(fail_one, items, jobs, "sweeps") if items else [], key=lambda r: r[:2]):
        ended[name].append(end or "gone")
        again[name] += tries > 1
        if problem:
            problems[name].append(problem)
    done = []
    for name, sweep in sweeps.items():
        if sweep.kind == "throw" and not problems[name] and "reported" not in ended[name]:
            problems[name].append("no failure ended the app")
        tally = ", ".join(f"{ended[name].count(e)} {e}" for e in sorted(set(ended[name])))
        print(f"{name}: {len(ended[name])} calls: {tally}{f'; {again[name]} tried again' if again[name] else ''}")
        done.append((name, "fail" if problems[name] else "pass", "\n  ".join(problems[name]) or None))
    return done


@dataclass(frozen=True)
class Setup:
    target: Target
    build: Path
    java: Path   # the build whose jars it runs with; the test APKs compile against them
    apks: Path   # where the runner builds the test APKs
    jobs: int


def setup(target: Target) -> Setup:
    build = BUILDS[target.name]
    apks = "apks" if target is HEADLESS else f"apks-{target.name}"   # ios: none built
    return Setup(target, build, ATL_HEADLESS_BUILD if target is HEADLESS_ONE else build, OUT / apks, target.jobs or JOBS)


def build_apks(rows: dict[str, Scenario], s: Setup) -> None:
    """The rows' APKs: built against the target's build; on ios Dine's bundle has them (tools/dine ios run)."""
    for a_ in {a for sc in rows.values() for a in (*sc.apks, *sc.beside)}:
        if s.target is IOS:
            if not a_.bundled:
                sys.exit(f"{a_.name} isn't in Dine's bundle (tools/libexec/build-ios-dev.sh)")
        elif a_.src:
            try:
                apk.build(a_.src, apk_file(a_, s.apks), key=a_.key, atl=s.java,
                          link_args=("--version-code", str(a_.version)) if a_.version else ())
            except subprocess.CalledProcessError as e:
                sys.exit(f"building {a_.src} failed: {e}")
        elif not a_.file or not a_.file.exists():
            sys.exit(f"missing {a_.file or a_.name}: docs/first-run.md lists the APKs")


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0], allow_abbrev=False)
    which = p.add_mutually_exclusive_group()
    which.add_argument("--one-process", action="store_true", help="run on the headless build for several apps in one "
                                                                    "process (atl-headless-one)")
    which.add_argument("--gtk", action="store_true", help="run on the gtk build (needs a display; tools/dine test "
                                                            "app-ui --gtk gives it a hidden one)")
    which.add_argument("--ios", action="store_true", help="run in Dine on the phone: its dev build (tools/dine ios "
                                                            "run), through the debug server's syslog")
    p.add_argument("-f", "--filter", help="regex on row names (<area>:<scenario>)")
    p.add_argument("--update-expectations", action="store_true",
                   help="drop the entries of rows that pass now and list the rows that ran; refused while a "
                        "regression stands")
    p.add_argument("--update-goldens", action="store_true",
                   help="write each golden a scenario compares against from this run's dump")
    a = p.parse_args()

    s = setup(GTK if a.gtk else IOS if a.ios else HEADLESS_ONE if a.one_process else HEADLESS)
    if not a.ios and not (s.build / "android-translation-layer").exists():
        sys.exit(f"missing {s.build / 'android-translation-layer'}: run tools/dine linux build")
    if a.gtk and not os.environ.get("WAYLAND_DISPLAY"):
        sys.exit("--gtk needs a display: run it as tools/dine test app-ui --gtk")
    rows = {n: sc for n, sc in load(SUITE).items() if sc.runs_on(s.target)}
    if a.filter:
        rows = {n: sc for n, sc in rows.items() if re.search(a.filter, n)}
    if not rows:
        sys.exit(f"no scenario in {SUITE} matches")
    stop_on_signals()
    build_apks(rows, s)
    runs = new_run_dir(OUT / "runs")
    try:
        if a.ios:
            IosSession.phone = iosdrive.Phone()
        def play(name: str, sc: Scenario) -> tuple:
            return run_row(name, sc, s.target, runs / name.replace(":", "-"), s.apks, s.build, a.update_goldens)

        sweeps = {n: sc for n, sc in rows.items() if isinstance(sc, Sweep)}
        rows = {n: sc for n, sc in rows.items() if n not in sweeps}
        done = run_rows(rows, lambda n: play(n, rows[n]), s.jobs)
        if sweeps:
            done += run_sweeps(sweeps, play, runs, s.jobs)
    except iosdrive.Abort as e:
        print(f"app-ui (ios): stopped, nothing graded: {e}", file=sys.stderr)
        return 2
    finally:
        if IosSession.phone:
            try:
                IosSession.phone.end()
            except iosdrive.Abort as e:   # raised here, it would replace the run's own end
                print(f"app-ui (ios): Dine may still run: {e}", file=sys.stderr)

    results = {}
    for name, status, problem in sorted(done):
        results[name] = status
        if problem:
            print(f"{name}: {problem}")
    passed = sum(s == "pass" for s in results.values())
    c, rc = expect.settle(results, SUITE / f"expectations/{s.target.expectations}.json", whole=not a.filter,
                          record=a.update_expectations, new_reason="new failure")
    print(f"app-ui ({s.target.name}): {passed}/{len(results)} pass, {len(c.expected_failures)} expected "
          f"failures → {runs}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
