#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""tools/dine test toolchain: what Dine's iOS toolchain built, checked in Dine on the phone (its dev
build): the native C++ library (hello) and accord's asset catalog (the probe), through Dine's dev
control, graded from the syslog.

Rows: `hello`, one `probe:<kind>:<name>` per check ProbeView's checks log, and `probe:done` (the done
line's counts equal the rows'). Expectations: tests/toolchain/expectations/.
"""

import argparse
import re
import sys

import expect
from common import ROOT, new_run_dir, stop_on_signals
from dine import iosdrive

SUITE = ROOT / "tests/toolchain"
EXPECTATIONS = SUITE / "expectations/ios-arm64.json"
OUT = ROOT / "out/tests/toolchain"
TIMEOUT = 30
HELLO = re.compile(r"^Dine native: ")
HELLO_OK = re.compile(r"^Dine native: Hello from C\+\+ \(libc\+\+ ok, ")
CHECK = re.compile(r"^probe (\S+) (\S+) (ok|FAIL)(?: |$)")
DONE = re.compile(r"^probe done (\d+) ok (\d+) fail$")


def hello(lines: list[tuple[str | None, str]]) -> dict[str, str]:
    said = next((t for c, t in lines if c == "app" and HELLO.match(t)), None)
    return {"hello": "pass" if said and HELLO_OK.match(said) else "fail"} if said else {}


def probe(lines: list[tuple[str | None, str]]) -> dict[str, str]:
    """The rows the probe's lines give; `probe:done` fails when the counts disagree."""
    rows, done = {}, None
    for c, t in lines:
        if c != "probe":
            continue
        if m := DONE.match(t):   # before CHECK, which its words match too
            done = int(m[1]), int(m[2])
        elif m := CHECK.match(t):
            rows[f"probe:{m[1]}:{m[2]}"] = "pass" if m[3] == "ok" else "fail"
    if done is not None:
        ok = sum(s == "pass" for s in rows.values())
        rows["probe:done"] = "pass" if done == (ok, len(rows) - ok) else "fail"
    return rows


def run(work) -> dict[str, str]:
    """Both in one fresh Dine: neither creates a VM. A missing line leaves its rows unrun."""
    work.mkdir(parents=True)
    phone = iosdrive.Phone()
    try:
        r = iosdrive.Run(phone, "hello", work / "log")
        try:
            if r.error:
                raise iosdrive.Abort(f"the control refused `hello`: {r.error}")
            r.wait(lambda lines: 0 if hello(lines) else None, TIMEOUT)
            try:
                r.request("probe")
            except (iosdrive.Down, iosdrive.CmdError) as e:
                raise iosdrive.Abort(f"`probe` after `hello`: {e}") from None
            r.wait(lambda lines: 0 if "probe:done" in probe(lines) else None, TIMEOUT)
            if r.lost:
                raise iosdrive.Abort(r.lost)
            lines = r.snapshot()
        finally:
            r.close()
    finally:
        phone.end()
    return hello(lines) | probe(lines)


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0], allow_abbrev=False)
    p.add_argument("-f", "--filter", help="regex on row names")
    p.add_argument("--update-expectations", action="store_true",
                   help="drop the entries of rows that pass now and list the rows that ran; refused while a "
                        "regression stands")
    a = p.parse_args()
    stop_on_signals()
    runs = new_run_dir(OUT / "runs")
    try:
        results = run(runs)
    except iosdrive.Abort as e:
        print(f"toolchain: stopped, nothing graded: {e}", file=sys.stderr)
        return 2
    if a.filter:
        results = {n: s for n, s in results.items() if re.search(a.filter, n)}
    for name, status in sorted(results.items()):
        if status != "pass":
            print(f"{name}: {status} (log: {runs / 'log'})")
    passed = sum(s == "pass" for s in results.values())
    c, rc = expect.settle(results, EXPECTATIONS, whole=not a.filter, record=a.update_expectations,
                          new_reason="new failure")
    print(f"toolchain (ios): {passed}/{len(results)} pass, {len(c.expected_failures)} expected failures → {runs}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
