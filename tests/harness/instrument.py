# SPDX-License-Identifier: MIT
"""The framework suite on the phone (tools/dine test framework --ios): the bundled test APKs as instrumented apps
of one Dine on the phone, started through its dev control and graded from the VM's output, which the control hands
over (the syslog loses lines, :=bug-tracker::TOOL-47=:).

Per run, runs/<id>/: dine-<n>.log (that Dine's syslog), <suite>/output (what the VM wrote from its start on),
<suite>/times.tsv (test, seconds) and apps.tsv (suite, seconds, tests, status, Dine's footprint in MiB after its end,
number of the Dine). `suite:dine` is the run's own row: a death of Dine that no app is charged with.
"""

import json
import re
import time
from dataclasses import dataclass, field
from pathlib import Path

import framework
from dine import iosdrive
from dine.dbg.targets.base import CmdError

ENV = {"ATL_WATCH_LIMITS": "60000,120000", "DINE_TEST_PROCESS_MODE": "one-process"}
PAIR = ("statics", "statics-other")   # their tests wait for each other
POLL = 0.2
STALL = 120       # s without output
APP_LIMIT = 300   # s from an app's start request, whatever it prints
LATE = 1          # s for the output of an app that left the list
END_LIMIT = 20    # s (an end takes up to 17, nav.h) from the end code, or from the end's beginning, until Dine lets go of the app
LINK_LIMIT = 60   # s of requests that never reach Dine
PAGES = 64        # of output per poll: a chatty test leaves the other checks their turn
MARK_LIMIT = 10   # s for a mark to come through the output
MARK_ASKS = 4
SHARED = "dine"
POLLED = ("output", "apps", "settled")   # repeated: not written to the Dine's log


@dataclass
class App:
    name: str
    package: str
    start: int = 0                # where its text begins
    scanned: int = 0
    asked: float = 0              # when its start was asked for
    test: str = ""                # the last that started
    begun: dict[str, float] = field(default_factory=dict)
    ended: dict[str, float] = field(default_factory=dict)
    block: dict[str, str] = field(default_factory=dict)
    coded: float | None = None    # when its end code was read
    ending: float | None = None   # when Dine first showed its end as begun
    unlisted: float | None = None
    back: bool = False            # it was seen in the back
    waits: str | None = None      # the test that ran then
    problems: list[str] = field(default_factory=list)

    @property
    def apk(self) -> str:
        return f"dev/app-code/{self.name}.apk"

    def scan(self, text: str) -> None:
        """Test times and the end code from the whole lines not read yet."""
        end = text.rfind("\n") + 1
        for line in text[self.scanned:end].splitlines():
            m = framework.PREFIXED.fullmatch(line)
            if not m or m[1] != self.package:
                continue
            head, _, value = m[2].partition(": ")
            if head == "INSTRUMENTATION_STATUS":
                key, _, value = value.partition("=")
                self.block[key] = value
            elif head == "INSTRUMENTATION_STATUS_CODE":
                if "class" in self.block and "test" in self.block:
                    test = f"{self.block['class']}#{self.block['test']}"
                    if value == "1":
                        self.test, self.begun[test] = test, time.monotonic()
                    else:
                        self.ended[test] = time.monotonic()
                self.block = {}
            elif head == "INSTRUMENTATION_CODE":
                self.coded = time.monotonic()
        self.scanned = max(self.scanned, end)


def names(line: str, package: str) -> bool:
    """package alone, not as a part of a longer one."""
    return re.search(rf"(?<![\w.]){re.escape(package)}(?!\.?\w)", line) is not None


