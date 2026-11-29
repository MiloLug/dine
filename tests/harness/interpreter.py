#!/usr/bin/env python3
"""tools/dine test interpreter: dine-atl's test APKs as scenarios on the headless ATL build over its -c,
or with --gtk on the gtk build through its agent.

The scenarios are the modules in dine-atl/tests/interpreter/ (its README has the format); each runs
as one ATL process, a row `<module>:<scenario>` graded pass, fail or timeout against the suite's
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
from common import ROOT, new_run_dir, parallel, stop_on_signals
from dine import gtkdrive, headless
from scenario import (GOLDENS, GTK, HEADLESS, TARGETS, Apk, At, Command, Ctx, Failed, Scenario, Start, Stream,
                      Target, TimedOut)

SUITE = ROOT / "dine-atl/tests/interpreter"
OUT = ROOT / "out/tests/interpreter"
BUILDS = {"headless": ROOT / "out/linux/build/dine-atl-headless", "gtk": ROOT / "out/linux/build/dine-atl"}


def load(suite: Path) -> dict[str, Scenario]:
    rows = {}
    for path in sorted(suite.glob("*.py")):
        spec = importlib.util.spec_from_file_location(f"interpreter_{path.stem}", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        for sc in module.SCENARIOS:
            name = f"{path.stem}:{sc.name}"
            if name in rows:
                sys.exit(f"{path}: two scenarios named {sc.name}")
            for t in sc.targets:
                if t not in TARGETS:
                    sys.exit(f"{path}: {sc.name} names target {t}; there are: {', '.join(TARGETS)}")
            rows[name] = sc
    return rows


def command(start: Start, apk_file: Path) -> list[str]:
    return [*start.wrap, *headless.command(apk_file, start.activity, start.dpi, start.back, start.vm_args)]


def gtk_command(start: Start, apk_file: Path) -> list[str]:
    return [*start.wrap, *gtkdrive.command(apk_file, start.activity, start.vm_args)]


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

        self.atl = headless.Atl(argv, build, env, on_line, spawn=common.spawn, end=common.end)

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

    def __init__(self, sc: Scenario, work: Path, apk_file: Path, build: Path):
        super().__init__(command(sc.start, apk_file), work, build, headless.env(os.environ, work / "data", sc.start.env))

    centre = staticmethod(scenario.tree_centre)

    def send(self, cmd: Command) -> None:
        line = headless.wire(cmd.verb, cmd.args)
        self.note(f"> {line}")
        try:
            self.atl.send(line)
        except headless.Gone as e:
            raise Failed(str(e)) from None


class GtkSession(Process):
    """A row's ATL gtk build on the run's display, driven through its agent."""

    def __init__(self, sc: Scenario, work: Path, apk_file: Path, build: Path):
        self.dir = Path(tempfile.mkdtemp(prefix="dine-gtk-"))   # a run dir is too long for sun_path's 107 bytes
        sock = self.dir / "agent.sock"
        super().__init__(gtk_command(sc.start, apk_file), work, build,
                         gtkdrive.env(os.environ, work / "data", sock, sc.start.env))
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

    def stop(self) -> int | None:
        status = super().stop()
        shutil.rmtree(self.dir, ignore_errors=True)
        return status


SESSIONS = {HEADLESS.name: HeadlessSession, GTK.name: GtkSession}


def run_row(name: str, sc: Scenario, target: Target, work: Path, apk_file: Path, build: Path,
            update_goldens: bool) -> tuple[str, str, str | None]:
    """(name, status, problem)"""
    reason = scenario.unsupported(sc, target)
    if reason:
        return name, "fail", reason
    sc = sc.on(target.name)
    work.mkdir(parents=True)
    (work / "data").mkdir()
    session = SESSIONS[target.name](sc, work, apk_file, build)
    status, problem = "pass", None
    try:
        scenario.play(sc, session, GOLDENS, build, time.monotonic() + scenario.TIMEOUT, update_goldens)
    except Failed as e:
        status, problem = "fail", str(e)
    except TimedOut as e:
        status, problem = "timeout", str(e)
    finally:
        rc = session.stop()
    if status == "pass" and rc is not None and not scenario.ends_by_itself(sc):
        status, problem = "fail", f"ATL ended by itself, exit status {rc}"
    if status == "pass":
        fault = scenario.faults(session.lines, sc.forbid, sc.allow)
        if fault:
            status, problem = "fail", f"in the log: {fault}"
    return name, status, problem and f"{problem} (log: {work / 'log'})"


def run_rows(rows: dict[str, Scenario], run: Callable[[str], tuple], jobs: int) -> list[tuple]:
    """`serial` rows one at a time after the others: a row whose checks read a clock runs alone."""
    names = sorted(rows)
    together, alone = [n for n in names if not rows[n].serial], [n for n in names if rows[n].serial]
    return ((parallel(run, together, jobs, "interpreter") if together else [])
            + (parallel(run, alone, 1, "interpreter (serial)") if alone else []))


@dataclass(frozen=True)
class Setup:
    target: Target
    build: Path
    apks: Path   # where the runner builds the test APKs, against the target's build
    jobs: int


def setup(gtk: bool) -> Setup:
    target = GTK if gtk else HEADLESS
    return Setup(target, BUILDS[target.name], OUT / ("apks-gtk" if gtk else "apks"), target.jobs or os.cpu_count() or 4)


def apk_file(a: Apk, apks: Path) -> Path:
    return a.file or apks / f"{a.name}.apk"


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0], allow_abbrev=False)
    p.add_argument("--gtk", action="store_true", help="run on the gtk build (needs a display; tools/dine test "
                                                        "interpreter --gtk gives it a hidden one)")
    p.add_argument("-f", "--filter", help="regex on row names (<module>:<scenario>)")
    p.add_argument("--update-expectations", action="store_true",
                   help="drop the entries of rows that pass now and list the rows that ran; refused while a "
                        "regression stands")
    p.add_argument("--update-goldens", action="store_true",
                   help="write each golden a scenario compares against from this run's dump")
    a = p.parse_args()

    s = setup(a.gtk)
    if not (s.build / "android-translation-layer").exists():
        sys.exit(f"missing {s.build / 'android-translation-layer'}: run tools/dine linux build")
    if a.gtk and not os.environ.get("WAYLAND_DISPLAY"):
        sys.exit("--gtk needs a display: run it as tools/dine test interpreter --gtk")
    rows = {n: sc for n, sc in load(SUITE).items() if s.target.name in sc.targets}
    if a.filter:
        rows = {n: sc for n, sc in rows.items() if re.search(a.filter, n)}
    if not rows:
        sys.exit(f"no scenario in {SUITE} matches")
    stop_on_signals()
    for a_ in {sc.start.apk for sc in rows.values()}:
        if a_.src:
            try:
                apk.build(a_.src, apk_file(a_, s.apks), atl=s.build)
            except subprocess.CalledProcessError as e:
                sys.exit(f"building {a_.src} failed: {e}")
        elif not a_.file.exists():
            sys.exit(f"missing {a_.file}: docs/first-run.md lists the APKs")
    runs = new_run_dir(OUT / "runs")
    done = run_rows(rows, lambda n: run_row(n, rows[n], s.target, runs / n.replace(":", "-"),
                                            apk_file(rows[n].start.apk, s.apks), s.build, a.update_goldens), s.jobs)

    results = {}
    for name, status, problem in sorted(done):
        results[name] = status
        if problem:
            print(f"{name}: {problem}")
    passed = sum(s == "pass" for s in results.values())
    c, rc = expect.settle(results, SUITE / f"expectations/{s.target.expectations}.json", whole=not a.filter,
                          record=a.update_expectations, new_reason="new failure")
    print(f"interpreter ({s.target.name}): {passed}/{len(results)} pass, {len(c.expected_failures)} expected "
          f"failures → {runs}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
