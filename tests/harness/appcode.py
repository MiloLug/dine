#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""tools/dine test app-code: android.* JUnit3 suites run in-VM on the headless ATL build, or with
--gtk on the gtk build (needs a display); --one-vm runs them side by side in one VM of the one-process
headless build; --ios runs them in Dine on the phone (instrument.py).

Each folder below dine-atl/tests/app-code/ with a manifest is a test APK (a suite), named by its
path there (isolation/target-25); the runner finds its TestCases in the dex. A file `targets` beside the
manifest names those it runs on (headless, gtk, ios), one per line; without one it runs on all.
Results are `<Class>#<test>` plus `suite:<name>` for the run itself (and `suite:one-vm` for the
shared VM); each build has its own expectations file.
"""

import argparse
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

import apk
import expect
from common import JOBS, PREFIX, ROOT, new_run_dir, parallel, run, stop_on_signals
from dine import gtkdrive, iosdrive

SUITES = ROOT / "dine-atl/tests/app-code"
OUT = ROOT / "out/tests/app-code"
JUNIT = (PREFIX / "lib/java/core-junit_classes.jar", PREFIX / "lib/java/junit-runner_classes.jar")
RUNNER = "android.test.InstrumentationTestRunner"
TIMEOUT = 120
TARGETS = ("headless", "gtk", "ios")

STATUS_CODES = {0: "pass", -1: "fail", -2: "fail"}   # -1 error, -2 assertion failure
MULTILINE = {"stream", "stack"}
# Instrumentation's lines carry their app's package; unprefixed ones are ATL's own stdout
PREFIXED = re.compile(r"\[([\w.]+)\] (.*)")
# stderr: an upcall printed an app's exception and went on (clear_app_exception); no test may rely on it
CLEARED = "atl: app exception cleared:"
FAILED = re.compile(r"^atl: app failed: |^atl: D02 |JNI DETECTED ERROR")


@dataclass(frozen=True)
class Build:
    target: str   # of TARGETS
    dir: Path
    expectations: Path
    jobs: int
    process_mode: str = "per-process"   # what ProcessModeTest has to find
    java: Path | None = None   # the build dir of its jars; None: its own

    @property
    def java_dir(self) -> Path:
        return self.java or self.dir

    def classpath(self) -> tuple[Path, ...]:
        # not dexed: the device copy is ./test_runner.jar
        return (self.java_dir / "src/test-runner/test_runner.jar", *JUNIT)


HEADLESS = Build("headless", ROOT / "out/linux/build/dine-atl-headless", SUITES / "expectations/linux-x86_64-headless.json",
                 JOBS)
ONE_PROCESS = Build("headless", ROOT / "out/linux/build/dine-atl-headless-one", SUITES / "expectations/linux-x86_64-headless-one.json",
                    JOBS, "one-process", HEADLESS.dir)
# one suite at a time: their windows share the display
GTK = Build("gtk", ROOT / "out/linux/build/dine-atl", SUITES / "expectations/linux-x86_64-gtk.json", 1)
IOS_EXPECTATIONS = "expectations/ios-arm64-uikit.json"


@dataclass
class Run:
    tests: dict[str, str] = field(default_factory=dict)
    problems: list[str] = field(default_factory=list)


def lines_by_package(stdout: str) -> dict[str, list[str]]:
    """Instrumentation's lines by the package that printed them, prefix stripped."""
    lines: dict[str, list[str]] = {}
    for line in stdout.splitlines():
        if m := PREFIXED.fullmatch(line):
            lines.setdefault(m[1], []).append(m[2])
    return lines