class Runner:
    def __init__(self, work: Path, phone: iosdrive.Phone, out):
        self.work, self.phone, self.out = work, phone, out
        self.run: iosdrive.Run | None = None
        self.dines = 0
        self.text = ""                     # that Dine's output as far as read
        self.next = 0                      # the byte of it to ask for
        self.footprint: int | None = None
        self.heard = 0.0                   # when output last came, or an app was started
        self.marks = 0
        self.running: list[App] = []
        self.packages: list[str] = []      # of the group that runs
        self.judged: dict[str, int] = {}   # its graded ones: how far the text was looked through for each
        self.covered = 0                   # how far the text was looked through for failures
        self.last = ""                     # the app graded last
        self.deaths: list[str] = []
        self.problems: list[str] = []      # the run's own besides the deaths
        self.done: list[tuple[str, framework.Run, str]] = []

    def drop(self) -> None:
        """The next app gets a new Dine."""
        if self.run:
            self.run.close()
            self.run = None

    def died(self, when: str, e: iosdrive.Down) -> None:
        """A death that no app is charged with."""
        self.deaths.append(f"Dine died {when}: {e}")
        self.uncovered()
        self.drop()

    def uncovered(self) -> None:
        """Failures that Dine printed while no app ran in it."""
        self.problems += framework.stderr_problems(self.text[self.covered:])
        self.covered = len(self.text)

    def ask(self, line: str) -> dict:
        log = line.split(" ", 1)[0] not in POLLED
        until = time.monotonic() + LINK_LIMIT
        while True:
            try:
                return self.run.request(line, log=log)
            except iosdrive.Unsent as e:
                if time.monotonic() >= until:
                    raise iosdrive.Abort(f"the phone's link is down: {e}") from None
                time.sleep(POLL)

    def drain(self) -> None:
        for _ in range(PAGES):
            reply = self.ask("output " + json.dumps({"from": self.next}))
            self.footprint = reply["footprint"]
            if reply["next"] == self.next:
                return
            self.text += reply["text"]
            self.next = reply["next"]
            self.heard = time.monotonic()

    def mark(self) -> None:
        """Reads the output up to a line written now: what Dine wrote before is all here then."""
        for _ in range(MARK_ASKS):
            self.marks += 1
            line, at = f"artbridge: mark {self.marks}\n", len(self.text)
            self.ask("mark " + json.dumps({"id": self.marks}))
            until = time.monotonic() + MARK_LIMIT
            while True:
                self.drain()
                if line in self.text[at:]:
                    return
                if time.monotonic() >= until:
                    break
                time.sleep(POLL)
        self.problems.append(f"mark {self.marks} never came, after {self.last}")

    def start(self, app: App) -> str | None:
        """Its status when it can't start."""
        line = "instrument " + json.dumps({"apk": app.apk, "runner": framework.RUNNER, "title": app.name})
        if self.run:
            try:
                self.drain()
            except iosdrive.Down as e:
                if self.running:
                    raise
                self.died(f"before {app.name}", e)
            if not self.running:
                self.uncovered()
        app.asked = time.monotonic()
        self.running.append(app)
        problem = None
        new = not self.run
        if not new:
            app.start = app.scanned = len(self.text)
            try:
                self.ask(line)
            except CmdError as e:
                problem = f"the control refused it: {e}"
        else:
            self.dines += 1
            self.text, self.next, self.covered, self.footprint = "", 0, 0, None
            app.start = app.scanned = 0
            self.run = iosdrive.Run(self.phone, line, self.work / f"dine-{self.dines}.log", ENV)
            problem = self.run.error
        self.heard = time.monotonic()
        if problem is None:
            return None
        app.problems.append(problem)
        self.ask("ping")   # Down: it was Dine's death, not a refusal
        if new:
            self.drop()
        return "fail"

    def group(self, apps: list[App]) -> None:
        """One app, or a pair that runs side by side, until each has finished."""
        self.running, self.packages, self.judged = [], [a.package for a in apps], {}
        first = len(self.done)
        try:
            for app in apps:
                if self.running:
                    self.ask("minimize")
                    if problem := iosdrive.settle(lambda: self.ask("settled"), iosdrive.SETTLES):
                        app.problems.append(problem)
                if status := self.start(app):
                    self.running.remove(app)
                    self.finish(app, status)
            self.watch(alone=len(apps) == 1)
        except iosdrive.Down as e:
            self.drop()
            graded = {name for name, _, _ in self.done[first:]}
            for app in apps:
                if app.name in graded:
                    continue
                if app in self.running:
                    self.running.remove(app)
                    app.problems.append(f"Dine died: {e}")
                else:
                    app.asked, app.start = time.monotonic(), len(self.text)
                    app.problems.append("not run: Dine died before its start")
                self.finish(app, "crash")

    def watch(self, alone: bool) -> None:
        renew = False
        while self.running:
            time.sleep(POLL)
            self.drain()
            reply = self.ask("apps")
            listed = {a["apk"]: a for a in reply["apps"] if "stopped" not in a}
            stopped = {a["apk"]: a["stopped"] for a in reply["apps"] if "stopped" in a}
            now = time.monotonic()
            for app in list(self.running):
                app.scan(self.text)
                status = None
                ending = app.apk in reply["ending"]
                if ending and app.ending is None:
                    app.ending = now
                if app.apk in listed or ending:
                    app.unlisted = None
                    since = app.ending if app.coded is None else app.coded
                    if since is not None and now - since >= END_LIMIT:
                        app.problems.append("didn't end")
                        renew = True   # it may still be in front, where it would refuse the next start
                    else:
                        if alone and not ending:
                            self.bring_back(app, listed[app.apk]["front"])
                        continue
                elif app.coded is None:
                    app.unlisted = now if app.unlisted is None else app.unlisted
                    if now - app.unlisted < LATE:
                        continue
                if app.apk in stopped:
                    app.problems.append(f"stopped: {stopped[app.apk]}")
                self.running.remove(app)
                self.finish(app, status)
            if self.running and any(now - app.asked >= APP_LIMIT for app in self.running):
                return self.stalled(f"still ran after {APP_LIMIT} s")
            if self.running and now - self.heard >= STALL:
                return self.stalled(f"no output for {STALL} s")
        if renew:
            self.drop()

    def bring_back(self, app: App, front: bool) -> None:
        """An app that a test moved away returns once that test has ended: the test checks it in the back."""
        if front:
            app.back, app.waits = False, None
        elif not app.back:
            app.back = True   # which test moved it shows with the next output
        else:
            if app.waits is None:
                app.waits = app.test
            if not app.waits or app.waits in app.ended:
                try:
                    self.ask(f"restore {app.apk}")
                except CmdError as e:
                    self.run.note(f"# restore: {e}")
                app.back, app.waits = False, None

    def stalled(self, why: str) -> None:
        """The running apps time out, and the next app gets a new Dine."""
        lost = None
        stacked = False
        try:
            for app in self.running:
                try:
                    self.ask(f"dump {app.apk}")
                except CmdError as e:
                    self.run.note(f"# dump: {e}")
            self.drain()
        except iosdrive.NoReply as e:
            stacked = True   # the request took them
            lost = f"Dine gave no reply: {e}"
        except iosdrive.Down as e:
            lost = f"Dine died: {e}"
        if not stacked:
            self.phone.stacks(self.work / f"stacks-{self.run.pid}")
        if lost:
            self.drop()
        for app in list(self.running):
            self.running.remove(app)
            app.problems += [why, lost] if lost else [why]
            self.finish(app, "timeout")
        self.drop()

    def finish(self, app: App, status: str | None) -> None:
        """status: None for an app that ran to its end."""
        self.last = app.name
        if self.run:
            try:
                self.mark()   # late output, and Dine's footprint after the end
            except iosdrive.Down as e:
                if not self.running:   # else the next request charges the others
                    self.died(f"after {app.name}", e)
        text = self.text[app.start:]
        app.scan(self.text)
        result = framework.parse(text, app.package)
        # a line that names only the pair's other app is that one's, unless it came after its grading
        others = {p: self.judged.get(p, len(self.text)) for p in self.packages if p != app.package}
        ours, at = "", app.start
        for line in text.splitlines(keepends=True):
            if names(line, app.package) or not any(names(line, p) and at < judged for p, judged in others.items()):
                ours += line
            at += len(line)
        self.judged[app.package] = len(self.text)
        if not self.running:
            self.covered = len(self.text)
        result.problems += framework.stderr_problems(ours) + app.problems
        status = status or ("fail" if result.problems else "pass")
        seconds = time.monotonic() - app.asked
        self.done.append((app.name, result, status))

        work = self.work / app.name
        work.mkdir(parents=True, exist_ok=True)
        (work / "output").write_text(text)
        (work / "times.tsv").write_text("".join(f"{t}\t{at - app.begun.get(t, at):.1f}\n" for t, at in app.ended.items()))
        footprint = "" if self.footprint is None else self.footprint >> 20
        with open(self.work / "apps.tsv", "a") as tsv:
            tsv.write(f"{app.name}\t{seconds:.1f}\t{len(result.tests)}\t{status}\t{footprint}\t{self.dines}\n")
        passed = sum(s == "pass" for s in result.tests.values())
        self.out(f"{app.name}: {status}, {passed}/{len(result.tests)} tests pass, {seconds:.0f} s")


def run_suites(suites: list[Path], work: Path, phone: iosdrive.Phone, out=print) -> list[tuple[str, framework.Run, str]]:
    """Each suite's run and status, in the order they ended, then the shared row's. iosdrive.Abort (the phone failed
    the run) goes to the caller."""
    work.mkdir(parents=True)
    apps = [App(s.name, framework.manifest_package(s)) for s in sorted(suites, key=lambda s: s.name)]
    pair = [a for a in apps if a.name in PAIR]
    groups = [pair if a in pair else [a] for a in apps if a not in pair[1:]]
    runner = Runner(work, phone, out)
    try:
        for group in groups:
            runner.group(group)
        if runner.run:
            try:
                runner.mark()   # a Dine that died after the last app
                runner.uncovered()
            except iosdrive.Down as e:
                runner.died(f"after {runner.last}", e)
    finally:
        runner.drop()
    status = "crash" if runner.deaths else "fail" if runner.problems else "pass"
    return [*runner.done, (SHARED, framework.Run(problems=runner.deaths + runner.problems), status)]
