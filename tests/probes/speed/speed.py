#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""How fast ART's interpreter and libcore are, and how long apps take to start (README.md here).

  phone    times, instructions and cycles in Dine on the phone (its dev build), five fresh Dines
  reads    on the phone, what a default costs to read by whose it is (RunReads.java), five fresh Dines
  starts   the VM's creation, the start of each app of the apps suite as Dine's first one, and that of a
           second app beside it, five rounds
  scroll   what a frame of a scrolled list costs on the phone, and its late frames, five fresh Dines
  counts   instructions and allocations per operation on Linux, under callgrind, whatever else the PC does
  linux    the times on Linux, five fresh dalvikvms: only a hint unless the PC is idle
  compare A B   two result files: does each median of B lie within the spread of A's and B's runs

Run after `source env.sh`. Results: out/probes/speed/results/.
"""

import argparse
import json
import os
import re
import statistics
import subprocess
import sys
import tempfile
import time
import tomllib
from collections.abc import Callable
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tests/harness"))
import apps
import runios
from common import JOBS, PREFIX, parallel
from dine import cli, iosdrive
from dine.dbg.targets.base import CmdError
from dine.paths import DineError

OUT = ROOT / "out/probes/speed"
RUNS = 5
EXPLICIT_GCS = 20   # Speed.EXPLICIT_GCS
REST = 30   # s before each VM on the phone: a warm phone runs slower
VM_TIMEOUT = 120
LOADS = ("while", "do-if", "synchronized", "reentrant-lock", "get-property", "get-locale", "global-ref",
         "global-ref-1000", "allocate")
# callgrind counts the whole process, so a run of FEW operations is taken off one of TIMES as many
FEW, TIMES = 50_000, 5
FEW_OF_SLOW = {"get-property": 2_000, "reentrant-lock": 5_000}
VM_ARGS = ["-Xint", "-Xusejit:false", "-Xnorelocate", "-XX:DumpNativeStackOnSigQuit:false"]   # artbridge's
NS = {"ns": 1, "us": 1e3, "ms": 1e6, "s": 1e9}
VM_START, VM_READY, APP_START = "atl vm start", "atl vm ready", "atl app start"
SCROLLED = re.compile(r"scroll (done|failed: .*)|atl: app failed: ")
SCROLL_TIMEOUT = 120
RESUMED, LAID_OUT = "- onResume - yay!", "viewtree: end"


def pause_us(line: str) -> float | None:
    """The pauses of one explicit GC, from ART's line about it."""
    m = re.search(r"Explicit .* GC freed .*, paused (\S+) total ", line)
    if not m:
        return None
    parts = [re.fullmatch(r"([\d.]+)(ns|us|ms|s)?", p) for p in m[1].split(",")]
    return sum(float(p[1]) * NS[p[2] or "ns"] for p in parts) / 1e3


def rows(lines: list[str]) -> dict[str, float]:
    return {m[1]: float(m[2]) for line in lines if (m := re.search(r"\bspeed (.+): ([\d.]+)$", line))}


def times(lines: list[str]) -> dict[str, float]:
    found = rows(lines)
    pauses = [p for p in map(pause_us, lines) if p is not None]
    if len(pauses) != EXPLICIT_GCS or "gc blocking ms" not in found:
        raise SystemExit("the run is incomplete:\n" + "\n".join(lines[-20:]))
    return found | {"gc pause us": statistics.median(pauses), "gc longest pause us": max(pauses)}


def collect(runs: list[dict[str, float]]) -> dict[str, list[float]]:
    if any(r.keys() != runs[0].keys() for r in runs):
        raise SystemExit("the runs don't have the same rows")
    return {name: [r[name] for r in runs] for name in runs[0]}


def vm(args: list[str], *, tags: str, wrap: tuple[str, ...] = (), check_jni: bool = True) -> str:
    with tempfile.TemporaryDirectory() as work:
        env = os.environ | {"ANDROID_DATA": work, "XDG_CACHE_HOME": work, "ANDROID_LOG_TAGS": tags,
                            "DEBUGINFOD_URLS": ""}   # valgrind would look every library up on the network
        cmd = [*wrap, str(PREFIX / "bin/dalvikvm"), *VM_ARGS, *(["-Xcheck:jni"] if check_jni else []),
               f"-Djava.library.path={OUT}", f"-Djava.io.tmpdir={work}", "-cp", str(OUT / "speed.jar"), "Speed", *args]
        p = subprocess.run(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=600)
    if p.returncode:
        raise SystemExit(f"{' '.join(cmd)}: exit {p.returncode}\n{p.stdout[-2000:]}")
    return p.stdout


def linux() -> dict[str, list[float]]:
    return collect([times(vm([], tags="*:i").splitlines()) for _ in range(RUNS)])


