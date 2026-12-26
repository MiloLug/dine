#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""tools/dine test apps: real APKs run on the headless ATL build, with --gtk on the gtk build
(needs a display), or with --ios in Dine on the phone (its dev build bundles them), to their log
markers.

The table is tests/android-compat/apps/apps.toml, each build's expectations sit beside it in
expectations/. Results are one per app: pass, fail or timeout.
"""

import argparse
import os
import re
import subprocess
import sys
import time
import tomllib
from dataclasses import dataclass
from pathlib import Path

import expect
import scenario
from common import JOBS, ROOT, end, new_run_dir, parallel, spawn, stop_on_signals
from dine import gtkdrive, iosdrive

SUITE = ROOT / "tests/android-compat/apps"
APKS = ROOT / "third_party/apks"
OUT = ROOT / "out/tests/apps"
TIMEOUT = 60
SETTLE = 3   # s the app must stay up after its last marker
# libcore's default uncaught handler, which exits; the exception is on the line after its own
UNCAUGHT = b"hacky_uncaught_exception_handler"
FATAL = re.compile(rb"UnsatisfiedLinkError|JNI DETECTED ERROR|Runtime aborting|FATAL EXCEPTION|"
                   rb"atl: app failed: |" + UNCAUGHT)


@dataclass(frozen=True)
class Build:
    name: str
    dir: Path | None
    expectations: Path
    jobs: int


HEADLESS = Build("headless", ROOT / "out/linux/build/dine-atl-headless", SUITE / "expectations/linux-x86_64-headless.json",
                 JOBS)
# one app at a time: their windows share the display
GTK = Build("gtk", ROOT / "out/linux/build/dine-atl", SUITE / "expectations/linux-x86_64-gtk.json", 1)
IOS = Build("ios", None, SUITE / "expectations/ios-arm64-uikit.json", 1)
# Dine's own lines that end an app's run on the phone, beside FATAL
IOS_FATAL = re.compile(FATAL.pattern + b"|" + "|".join(scenario.IOS_FAULTS).encode())


def markers(app: dict, build: Build) -> list[bytes]:
    return [m.encode() for m in app["markers"] + app.get(f"{build.name}_markers", [])]


def verdict(log: bytes, wanted: list[bytes], running: bool, fatal_re: re.Pattern = FATAL) -> str | None:
    """None while the run should go on, else pass or a problem. Bytes: ATL's output needn't be UTF-8."""
    fatal = fatal_re.search(log)
    if fatal:
        lines = log[log.rfind(b"\n", 0, fatal.start()) + 1:].split(b"\n", 2)
        line = lines[1] if fatal.group() == UNCAUGHT and len(lines) > 1 else lines[0]
        return "fatal: " + line.decode(errors="replace").strip()
    missing = [m for m in wanted if m not in log]
    if not running:
        return f"exited before {missing[0].decode()!r}" if missing else "exited"
    return None if missing else "pass"


def install(app: dict, build: Build, env: dict[str, str]) -> str:
    """Installs the APK into the run's prefix; its package name."""
    # only gtk's --install also writes a desktop entry
    flag = "--install-internal" if build is GTK else "--install"
    proc = subprocess.run(["./android-translation-layer", flag, str(APKS / app["apk"]), "-X", "-Xint"],
                          cwd=build.dir, env=env, capture_output=True, text=True, timeout=TIMEOUT)
    m = re.search(r"^Success: (\S+)", proc.stdout, re.M)
    if not m:
        raise RuntimeError(f"install failed: {proc.stdout}{proc.stderr}")
    return m.group(1)


def run_app(name: str, app: dict, work: Path, build: Build, by_package: bool = False) -> tuple[str, str, str | None]:
    """(name, status, problem)"""
    work.mkdir(parents=True)
    (work / "data").mkdir()
    log = work / "log"
    env = dict(os.environ, RUN_FROM_BUILDDIR="1", DINE_PREFIX=str(work / "data"),
               **gtkdrive.keyring_env(work / "data"), **gtkdrive.speech_env())
    target = ["--package", install(app, build, env)] if by_package else [str(APKS / app["apk"])]
    cmd = ["./android-translation-layer", *target, "-l", app["activity"], "-X", "-Xint"]
    wanted = markers(app, build)
    with open(log, "wb") as out:
        proc = spawn(cmd, cwd=build.dir, env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT)
    try:
        deadline, settled = time.monotonic() + TIMEOUT, None
        while time.monotonic() < deadline or settled:   # markers that came at the deadline still settle
            running = proc.poll() is None
            result = verdict(log.read_bytes(), wanted, running)
            if result == "pass":
                settled = settled or time.monotonic() + SETTLE
                if time.monotonic() >= settled:
                    return name, "pass", None
            elif result:
                return name, "fail", f"{result} (log: {log})"
            time.sleep(0.2)
        return name, "timeout", f"no {', '.join(repr(m.decode()) for m in wanted if m not in log.read_bytes())} in {TIMEOUT} s (log: {log})"
    finally:
        end(proc)


