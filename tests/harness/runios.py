# SPDX-License-Identifier: MIT
"""Run stage on the phone (tools/dine test runtime --ios): each test of corpus.toml's [ios] list in a
fresh Dine (one VM per process, as dalvikvm's one per test), started through Dine's dev control from
the jar its dev build bundles, graded like run.py from the VM's output in the syslog.

Per test, runs/<id>/<test>/: output.txt (the VM's output lines), diff (on mismatch), log (every line
of that Dine's capture, with its category).
"""

import json
import re
import time
from pathlib import Path

from common import BUILD
from grade import diff, expected_file, outputs_match, verdict
from dine import iosdrive

ENV = {"DINE_NO_VM": "1"}   # a test's jar needs the process's only VM
PLATFORM = "ios-arm64"   # as the expectations' file names: a test's expected-ios-arm64.txt wins
OUTPUT = "output"   # artbridge's Relay: the VM's stdout and stderr
END = re.compile(r"^art main (returned|threw)$")   # written behind the run's output, on the same stream
# artbridge's refusals and failures, on its own category: no end line follows them
REFUSED = re.compile(r"^art: VM creation failed earlier|^art JNI_CreateJavaVM failed|^art: a run is still active"
                     r"|^art pthread_create")


def unsupported(bundle: dict) -> str | None:
    """Why a built test can't run on the phone, or None."""
    if bundle["check"]:
        return "a check script runs on the host only"
    if bundle["secondary"] and bundle["ex_jar"]:
        return "the class path holds the test's jar only"
    return None


def art_line(bundle: dict, log_tags: str) -> str:
    return "art " + json.dumps({"jar": f"dev/{bundle['jar']}", "main": bundle["main"], "log_tags": log_tags})


def run_one(name: str, bundle: dict, corpus: dict, wd: Path, phone: "iosdrive.Phone", timeout: int,
            network: bool) -> dict:
    if bundle["status"] != "ok":
        return {"name": name, "status": bundle["status"], "reason": bundle["reason"]}
    if bundle.get("network") and not network:
        return {"name": name, "status": "skip", "reason": "needs network"}
    if problem := unsupported(bundle):
        return {"name": name, "status": "fail", "reason": problem}
    wd.mkdir(parents=True)
    start = time.monotonic()
    run = iosdrive.Run(phone, art_line(bundle, corpus["run"]["log_tags"]), wd / "log", ENV)
    try:
        if run.error:
            return {"name": name, "status": "fail", "reason": f"the control refused it: {run.error}"}
        end = run.wait(lambda lines: next((i for i, (c, t) in enumerate(lines)
                                           if c == OUTPUT and END.match(t) or c == "art" and REFUSED.match(t)), None),
                       timeout)
        seconds = round(time.monotonic() - start, 2)
        lines = run.snapshot()
        output = [t for c, t in lines[:end] if c == OUTPUT]
        (wd / "output.txt").write_text("".join(l + "\n" for l in output))
        if run.lost:
            raise iosdrive.Abort(run.lost)
        result = {"name": name, "seconds": seconds}
        if end is None:
            if not run.alive():
                return result | {"status": "crash", "reason": "Dine's process is gone"}
            return result | {"status": "timeout"}
        category, last = lines[end]
        if category != OUTPUT:
            return result | {"status": "fail", "reason": last}
        rc = 0 if END.match(last)[1] == "returned" else 1
        expected = expected_file(BUILD / name, PLATFORM).read_text(errors="replace")
        actual = "".join(l + "\n" for l in output)
        matched = outputs_match(expected, actual)
        if not matched:
            (wd / "diff").write_text(diff(expected, actual))
        return result | {"exit": rc, "status": verdict(rc, matched)}
    finally:
        run.close()


def run_all(bundles: dict[str, dict], corpus: dict, run_dir: Path, timeout: int | None, network: bool) -> dict[str, dict]:
    """One test at a time: one phone. iosdrive.Abort (the phone failed the run) goes to the caller."""
    phone = iosdrive.Phone()
    try:
        results = {}
        for name in sorted(bundles):
            t = corpus.get("timeouts", {}).get(name) or bundles[name].get("timeout") or timeout or corpus["run"]["timeout"]
            results[name] = run_one(name, bundles[name], corpus, run_dir / name, phone, t, network)
            print(f"  {name}: {results[name]['status']}", flush=True)
        return results
    finally:
        phone.end()