def count(name: str, n: int, check_jni: bool) -> tuple[int, int]:
    text = vm([name, str(n)], tags="*:e", check_jni=check_jni,
              wrap=("valgrind", "--tool=callgrind", "--callgrind-out-file=/dev/null"))
    return int(re.search(r"Collected : (\d+)", text)[1]), int(re.search(r"^allocated (\d+)$", text, re.M)[1])


def counts() -> dict[str, list[float]]:
    rows = [(name, True) for name in LOADS] + [("global-ref", False), ("global-ref-1000", False)]

    def one(job: tuple[str, bool, int]) -> tuple[str, float, float]:
        name, check_jni, _ = job
        n = FEW_OF_SLOW.get(name, FEW)
        few, many = count(name, n, check_jni), count(name, n * TIMES, check_jni)
        ops = n * (TIMES - 1)
        return name + ("" if check_jni else " (no CheckJNI)"), (many[0] - few[0]) / ops, (many[1] - few[1]) / ops

    found: dict[str, list[float]] = {}
    for name, instructions, allocations in sorted(parallel(one, [(*r, i) for r in rows for i in range(RUNS)], JOBS, "counts")):
        found.setdefault(name + " instructions", []).append(instructions)
        found.setdefault(name + " allocations", []).append(allocations)
    return found


def phone() -> dict[str, list[float]]:
    return on_phone("phone", "Speed", times)


def reads() -> dict[str, list[float]]:
    return on_phone("reads", "RunReads", rows)


def on_phone(what: str, main: str, parse: Callable[[list[str]], dict[str, float]]) -> dict[str, list[float]]:
    cli.on_phone(f"speed.py {what}", atl=False)
    device = iosdrive.Phone()
    runs = []
    try:
        for i in range(RUNS):
            time.sleep(REST)
            run = iosdrive.Run(device, runios.art_line({"jar": "speed.jar", "main": main}, "*:i"), log_dir() / f"{what}-{i}.log", runios.ENV)
            try:
                if run.error:
                    raise SystemExit(f"Dine's control refused the run: {run.error}")
                end = run.wait(lambda lines: next((n for n, (c, t) in enumerate(lines) if c == runios.OUTPUT and runios.END.match(t)
                                                   or c == "art" and runios.REFUSED.match(t)), None), VM_TIMEOUT)
                lines = run.snapshot()
                if end is None or lines[end][1] != "art main returned":
                    raise SystemExit(f"the run didn't end well: {run.lost or 'no end' if end is None else lines[end][1]}")
                runs.append(parse([t for c, t in lines[:end] if c == runios.OUTPUT]))
            finally:
                run.close()
            print(f"{what}: run {i + 1} of {RUNS} done", file=sys.stderr)
    finally:
        device.end()
    return collect(runs)


def milestones(events: Path, pid: int, after: int) -> list[tuple[str, float]]:
    """Dine's marks in their order, each with the phone's time of its log line."""
    found = []
    with open(events) as f:
        for ev in map(json.loads, f):
            if ev["seq"] > after and ev["src"] == "syslog" and (ev.get("data") or {}).get("pid") == pid:
                found += [(mark, ev["data"]["device_ts"]) for mark in (VM_START, VM_READY, APP_START, RESUMED, LAID_OUT)
                          if mark in ev["text"]]
    return found


def since(marks: list[tuple[str, float]], start: str, nth: int = 0) -> dict[str, float]:
    """Seconds from the nth `start` to the first of each other mark after it."""
    i = [n for n, (mark, _) in enumerate(marks) if mark == start][nth]
    first: dict[str, float] = {}
    for mark, ts in marks[i + 1:]:
        first.setdefault(mark, ts - marks[i][1])
    return first


def starts() -> dict[str, list[float]]:
    table = tomllib.loads((apps.SUITE / "apps.toml").read_text())
    failing = json.loads(apps.IOS.expectations.read_text())   # its expected failures, which never resume
    names = [n for n in sorted(table) if n not in failing]
    cli.on_phone("speed.py starts", atl=True)
    device = iosdrive.Phone()
    found: dict[str, list[float]] = {}

    def shown(run: iosdrive.Run, name: str, n: int) -> None:
        """Starts the app and waits for the n-th first layout."""
        run.request(iosdrive.start_line(f"dev/{table[name]['apk']}", table[name]["activity"], name))
        if run.wait(lambda lines: True if sum(t == LAID_OUT for _, t in lines) >= n else None, 60) is None:
            raise SystemExit(f"{name}: no first layout in 60 s")
        time.sleep(1)

    try:
        for i in range(RUNS):
            for name in names:
                after = iosdrive.client.call("status", timeout=10)["cursor"]
                run = iosdrive.Run(device, "ping", log_dir() / f"start-{name}-{i}.log")
                try:
                    if run.wait(lambda lines: True if any(t == VM_READY for _, t in lines) else None, 60) is None:
                        raise SystemExit("no VM in 60 s")
                    time.sleep(1)
                    shown(run, name, 1)
                    if name == names[0]:
                        run.request("minimize")
                        time.sleep(1)
                        shown(run, names[1], 2)
                    marks = milestones(device.events, run.pid, after)
                finally:
                    run.close()
                found.setdefault("vm made", []).append(since(marks, VM_START)[VM_READY])
                for title, nth in ((name, 0), (f"second, {names[1]}", 1))[:2 if name == names[0] else 1]:
                    app = since(marks, APP_START, nth)
                    found.setdefault(f"{title} resumed", []).append(app[RESUMED])
                    found.setdefault(f"{title} laid out", []).append(app[LAID_OUT])
            print(f"starts: round {i + 1} of {RUNS} done", file=sys.stderr)
    finally:
        device.end()
    return found