def run_app_ios(name: str, app: dict, work: Path, phone: "iosdrive.Phone") -> tuple[str, str, str | None]:
    """In a fresh Dine, started through its control as the atl screen's tile starts it."""
    work.mkdir(parents=True)
    log = work / "log"
    run = iosdrive.Run(phone, iosdrive.start_line(f"dev/{app['apk']}", app["activity"], name, {}), log)
    try:
        if run.error:
            return name, "fail", f"the control refused it: {run.error} (log: {log})"
        wanted = markers(app, IOS)
        deadline, settled, running, checked, gone = time.monotonic() + TIMEOUT, None, True, 0.0, None
        text = ""
        while time.monotonic() < deadline or settled or gone:   # a gone Dine still gets its verdict
            if run.lost:
                raise iosdrive.Abort(run.lost)
            if running and (time.monotonic() - checked >= run.ALIVE_EVERY or settled and time.monotonic() >= settled):
                running, checked = run.alive(), time.monotonic()
                gone = None if running else checked
            if gone and time.monotonic() - gone < run.GONE_GRACE:
                time.sleep(0.2)
                continue
            text = "".join(t + "\n" for c, t in run.snapshot() if c is not None)
            result = verdict(text.encode(errors="surrogateescape"), wanted, running, IOS_FATAL)
            if result == "pass":
                settled = settled or time.monotonic() + SETTLE
                if time.monotonic() >= settled:   # the check above ran at or after `settled`
                    return name, "pass", None
            elif result:
                return name, "fail", f"{result} (log: {log})"
            time.sleep(0.2)
        missing = [m.decode() for m in wanted if m.decode() not in text]
        return name, "timeout", f"no {', '.join(map(repr, missing))} in {TIMEOUT} s (log: {log})"
    finally:
        run.close()


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0], allow_abbrev=False)
    p.add_argument("-f", "--filter", help="regex on app names")
    which = p.add_mutually_exclusive_group()
    which.add_argument("--gtk", action="store_true", help="run on the gtk build (needs a display; tools/dine test "
                                                            "apps --gtk gives it a hidden one)")
    which.add_argument("--ios", action="store_true", help="run in Dine on the phone: its dev build (tools/dine ios "
                                                            "run), through the debug server's syslog")
    p.add_argument("--by-package", action="store_true",
                   help="install each APK into the run's prefix, then run it with --package")
    p.add_argument("--update-expectations", action="store_true",
                   help="drop the entries of apps that pass now and list the apps that ran; refused while a "
                        "regression stands")
    a = p.parse_args()

    if a.ios and a.by_package:
        p.error("--by-package installs through the cli host: not on the phone")
    build = GTK if a.gtk else IOS if a.ios else HEADLESS
    if a.gtk and not (os.environ.get("WAYLAND_DISPLAY") or os.environ.get("DISPLAY")):
        sys.exit("--gtk needs a display: run it as tools/dine test apps --gtk")
    if not a.ios and not (build.dir / "android-translation-layer").exists():
        sys.exit(f"missing {build.dir / 'android-translation-layer'}: run tools/dine linux build")
    apps = tomllib.loads((SUITE / "apps.toml").read_text())
    if a.filter:
        apps = {n: app for n, app in apps.items() if re.search(a.filter, n)}
    if not apps:
        sys.exit(f"no app in {SUITE / 'apps.toml'} matches")
    for app in apps.values():
        if not a.ios and not (APKS / app["apk"]).exists():
            sys.exit(f"missing {APKS / app['apk']}: docs/first-run.md lists the APKs")
    stop_on_signals()
    runs = new_run_dir(OUT / "runs")
    if a.ios:
        try:
            phone = iosdrive.Phone()
            try:
                done = [run_app_ios(n, apps[n], runs / n, phone) for n in sorted(apps)]
            finally:
                phone.end()
        except iosdrive.Abort as e:
            print(f"apps (ios): stopped, nothing graded: {e}", file=sys.stderr)
            return 2
    else:
        done = parallel(lambda n: run_app(n, apps[n], runs / n, build, a.by_package), sorted(apps), build.jobs, "apps")

    results = {}
    for name, status, problem in sorted(done):
        results[name] = status
        if problem:
            print(f"{name}: {problem}")
    passed = sum(s == "pass" for s in results.values())
    c, rc = expect.settle(results, build.expectations, whole=not a.filter, record=a.update_expectations,
                          new_reason="new failure")
    print(f"apps ({build.name}): {passed}/{len(results)} pass, {len(c.expected_failures)} expected failures → {runs}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