def parse(stdout: str, package: str | None = None) -> Run:
    """`am instrument -r` output of one app (package; None: a run of one app): INSTRUMENTATION_STATUS
    key=value lines, each block ended by INSTRUMENTATION_STATUS_CODE; INSTRUMENTATION_CODE ends the
    run."""
    by_package = lines_by_package(stdout)
    if package is None:
        lines = [line for app in by_package.values() for line in app]
    else:
        lines = by_package.get(package, [])
    run = Run()
    block: dict[str, str] = {}
    key = None
    numtests = None
    started: set[str] = set()
    finished = False
    for line in lines:
        if line.startswith("INSTRUMENTATION_STATUS: "):
            key, _, value = line[len("INSTRUMENTATION_STATUS: "):].partition("=")
            block[key] = value
        elif line.startswith("INSTRUMENTATION_STATUS_CODE: "):
            code = int(line.split(": ", 1)[1])
            if "shortMsg" in block:
                run.problems.append(f"aborted: {block['shortMsg']}")
            if "class" in block and "test" in block:
                name = f"{block['class']}#{block['test']}"
                if code == 1:
                    started.add(name)
                else:
                    run.tests[name] = STATUS_CODES.get(code, "fail")
            if "numtests" in block:
                numtests = int(block["numtests"])
            block, key = {}, None
        elif line.startswith("INSTRUMENTATION_RESULT: "):
            key = None
            if line.startswith("INSTRUMENTATION_RESULT: shortMsg="):
                run.problems.append(f"aborted by an uncaught exception: {line.partition('=')[2]} (stack in stderr)")
        elif line.startswith("INSTRUMENTATION_CODE: "):
            finished = line == "INSTRUMENTATION_CODE: -1"
            if not finished:
                run.problems.append(line)
        elif key in MULTILINE:
            block[key] += "\n" + line
    for name in started - run.tests.keys():
        run.tests[name] = "fail"
        run.problems.append(f"{name} never finished")
    if not finished:
        run.problems.append("no INSTRUMENTATION_CODE: -1")
    if not numtests:
        run.problems.append("no tests found")
    elif len(run.tests) != numtests:
        run.problems.append(f"{len(run.tests)} of {numtests} tests reported")
    return run


def stderr_problems(stderr: str) -> list[str]:
    """What fails a suite whose tests all pass."""
    n = stderr.count(CLEARED)
    return ([f"{n} app exception{'s' if n > 1 else ''} printed and cleared by an upcall (stack in stderr)"] if n else []) + [
        f"in stderr: {line}" for line in stderr.splitlines() if FAILED.search(line)]


def test_env(work: Path, build: Build) -> dict[str, str]:
    # MALLOC_PERTURB_ fills freed memory, so a use-after-free fails instead of reading intact data
    return dict(os.environ, RUN_FROM_BUILDDIR="1", DINE_PREFIX=str(work / "data"), MALLOC_PERTURB_="85",
                DINE_TEST_PROCESS_MODE=build.process_mode, **gtkdrive.keyring_env(work / "data"), **gtkdrive.speech_env())


def run_suite(suite: Path, work: Path, build: Build) -> tuple[str, Run, str]:
    work.mkdir(parents=True, exist_ok=True)   # permissions/legacy may have made permissions
    package = OUT / "apks" / f"{suite_id(suite)}.apk"
    try:
        apk.build(suite, package, build.classpath(), atl=build.java_dir)
    except (subprocess.CalledProcessError, SystemExit) as e:
        return suite_id(suite), Run(problems=[f"APK build failed: {e}"]), "fail"
    (work / "data").mkdir()
    cmd = ["./android-translation-layer", "--instrument", RUNNER, str(package), "-X", "-Xint"]
    with open(work / "stdout", "w") as out, open(work / "stderr", "w") as err:
        rc = run(cmd, TIMEOUT, cwd=build.dir, env=test_env(work, build), stdout=out, stderr=err)
    result = parse((work / "stdout").read_text(errors="replace"))
    result.problems += stderr_problems((work / "stderr").read_text(errors="replace"))
    if rc is None:
        return suite_id(suite), result, "timeout"
    if rc != 0:
        result.problems.append(f"exit {rc}")
    return suite_id(suite), result, "fail" if result.problems else "pass"


