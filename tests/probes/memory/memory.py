#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""What an app that ended leaves in malloc (README.md here).

  linux    by call stack, on the headless build for several apps in one process
  phone    bytes in use after each end, in Dine's dev build

Run after `source env.sh`.
"""

import argparse
import dataclasses
import math
import re
import statistics
import subprocess
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tests/harness"))
import appui
from common import new_run_dir
from dine import cli, iosdrive
from scenario import HEADLESS_ONE, Scenario, Start, close, ends, minimize, on, pause, renamed, restore, source, start, tap, wait

OUT = ROOT / "out/probes/memory"
WATCH = Start(source("bystander"), "dev/dine/bystander/MainActivity")
ACTIVITY = "dev/dine/crashes/CallbacksActivity"
WARM = 4   # apps before the first count: what shared code keeps from its first use isn't an app's
MOST = 23   # copies of the crashes APK in Dine's dev bundle
IDLE = 12   # s: shared code's threads for a run leave after 10 s without work
SAMPLE = 12   # jemalloc notes one allocation in 2^SAMPLE bytes
LEAST = 3 * 2**SAMPLE   # bytes a stack must grow by to be shown: fewer than three notes can be chance
SHOWN = 6   # frames of a stack; those that differ only below count as one
PLUMBING = re.compile(r"art::|Execute|^art_|artQuick|^operator|allocat|DoCall|Invoke|^std::|jc_|^\?$|_JNIEnv|Mterp|PerformCall")


def apps(n: int, profile: Path) -> Scenario:
    """n copies of an app, each closed and collected before the next starts."""
    env = {"LD_PRELOAD": f"{OUT / 'exitdump.so'} libjemalloc.so.2",
           "MALLOC_CONF": f"prof:true,lg_prof_sample:{SAMPLE},prof_prefix:{profile}"}
    steps = [wait("^watch ready$")]
    for k in range(1, n + 1):
        steps += [on(1, minimize()), start(renamed(source("crashes"), k), ACTIVITY, "crash"), wait("^crash callbacks ready$"),
                  on(k + 1, close()), on(k + 1, ends(0)), on(1, restore())]
        for _ in range(2):   # what a finalizer let go is garbage in the second one
            steps += [on(1, tap("garbage")), wait("^watch garbage: all of it$")]
    return Scenario(f"apps-{n}", dataclasses.replace(WATCH, env=env), targets=("headless-one",), timeout=60 + 20 * n,
                    steps=[*steps, pause(IDLE), on(1, tap("finish")), on(1, ends(0)), ends(0)])


def read_profile(file: Path) -> Counter:
    """Bytes in use by stack, a stack as (library, offset) from the innermost frame on, the sampling scaled out."""
    stacks, maps = file.read_text(errors="replace").split("MAPPED_LIBRARIES:")
    libraries = [(int(m[1], 16), int(m[2], 16), int(m[3], 16), m[4]) for m in
                 re.finditer(r"^([0-9a-f]+)-([0-9a-f]+) \S*x\S* ([0-9a-f]+) \S+ \d+ +(/.*)$", maps, re.M)]

    def place(address: int) -> tuple[str, int]:
        return next(((path, address - low + offset) for low, high, offset, path in libraries if low <= address < high), ("?", 0))

    used = Counter()
    for m in re.finditer(r"^@ ([0-9a-fx ]+)\n\s+t\*: (\d+): (\d+)", stacks, re.M):
        count, size = int(m[2]), int(m[3])
        if count:
            used[tuple(place(int(a, 16) - 1) for a in m[1].split())] += size / (1 - math.exp(-size / count / 2**SAMPLE))
    return used


def named(stacks: list[tuple]) -> dict[tuple[str, int], str]:
    offsets = defaultdict(set)
    for stack in stacks:
        for library, offset in stack:
            offsets[library].add(offset)
    names = {("?", 0): "?"}
    for library, found in offsets.items():
        if library != "?":
            out = subprocess.run(["addr2line", "-Cfe", library, *map(hex, sorted(found))], capture_output=True, text=True).stdout
            for offset, name in zip(sorted(found), out.splitlines()[::2]):
                names[library, offset] = name if name != "??" else f"{Path(library).name}+{offset:#x}"
    return names


def linux(most: int) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    subprocess.run(["cc", "-shared", "-fPIC", "-O2", "-o", OUT / "exitdump.so", Path(__file__).with_name("exitdump.c")], check=True)
    setup = appui.setup(HEADLESS_ONE)
    runs = new_run_dir(OUT / "runs")
    used = []
    for n in (WARM, most):
        row = apps(n, runs / f"profile-{n}")
        appui.build_apks({row.name: row}, setup)
        _, status, problem = appui.run_row(row.name, row, HEADLESS_ONE, runs / row.name, setup.apks, setup.build, False)
        if status != "pass":
            raise SystemExit(f"{row.name}: {problem}")
        profiles = list(runs.glob(f"profile-{n}.*.heap"))
        if len(profiles) != 1:
            raise SystemExit(f"{len(profiles)} profiles of {row.name} in {runs}: is jemalloc built with --enable-prof?")
        used.append(read_profile(profiles[0]))
    grown = used[1]
    grown.subtract(used[0])
    per_app = Counter()
    changed = {stack: size for stack, size in grown.items() if size}
    names = named(list(changed))
    for stack, size in changed.items():
        frames = [names[f] for f in stack if "jemalloc" not in f[0] and not PLUMBING.search(names[f])][:SHOWN]
        per_app[" < ".join(f[:60] for f in frames)] += size
    print(f"{sum(grown.values()) / (most - WARM) / 1024:.1f} KB per app, by stack (bytes per app):")
    shown = {stack: size for stack, size in per_app.items() if abs(size) >= LEAST}
    for stack, size in sorted(shown.items(), key=lambda x: -abs(x[1])):
        print(f"{size / (most - WARM):8.0f}  {stack}")
    print(f"{(sum(per_app.values()) - sum(shown.values())) / (most - WARM):8.0f}  in stacks too small to tell from chance")
    print(f"→ {runs}")


def in_use() -> float:
    """KB that Dine's malloc has handed out, asked through lldb: no code of ours in the app."""
    def dbg(*args: str) -> str:
        done = subprocess.run([ROOT / "tools/dine", "dbg", *args], capture_output=True, text=True, timeout=200)
        if done.returncode:
            raise SystemExit(f"dbg {args[0]}: {done.stdout}{done.stderr}")
        return done.stdout
    dbg("attach")
    try:
        dbg("interrupt")
        said = dbg("exec", "--lang", "c++", "struct Mstats { unsigned long total, used_chunks, used, free_chunks, free; }; ((Mstats (*)(void))mstats)().used")
    finally:
        dbg("detach")
    found = re.search(r"= (\d+)", said)
    if not found:
        raise SystemExit(f"no number from lldb: {said}")
    return int(found[1]) / 1024


