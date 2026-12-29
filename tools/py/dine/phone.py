# SPDX-License-Identifier: MIT
"""`tools/dine test phone`: every suite that runs on the phone, one after another, or only the areas named. An area is a folder of
dine-atl's app-code and app-ui suites, or what a dine-ui scenario names; the suites without areas go by their own names."""

import importlib
import signal
import subprocess
import sys
import time

from . import dineui, iosdrive
from .paths import ROOT, DineError

WHOLE = {"runtime": ["--ios"], "toolchain": [], "apps": ["--ios"]}   # the suites without areas, with their arguments


def _harness(name: str):
    if (folder := str(ROOT / "tests/harness")) not in sys.path:
        sys.path.insert(0, folder)
    return importlib.import_module(name)


def areas() -> dict[str, set[str]]:
    """Each suite's areas on the phone."""
    appcode, appui = _harness("appcode"), _harness("appui")
    code = {appcode.suite_id(m.parent).split("/")[0] for m in appcode.SUITES.rglob("AndroidManifest.xml") if appcode.runs_on(m.parent, "ios")}
    ui = {name.split(":")[0] for name, row in appui.load(appui.SUITE).items() if row.runs_on(appui.IOS)}
    return {"app-code": code, "app-ui": ui, "dine-ui": {sc.area for sc in dineui.table(iosdrive.APP)}}


def commands(names: list[str], fresh: bool, by_suite: dict[str, set[str]]) -> list[tuple[str, list[str]]]:
    """The suites to run with their arguments; no names: all, whole."""
    known = set().union(WHOLE, *by_suite.values())
    if unknown := sorted(set(names) - known):
        raise DineError(f"no area or suite {', '.join(unknown)}; there are: {', '.join(sorted(known))}")
    out = []
    for suite, its in by_suite.items():
        chosen = sorted(its & set(names))
        if names and not chosen:
            continue
        if suite == "dine-ui":
            args = chosen
        else:
            end = ":" if suite == "app-ui" else "(/|$)"
            args = ["--ios", *(["--fresh"] if fresh and suite == "app-ui" else []), *(["-f", f"^({'|'.join(chosen)}){end}"] if names else [])]
        out.append((suite, args))
    return out + [(suite, args) for suite, args in WHOLE.items() if not names or suite in names]


def listing(by_suite: dict[str, set[str]]) -> str:
    every = sorted(set().union(*by_suite.values()))
    wide = max(map(len, every))
    return "\n".join([*(f"{area:{wide}}  {', '.join(s for s, its in by_suite.items() if area in its)}" for area in every),
                      f"without areas: {', '.join(WHOLE)}"])


def blank() -> None:
    """A fresh Dine under a black window, for a phone that nobody watches."""
    iosdrive.Phone().launch()
    iosdrive.send("blank", 10, iosdrive.control, print, lambda: None)


def call(cmd: list[str]) -> int:
    """The suite's exit status. A stop signal goes on to the suite as one ^C, and stops the run once the suite has ended: it ends its Dine
    itself, and a second signal would cut that short. Hence a process group of its own, out of the terminal's reach."""
    stopped = []
    proc = subprocess.Popen(cmd, process_group=0)

    def stop(signum, _):
        if not stopped:
            proc.send_signal(signal.SIGINT)
        stopped.append(signum)
    old = {sig: signal.signal(sig, stop) for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)}
    try:
        rc = proc.wait()
    finally:
        for sig, handler in old.items():
            signal.signal(sig, handler)
    if stopped:
        sys.exit(128 + stopped[0])
    return rc


def run(names: list[str], fresh: bool, black: bool = False, call=call) -> int:
    """Each suite once, the next one after a failure too; 1 when any failed. `black`: `blank` at the end, after a stop signal too."""
    suites = commands(names, fresh, areas())
    try:
        return _run(suites, call)
    finally:
        if black:
            blank()


def _run(suites: list[tuple[str, list[str]]], call) -> int:
    results = []
    for suite, args in suites:
        print(f"==> {suite} {' '.join(args)}".rstrip(), flush=True)
        began = time.monotonic()
        rc = call([str(ROOT / "tools/dine"), "test", suite, *args])
        results.append((suite, rc, time.monotonic() - began))
    for suite, rc, took in results:
        print(f"{suite}: {'ok' if rc == 0 else f'FAILED (exit {rc})'}, {took:.0f} s")
    print(f"phone: {sum(rc == 0 for _, rc, _ in results)}/{len(results)} suites, {sum(took for *_, took in results):.0f} s")
    return int(any(rc for _, rc, _ in results))