def suite_id(suite: Path) -> str:
    return suite.relative_to(SUITES).as_posix()


def runs_on(suite: Path, target: str) -> bool:
    file = suite / "targets"
    if not file.exists():
        return True
    names = file.read_text().split()
    if not names or set(names) - set(TARGETS):
        sys.exit(f"{file}: want some of {', '.join(TARGETS)}, one per line")
    return target in names


def manifest_package(suite: Path) -> str:
    return re.search(r'package="([^"]+)"', (suite / "AndroidManifest.xml").read_text())[1]


def run_one_vm(suites: list[Path], work: Path, build: Build) -> tuple[dict[str, tuple[Run, str]], Run, str]:
    """All suites as apps of one VM: each suite's run and status, and the shared run's."""
    work.mkdir(parents=True)
    shared = Run()
    cmd = ["./android-translation-layer"]
    for suite in suites:
        package = OUT / "apks" / f"{suite_id(suite)}.apk"
        try:
            apk.build(suite, package, build.classpath(), atl=build.java_dir)
        except (subprocess.CalledProcessError, SystemExit) as e:
            shared.problems.append(f"{suite_id(suite)}: APK build failed: {e}")
            return {}, shared, "fail"
        cmd += ["--instrument", RUNNER, str(package)]
    (work / "data").mkdir()
    env = {**test_env(work, build), "DINE_TEST_APPS": ",".join(manifest_package(s) for s in suites)}
    with open(work / "stdout", "w") as out, open(work / "stderr", "w") as err:
        rc = run(cmd, TIMEOUT * len(suites), cwd=build.dir, env=env, stdout=out, stderr=err)
    status = "timeout" if rc is None else None
    if rc:
        shared.problems.append(f"exit {rc}")
    shared.problems += stderr_problems((work / "stderr").read_text(errors="replace"))
    stdout = (work / "stdout").read_text(errors="replace")
    runs = {}
    for suite in suites:
        result = parse(stdout, manifest_package(suite))
        runs[suite_id(suite)] = result, status or ("fail" if result.problems else "pass")
    return runs, shared, status or ("fail" if shared.problems else "pass")


def build_for_phone(suites: list[Path], clean: bool) -> int:
    """The APKs that Dine's dev build bundles, against the gtk build like the others it bundles."""
    out = OUT / "apks-ios"
    if clean:
        shutil.rmtree(out, ignore_errors=True)   # build-ios-dev.sh bundles whatever is there

    def build(suite: Path) -> str | None:
        try:
            apk.build(suite, out / f"{suite_id(suite)}.apk", GTK.classpath(), atl=GTK.java_dir)
        except (subprocess.CalledProcessError, SystemExit) as e:
            return f"{suite_id(suite)}: APK build failed: {e}"
        return None

    errors = [e for e in parallel(build, suites, JOBS, "app-code APKs") if e]
    for error in errors:
        print(error, file=sys.stderr)
    return 1 if errors else 0


def run_on_phone(suites: list[Path], runs: Path, a: argparse.Namespace) -> int:
    import instrument   # it imports this module
    phone = None
    try:
        phone = iosdrive.Phone()
        done = instrument.run_suites(suites, runs, phone)
    except iosdrive.Abort as e:
        print(f"app-code (ios): stopped, nothing graded: {e}", file=sys.stderr)
        return 2
    finally:
        if phone:
            try:
                phone.end()
            except iosdrive.Abort as e:   # raised here, it would replace the run's own end
                print(f"app-code (ios): Dine may still run: {e}", file=sys.stderr)
    results: dict[str, str] = {}
    for name, result, status in sorted(done, key=lambda d: d[0]):
        results[f"suite:{name}"] = status
        results.update(result.tests)
        for problem in result.problems:
            print(f"{name}: {problem} (log: {runs if name == instrument.SHARED else runs / name})")
    return settle(results, SUITES / IOS_EXPECTATIONS, a, " (ios)", len(suites), runs)