def start_scroll(run: iosdrive.Run) -> None:
    """An older Dine, which a newer one is measured against, has the activity in its widgets APK."""
    try:
        run.request(iosdrive.start_line("dev/input.apk", "dev/dine/input/ScrollSpeedActivity", "scroll"))
    except CmdError as e:
        if "didn't start" not in str(e):
            raise
        run.request(iosdrive.start_line("dev/widgets.apk", "dev/dine/widgets/ScrollSpeedActivity", "scroll"))


def scroll() -> dict[str, list[float]]:
    cli.on_phone("speed.py scroll", atl=True)
    device = iosdrive.Phone()
    runs = []
    try:
        for i in range(RUNS):
            time.sleep(REST)
            run = iosdrive.Run(device, "ping", log_dir() / f"scroll-{i}.log")
            try:
                if run.wait(lambda lines: True if any(t == VM_READY for _, t in lines) else None, 60) is None:
                    raise SystemExit("no VM in 60 s")
                time.sleep(1)
                start_scroll(run)
                end = run.wait(lambda lines: next((t for _, t in lines if SCROLLED.search(t)), None), SCROLL_TIMEOUT)
                if end is None or "scroll done" not in end:
                    raise SystemExit(f"the list didn't scroll to its end: {run.lost or end or 'no end'}")
                runs.append(rows([t for _, t in run.snapshot()]))
            finally:
                run.close()
            print(f"scroll: round {i + 1} of {RUNS} done", file=sys.stderr)
    finally:
        device.end()
    return collect(runs)


def log_dir() -> Path:
    path = OUT / "logs"
    path.mkdir(parents=True, exist_ok=True)
    return path


def show(found: dict[str, list[float]]) -> None:
    print(f"{'':34}{'median':>12}{'min':>12}{'max':>12}{'spread':>9}")
    for name, values in found.items():
        median = statistics.median(values)
        spread = f"{(max(values) - min(values)) / median:.1%}" if median else "-"
        print(f"{name:34}{median:12.4f}{min(values):12.4f}{max(values):12.4f}{spread:>9}")


def compare(a: Path, b: Path) -> int:
    """1 when a median moved by more than the wider of the two spreads (max - min), or a row is in one file only."""
    before, after = json.loads(a.read_text()), json.loads(b.read_text())
    moved = 0
    print(f"{'':34}{'A':>12}{'B':>12}{'change':>9}  within the spread")
    shared = [name for name in before if name in after]
    if not shared:
        raise SystemExit("the files share no row: not the same measure")
    for name in shared:
        x, y = statistics.median(before[name]), statistics.median(after[name])
        within = abs(y - x) <= max(max(v[name]) - min(v[name]) for v in (before, after))
        moved += not within
        print(f"{name:34}{x:12.4f}{y:12.4f}{f'{(y - x) / x:+.1%}' if x else '-':>9}  {'yes' if within else 'NO'}")
    alone = sorted(before.keys() ^ after.keys())
    for name in alone:
        print(f"{name}: only in {'A' if name in before else 'B'}")
    print(f"{moved} of {len(shared)} moved beyond the spread")
    return 1 if moved or alone else 0


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="what", required=True)
    measures = {"phone": phone, "reads": reads, "starts": starts, "scroll": scroll, "counts": counts, "linux": linux}
    for name in measures:
        s.add_parser(name)
    c = s.add_parser("compare")
    c.add_argument("a", type=Path)
    c.add_argument("b", type=Path)
    a = p.parse_args()
    if a.what == "compare":
        return compare(a.a, a.b)
    if a.what in ("counts", "linux"):
        subprocess.run([str(Path(__file__).with_name("build.sh"))], check=True)
    try:
        found = measures[a.what]()
    except DineError as e:
        raise SystemExit(f"{a.what}: {e}") from None
    show(found)
    path = OUT / "results" / f"{a.what}-{time.strftime('%Y%m%d-%H%M%S')}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(found, indent=1) + "\n")
    print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
