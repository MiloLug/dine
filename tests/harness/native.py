#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""tools/dine test native: an ATL build's own meson tests (the loop slot's, the pointer tracker's, the
device slot's) on the headless build, or with --gtk on the gtk build.

A row is a meson test, graded pass, fail or timeout against dine-atl/tests/native/expectations/ for
the build.
"""

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import expect
from common import ROOT, run as run_cmd, stop_on_signals

SUITE = ROOT / "dine-atl/tests/native"
BUILDS = {"headless": ROOT / "out/linux/build/dine-atl-headless", "gtk": ROOT / "out/linux/build/dine-atl"}
PROJECT = "android_translation_layer:"
STATUS = {"OK": "pass", "TIMEOUT": "timeout"}   # any other meson result is a fail
TIMEOUT = 300   # the whole meson run; meson's own per-test timeout is 30 s unless a row sets one


def target(gtk: bool) -> tuple[str, Path, Path]:
    """The target's name, build dir and expectations file."""
    name = "gtk" if gtk else "headless"
    return name, BUILDS[name], SUITE / f"expectations/linux-x86_64-{name}.json"


def listed(text: str) -> list[str]:
    """Row names from `meson test --list`."""
    return [line.removeprefix(PROJECT) for line in text.splitlines() if line.startswith(PROJECT)]


def results(testlog: str) -> dict[str, str]:
    """Row -> status from a meson testlog (one JSON object per line)."""
    rows = (json.loads(line) for line in testlog.splitlines() if line.strip())
    return {r["name"].removeprefix(PROJECT): STATUS.get(r["result"], "fail") for r in rows}


def names(build: Path) -> list[str]:
    r = subprocess.run(["meson", "test", "-C", str(build), "--list"], capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit(f"meson test --list in {build}: exit status {r.returncode}\n{r.stdout}{r.stderr}")
    return listed(r.stdout)


def run(build: Path, rows: list[str]) -> dict[str, str]:
    """Runs the rows' meson tests; their output goes to stdout. Each run logs under a base of its
    own, so two runs on one build don't share a testlog."""
    base = build / f"meson-logs/native-{os.getpid()}"
    status = run_cmd(["meson", "test", "-C", str(build), "--no-rebuild", "--print-errorlogs",
                      "--logbase", base.name, *(PROJECT + r for r in rows)], TIMEOUT)
    log = base.with_suffix(".json")
    try:
        return results(log.read_text()) if log.exists() else {}
    finally:
        for ext in (".json", ".txt", ".junit.xml"):
            Path(f"{base}{ext}").unlink(missing_ok=True)
        if status not in (0, 1):   # 1: a test failed; the rows say which
            print(f"meson test: {'killed at the timeout' if status is None else f'exit status {status}'}")


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0], allow_abbrev=False)
    p.add_argument("--gtk", action="store_true", help="run the gtk build's tests")
    p.add_argument("-f", "--filter", help="regex on row names (the meson tests' names)")
    p.add_argument("--update-expectations", action="store_true",
                   help="drop the entries of rows that pass now and list the rows that ran; refused while a "
                        "regression stands")
    a = p.parse_args()

    name, build, expectations = target(a.gtk)
    if not (build / "build.ninja").exists():
        sys.exit(f"missing {build / 'build.ninja'}: run tools/dine linux build")
    rows = [r for r in names(build) if not a.filter or re.search(a.filter, r)]
    if not rows:
        sys.exit(f"no meson test in {build} matches")
    stop_on_signals()
    statuses = run(build, rows)
    passed = sum(s == "pass" for s in statuses.values())
    c, rc = expect.settle(statuses, expectations, whole=not a.filter, record=a.update_expectations,
                          new_reason="new failure")
    print(f"native ({name}): {passed}/{len(statuses)} pass, {len(c.expected_failures)} expected failures")
    return rc


if __name__ == "__main__":
    sys.exit(main())