def settle(results: dict[str, str], expectations: Path, a: argparse.Namespace, label: str, n_suites: int,
           runs: Path) -> int:
    passed = sum(s == "pass" for n, s in results.items() if not n.startswith("suite:"))
    n_suite_rows = sum(n.startswith("suite:") for n in results)
    c, rc = expect.settle(results, expectations, whole=not a.filter, record=a.update_expectations,
                          new_reason="new failure", listed=lambda name: not name.startswith("suite:"))
    print(f"app-code{label}: {n_suites} suites, {passed}/{len(results) - n_suite_rows} tests pass, "
          f"{len(c.expected_failures)} expected failures → {runs}")
    return rc


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0], allow_abbrev=False)
    p.add_argument("-f", "--filter", help="regex on suite names")
    p.add_argument("--gtk", action="store_true", help="run on the gtk build (needs a display; tools/dine test "
                                                        "app-code --gtk gives it a hidden one)")
    p.add_argument("--one-vm", action="store_true", help="run the suites side by side in one VM of the one-process headless build")
    p.add_argument("--ios", action="store_true", help="run in Dine on the phone, its suites as instrumented apps of one "
                                                       "Dine (its dev build, after tools/dine ios run)")
    p.add_argument("--build", action="store_true", help="build the APKs that Dine's dev build bundles and run nothing")
    p.add_argument("--update-expectations", action="store_true",
                   help="drop the entries of tests that pass now and list the tests that ran; refused while "
                        "a regression stands")
    a = p.parse_args()

    if a.one_vm and a.gtk:
        sys.exit("--one-vm runs on the one-process headless build: gtk runs one app per process")
    if a.ios and (a.gtk or a.one_vm):
        sys.exit("--ios runs on the phone: without --gtk and --one-vm")
    build = GTK if a.gtk or a.build or a.ios else ONE_PROCESS if a.one_vm else HEADLESS
    if a.gtk and not (os.environ.get("WAYLAND_DISPLAY") or os.environ.get("DISPLAY")):
        sys.exit("--gtk needs a display: run it as tools/dine test app-code --gtk")
    needed = () if a.ios else (build.dir / "test_runner.jar",) if a.build else (
        build.dir / "android-translation-layer", build.dir / "test_runner.jar")
    for f in needed:
        if not f.exists():
            sys.exit(f"missing {f}: run tools/dine linux build")
    target = "ios" if a.ios or a.build else build.target
    suites = [s for s in sorted(m.parent for m in SUITES.rglob("AndroidManifest.xml")) if runs_on(s, target)]
    if a.filter:
        suites = [d for d in suites if re.search(a.filter, suite_id(d))]
    if not suites:
        sys.exit(f"no suite in {SUITES} for {target} matches")
    stop_on_signals()
    if a.build:
        return build_for_phone(suites, clean=not a.filter)
    runs = new_run_dir(OUT / "runs")
    if a.ios:
        return run_on_phone(suites, runs, a)
    results: dict[str, str] = {}
    if a.one_vm:
        by_suite, shared, status = run_one_vm(suites, runs / "one-vm", build)
        done = [(name, result, suite_status) for name, (result, suite_status) in by_suite.items()]
        results["suite:one-vm"] = status
        for problem in shared.problems:
            print(f"one-vm: {problem} (log: {runs / 'one-vm'})")
    else:
        done = parallel(lambda s: run_suite(s, runs / suite_id(s), build), suites, build.jobs, "app-code")

    for name, result, status in sorted(done, key=lambda d: d[0]):
        results[f"suite:{name}"] = status
        results.update(result.tests)
        for problem in result.problems:
            print(f"{name}: {problem} (log: {runs / ('one-vm' if a.one_vm else name)})")
    return settle(results, build.expectations, a, " (one VM)" if a.one_vm else "", len(suites), runs)


if __name__ == "__main__":
    sys.exit(main())
