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

import apk
import expect
import scenario
from common import ROOT, end, new_run_dir, parallel, spawn, stop_on_signals
from scenario import HEADLESS, HEADLESS_TESTS, TARGETS, Apk, Failed, Scenario, Start, Stream, TimedOut

SUITE = ROOT / "dine-atl/tests/interpreter"
OUT = ROOT / "out/tests/interpreter"
BUILD = ROOT / "out/linux/build/dine-atl-headless"
# set by the caller's shell, they would change or hide the lines a scenario reads
UNSET = ("ANDROID_LOG_TAGS", "ATL_DIALOG_ANSWERS", "DISPLAY", "WAYLAND_DISPLAY")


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
    return ["./android-translation-layer", "-c", *(["-d", str(start.dpi)] if start.dpi else []),
            *(["-b"] if start.back else []), str(apk_file), "-l", start.activity, "-X", "-Xint",
            *(a for arg in start.vm_args for a in ("-X", arg))]


def run_row(name: str, sc: Scenario, work: Path, apk_file: Path, build: Path,
            update_goldens: bool) -> tuple[str, str, str | None]:
    """(name, status, problem)"""
    reason = scenario.unsupported(sc, HEADLESS)
    if reason:
        return name, "fail", reason
    work.mkdir(parents=True)
    (work / "data").mkdir()
    env = {k: v for k, v in os.environ.items() if k not in UNSET}
    env.update(ANDROID_PRINTF_LOG="brief", RUN_FROM_BUILDDIR="1", DINE_PREFIX=str(work / "data"), **sc.start.env)
    log_path = work / "log"
    stream, lines, lock = Stream(), [], threading.Lock()
    with open(log_path, "wb") as log:
        # one pipe for both: app Log lines go to stderr, the host's to stdout
        proc = spawn(command(sc.start, apk_file), cwd=build, env=env, stdin=subprocess.PIPE,
                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT)

        def reader():
            for raw in iter(proc.stdout.readline, b""):
                line = scenario.decode(raw)
                with lock:
                    log.write(raw)
                    lines.append(line)
                stream.feed(line)
            stream.close()

        def send(line: str) -> None:
            with lock:
                log.write(f"> {line}\n".encode())
            try:
                proc.stdin.write(f"{line}\n".encode())
                proc.stdin.flush()
            except BrokenPipeError:
                raise Failed(f'ATL exited before "{line}"') from None

        thread = threading.Thread(target=reader, daemon=True)
        thread.start()
        status, problem = "pass", None
        try:
            scenario.play(sc, HEADLESS, stream, send, HEADLESS_TESTS, build, time.monotonic() + scenario.TIMEOUT,
                          update_goldens)
            rc = proc.poll()
            if rc is not None:
                status, problem = "fail", f"ATL ended by itself, exit status {rc}"
        except Failed as e:
            status, problem = "fail", str(e)
        except TimedOut as e:
            status, problem = "timeout", str(e)
        finally:
            end(proc)
            thread.join(5)
            for pipe in (proc.stdin, proc.stdout):
                try:
                    pipe.close()
                except BrokenPipeError:
                    pass
        if status == "pass":
            fault = scenario.faults(lines)
            if fault:
                status, problem = "fail", f"in the log: {fault}"
    return name, status, problem and f"{problem} (log: {log_path})"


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
    done = parallel(lambda n: run_row(n, rows[n], runs / n.replace(":", "-"), apk_file(rows[n].start.apk), BUILD,
                                      a.update_goldens),
                    sorted(rows), os.cpu_count() or 4, "interpreter")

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