def phone(most: int) -> None:
    cli.on_phone("memory.py phone", atl=True)
    OUT.mkdir(parents=True, exist_ok=True)
    device = iosdrive.Phone()
    run = iosdrive.Run(device, iosdrive.start_line("dev/bystander.apk", WATCH.activity, "bystander"), OUT / "phone.log")

    def then(request: str, line: str) -> str:
        n = len(run.snapshot())
        if request == "garbage":
            subprocess.run([ROOT / "tools/dine", "dbg", "ui", "tap", request], capture_output=True, check=True, timeout=90)
        elif request:
            run.request(request)
        found = run.wait(lambda lines: next((t for _, t in lines[n if request else 0:] if line in t), None), 60)
        if found is None:
            raise SystemExit(f"{request or 'the start'}: no `{line}` in 60 s")
        return found

    counts = []
    try:
        then("", "watch ready")
        for k in range(1, most + 1):
            time.sleep(1)
            then("minimize", "nav: container dismissed home")
            then(iosdrive.start_line(f"dev/crashes-{k}.apk", ACTIVITY, "crash"), "crash callbacks ready")
            time.sleep(1)
            then(f"close dev/crashes-{k}.apk", "nav: container dismissed exit")
            then("restore dev/bystander.apk", "nav: container shown bystander")
            time.sleep(1)
            for _ in range(2):
                left = then("garbage", "watch garbage: ")
            if not left.endswith("all of it"):
                raise SystemExit(f"app {k}: {left}")
            if k >= WARM:
                time.sleep(IDLE)
                counts.append(in_use())
                print(f"after {k} apps: {counts[-1]:.0f} KB in use", flush=True)
    finally:
        run.close()
        device.end()
    print(f"{statistics.linear_regression(range(len(counts)), counts).slope:.1f} KB per app")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("where", choices=("linux", "phone"))
    p.add_argument("-n", type=int, default=MOST, help=f"apps, at most {MOST} on the phone")
    a = p.parse_args()
    if not WARM < a.n or (a.where == "phone" and a.n > MOST):
        p.error(f"-n: from {WARM + 1} on, at most {MOST} on the phone")
    {"linux": linux, "phone": phone}[a.where](a.n)


if __name__ == "__main__":
    main()
