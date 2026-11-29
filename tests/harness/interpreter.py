#!/usr/bin/env python3
"""tools/dine test interpreter: dine-atl's test APKs as scenarios on the headless ATL build, over its -c.

The scenarios are the modules in dine-atl/tests/interpreter/ (its README has the format); each runs
as one ATL process, a row `<module>:<scenario>` graded pass, fail or timeout against the suite's
expectations/.
"""

import argparse
import importlib.util
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Callable

import apk
import common
import expect
import scenario
from common import ROOT, new_run_dir, parallel, stop_on_signals
from dine import headless
from scenario import HEADLESS, HEADLESS_TESTS, TARGETS, Apk, Command, Failed, Scenario, Start, Stream, TimedOut

SUITE = ROOT / "dine-atl/tests/interpreter"
OUT = ROOT / "out/tests/interpreter"
BUILD = ROOT / "out/linux/build/dine-atl-headless"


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
    return headless.command(apk_file, start.activity, start.dpi, start.back, start.vm_args)


class HeadlessSession:
    """A row's ATL under the cli host's -c; its output and the sent commands (`> <line>`) in `log`."""

    def __init__(self, sc: Scenario, work: Path, apk_file: Path, build: Path):
        self.stream = Stream()
        self.lines: list[str] = []
        self._lock = threading.Lock()
        self._log = open(work / "log", "wb")

        def on_line(text: str | None, t: float) -> None:
            if text is None:
                self.stream.close()
                return
            with self._lock:
                self._log.write(text.encode(errors="surrogateescape") + b"\n")
                self.lines.append(text)
            self.stream.feed(text)

        self.atl = headless.Atl(command(sc.start, apk_file), build, headless.env(os.environ, work / "data",
                                                                                sc.start.env),
                                on_line, spawn=common.spawn, end=common.end)

    def send(self, cmd: Command) -> None:
        line = headless.wire(cmd.verb, cmd.args)
        with self._lock:
            self._log.write(f"> {line}\n".encode(errors="surrogateescape"))
        try:
            self.atl.send(line)
        except headless.Gone as e:
            raise Failed(str(e)) from None

    def wait(self, timeout: float) -> int | None:
        return self.atl.wait(timeout)

    def stop(self) -> int | None:
        """The status ATL had ended with by itself, else None."""
        status = self.atl.stop()
        self._log.close()
        return status


SESSIONS = {HEADLESS.name: HeadlessSession}


def run_row(name: str, sc: Scenario, work: Path, apk_file: Path, build: Path,
            update_goldens: bool) -> tuple[str, str, str | None]:
    """(name, status, problem)"""
    reason = scenario.unsupported(sc, HEADLESS)
    if reason:
        return name, "fail", reason
    work.mkdir(parents=True)
    (work / "data").mkdir()
    session = SESSIONS[HEADLESS.name](sc, work, apk_file, build)
    status, problem = "pass", None
    try:
        scenario.play(sc, session, HEADLESS_TESTS, build, time.monotonic() + scenario.TIMEOUT, update_goldens)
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


def apk_file(a: Apk) -> Path:
    return a.file or OUT / "apks" / f"{a.name}.apk"


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0], allow_abbrev=False)
    p.add_argument("-f", "--filter", help="regex on row names (<module>:<scenario>)")
    p.add_argument("--update-expectations", action="store_true",
                   help="drop the entries of rows that pass now and list the rows that ran; refused while a "
                        "regression stands")
    p.add_argument("--update-goldens", action="store_true",
                   help="write each golden a scenario compares against from this run's dump")
    a = p.parse_args()

    if not (BUILD / "android-translation-layer").exists():
        sys.exit(f"missing {BUILD / 'android-translation-layer'}: run tools/dine linux build")
    rows = {n: sc for n, sc in load(SUITE).items() if HEADLESS.name in sc.targets}
    if a.filter:
        rows = {n: sc for n, sc in rows.items() if re.search(a.filter, n)}
    if not rows:
        sys.exit(f"no scenario in {SUITE} matches")
    stop_on_signals()
    for a_ in {sc.start.apk for sc in rows.values()}:
        if a_.src:
            try:
                apk.build(a_.src, apk_file(a_), atl=BUILD)
            except subprocess.CalledProcessError as e:
                sys.exit(f"building {a_.src} failed: {e}")
        elif not a_.file.exists():
            sys.exit(f"missing {a_.file}: docs/first-run.md lists the APKs")
    runs = new_run_dir(OUT / "runs")
    done = run_rows(rows, lambda n: run_row(n, rows[n], runs / n.replace(":", "-"), apk_file(rows[n].start.apk), BUILD,
                                            a.update_goldens), os.cpu_count() or 4)

    results = {}
    for name, status, problem in sorted(done):
        results[name] = status
        if problem:
            print(f"{name}: {problem}")
    passed = sum(s == "pass" for s in results.values())
    c, rc = expect.settle(results, SUITE / f"expectations/{HEADLESS.expectations}.json", whole=not a.filter,
                          record=a.update_expectations, new_reason="new failure")
    print(f"interpreter ({HEADLESS.name}): {passed}/{len(results)} pass, {len(c.expected_failures)} expected "
          f"failures → {runs}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
