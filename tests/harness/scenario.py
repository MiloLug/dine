# SPDX-License-Identifier: MIT
"""The app-ui suite's scenario format (dine-atl/tests/app-ui/README.md) and the matcher that
plays one scenario against a target's output stream."""

import dataclasses
import difflib
import queue
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Protocol, Sequence

from common import ROOT
from dine.viewtree import Tree

SUITE = ROOT / "dine-atl/tests/app-ui"
APKS = SUITE / "apks"         # the test APKs' sources
PACKAGE = ROOT / "dine-atl/tests/package"
GOLDENS = SUITE / "goldens"   # the files scenarios compare against
PRIVATE_BUS = SUITE / "private-bus.conf"   # of a row that needs a D-Bus session bus of its own
TIMEOUT = 60        # s a row may take
LINE_TIMEOUT = 30   # s of quiet before a wanted line fails
FAULTS = re.compile(r"^\tat |UnsatisfiedLinkError|JNI DETECTED ERROR|Runtime aborting|FATAL EXCEPTION"
                    r"|^atl: app failed: |^atl: hung: |^atl: D02 again, |^atl: fail: busy|^dump: (busy|timed out|not posted|no window)")
LOG_PREFIX = re.compile(r"^[VDIWEFA]/[^(]*\(\s*\d+\): ")   # ANDROID_PRINTF_LOG=brief
LOG_TAG = re.compile(r"^[VDIWEFA]/([^(]*?) *\(\s*\d+\): ")
POLL_EVERY = 0.2    # s between a poll's queries
NO_PACKAGE = ("A10", "A11")   # failures of an app that has no package yet: a report names its APK
DUMP_END = "viewtree: end"
DUMP_LINES = ("viewtree:", "textcolor: ", "textruns:")


@dataclass(frozen=True)
class Apk:
    name: str
    src: Path | None = None    # built by the runner
    file: Path | None = None   # used as it is
    bundled: str | None = None   # its path in Dine's dev bundle (tools/libexec/build-ios-dev.sh)
    package: str | None = None   # as a failure's report names it; None: by its file's name
    key: Path | None = None   # signs what the runner builds
    version: int | None = None   # the version code it is built with; None: the manifest's

    @property
    def reported_as(self) -> str:
        return self.package or self.file_name

    @property
    def file_name(self) -> str:
        return self.file.name if self.file else Path(self.bundled or f"{self.name}.apk").name

    def reported_for(self, failure: "Failure | None") -> str:
        return self.file_name if failure and failure.code in NO_PACKAGE else self.reported_as


def source(name: str) -> Apk:
    package = re.search(r'package="([^"]+)"', (APKS / name / "AndroidManifest.xml").read_text())[1]
    return Apk(name, src=APKS / name, bundled=f"dev/{name}.apk", package=package)


def update(apk: Apk, version: int) -> Apk:
    """A source() APK with a version code, for the targets whose APKs the runner builds."""
    return dataclasses.replace(apk, name=f"{apk.name}-v{version}", bundled=None, version=version)


def third_party(file: str) -> Apk:
    return Apk(Path(file).stem, file=ROOT / "third_party/apks" / file, bundled=f"dev/{file}")


def package_fixture(name: str) -> Apk:
    """The package suite's fixture app of that name."""
    return Apk(name, src=PACKAGE / "fixtures" / name, bundled=f"dev/package/{name}.apk", key=PACKAGE / "keys/a.p12")


@dataclass(frozen=True)
class Start:
    apk: Apk
    activity: str
    dpi: int | None = None
    back: bool = False   # -b: minimized before the start
    env: dict[str, str] = field(default_factory=dict)
    vm_args: tuple[str, ...] = ()
    jit: bool = False   # as a user starts an app: without the suites' `-Xint`
    wrap: tuple[str, ...] = ()   # argv before ATL's (dbus-run-session … --)


class Ctx:
    """What a computed argument, an expected line or a check reads: the lines read so far (log prefix
    dropped), when each came, and the dumps parsed so far."""

    def __init__(self, stream: "Stream", session: "Session | None" = None):
        self._stream = stream
        self.session = session
        self.tree: Tree | None = None   # the last dump's
        self.trees: dict[str, Tree] = {}
        self.reply: dict | None = None   # the target's answer to the last command
        self.kept: dict[str, Any] = {}

    @property
    def lines(self) -> list[str]:
        return [strip(line) for line in self._stream.consumed()]

    @property
    def times(self) -> list[float]:
        return self._stream.times()

    def matches(self, pattern: str) -> list[re.Match]:
        return [m for line in self.lines if (m := re.search(pattern, line))]

    def tree_named(self, name: str | None) -> Tree:
        t = self.trees.get(name) if name else self.tree
        if t is None:
            raise Failed(f"no dump named {name} read yet" if name else "no dump read yet")
        return t


Value = Any   # a value, or a callable of the Ctx giving it


def call(fn: Callable[[Ctx], Any], ctx: Ctx):
    """A scenario's callable: what it can't find or unpack fails the row, not the run."""
    try:
        return fn(ctx)
    except (LookupError, ValueError) as e:
        raise Failed(str(e)) from None


def resolve(value: Value, ctx: Ctx):
    return call(value, ctx) if callable(value) else value


@dataclass(frozen=True)
class At:
    """A node's centre in a dump, moved by dx, dy: a computed point for any verb."""
    text: str | None = None
    cls: str | None = None
    nth: int | None = None
    dx: int = 0
    dy: int = 0
    tree: str | None = None   # a named dump's; None: the last

    def __call__(self, ctx: Ctx) -> tuple[int, int]:
        x, y = ctx.session.centre(self, ctx)
        return x + self.dx, y + self.dy


def tree_centre(at: At, ctx: Ctx) -> tuple[int, int]:
    """A Session's centre from the dumps the scenario read."""
    return ctx.tree_named(at.tree).find(at.text, at.cls, at.nth).centre


def at(text: str | None = None, cls: str | None = None, nth: int | None = None, dx: int = 0, dy: int = 0,
       tree: str | None = None) -> At:
    return At(text, cls, nth, dx, dy, tree)


@dataclass(frozen=True)
class Command:
    verb: str
    args: tuple = ()
    app: int | None = None   # on()'s


@dataclass(frozen=True)
class Expect:
    lines: tuple


@dataclass(frozen=True)
class Apart:
    key: str
    lines: tuple


@dataclass(frozen=True)
class Wait:
    patterns: tuple[str, ...]


@dataclass(frozen=True)
class Seek:
    pattern: str


@dataclass(frozen=True)
class Logged:
    patterns: tuple[str, ...]


@dataclass(frozen=True)
class Absent:
    patterns: tuple[str, ...]


@dataclass(frozen=True)
class Check:
    fn: Callable[[Ctx], str | None]


@dataclass(frozen=True)
class Dump:
    send: bool
    name: str | None = None
    golden: str | None = None
    check: Callable[[Ctx], str | None] | None = None
    app: int | None = None


@dataclass(frozen=True)
class Failure:
    code: str
    summary: str   # a regex for all of it
    thread: str | None = None   # a regex for the thread its FATAL EXCEPTION names; None: it prints none
    trace: str | None = None    # a regex for the line above its stack trace, where it has one without FATAL EXCEPTION


@dataclass(frozen=True)
class Ends:
    status: Value   # None: any
    app: int | None = None   # None: the process
    failure: Failure | None = None


@dataclass(frozen=True)
class Replied:
    fields: dict


@dataclass(frozen=True)
class Poll:
    cmd: Command
    ok: Callable[[dict], bool]
    timeout: float
    what: str


@dataclass(frozen=True)
class Golden:
    file: str
    pattern: str


@dataclass(frozen=True)
class Only:
    targets: tuple[str, ...]
    item: Any


@dataclass(frozen=True)
class Tag:
    name: str


@dataclass(frozen=True)
class Pause:
    seconds: float


@dataclass(frozen=True)
class Keep:
    name: str
    value: Any


CHECKS = (Logged, Absent, Check, Golden)   # the steps that may follow Ends


def back() -> Command:
    return Command("back")


def minimize() -> Command:
    return Command("minimize")


def restore() -> Command:
    """The return from minimize."""
    return Command("restore")


def home(app: int, targets: tuple[str, ...] = ("headless-one", "ios")) -> list:
    """The app goes Home, and has stopped; targets: of the row's."""
    waits = {"headless-one": wait("- onStop - yay!"), "ios": wait("nav: container dismissed home", "- onStop - yay!")}
    return [on(app, minimize()), *(only(t, waits[t]) for t in targets)]


def close() -> Command:
    """The user closes the app, on ios with the Close of its question when that is open: headless-one, ios."""
    return Command("close")


def go_on_waiting() -> Command:
    """The user gives an app that hangs more time; on ios the Wait of its open question: headless-one, ios."""
    return Command("wait")


def window(code: str) -> Only:
    """On ios, Dine's window of that code opens. Its app's lines go on meanwhile: right after what opens it."""
    return only("ios", wait(f"^window: open {code} "))


def tap_window(button: int = 0) -> Command:
    """A finger on that button of Dine's open window, 0 its Close: ios."""
    return Command("tap_window", (button,))


def close_window() -> list:
    """On ios, Close of the open window, a crash's or a question's, with no other one behind it. Until then the window
    takes what a row does on the screen."""
    return [only("ios", tap_window()), only("ios", wait("^window: none open$"))]


def dine_window(event: str, **values) -> Command:
    """An event of Dine's windows with these values (DevControl's `window`), from an app that isn't there: the
    window is Dine's own, its buttons only log. ios."""
    return Command("dine_window", (event, values))


def freeze(seconds: float) -> Command:
    """The whole process stands still for that long, as when a system suspends it: headless-one."""
    return Command("freeze", (seconds,))


def on(app: int, item):
    """A command, poll, dump or end of app `app`: from 1, in the order the row starts them."""
    if isinstance(item, Only):
        return dataclasses.replace(item, item=on(app, item.item))
    if isinstance(item, Poll):
        return dataclasses.replace(item, cmd=on(app, item.cmd))
    if isinstance(item, (Command, Ends)) or isinstance(item, Dump) and item.send:
        return dataclasses.replace(item, app=app)
    raise TypeError(f"on() takes a command, a poll, a dump or ends, not {item!r}")


def start(apk: Apk, activity: str | None = None, title: str | None = None) -> Command:
    """The row's next app, started amid its steps: headless-one, which needs the activity, and ios, while no
    other app is in front."""
    return Command("start", (apk, activity, title))


def away(seconds: float) -> Command:
    """Another app in front of Dine for that long, then Dine again: ios."""
    return Command("away", (seconds,))


def insets(*dp) -> Command:
    return Command("insets", dp)


def size(w, h) -> Command:
    return Command("size", (w, h))


def tap(label: str) -> Command:
    return Command("tap", (label,))


def touch(action: str, pointer: int, x: Value, y: Value = None) -> Command:
    """x, y px in the window, or x a point (`at(...)`) and no y."""
    return Command("touch", (action, pointer, x) if y is None else (action, pointer, x, y))


def key(action: str, code: int, meta: int | None = None, unicode: int | None = None) -> Command:
    return Command("key", tuple(a for a in (action, code, meta, unicode) if a is not None))


def text(op: str, *args: Value) -> Command:
    """The cli host's `text` lines: commit|compose <text>, delete, select, tap <point>, action, ..."""
    return Command("text", (op, *args))


def night(on: bool) -> Command:
    return Command("night", (int(on),))


def answer(label: str) -> Command:
    return Command("answer", (label,))


def fail(*args: Value) -> Command:
    """headless-one: ATL's failure hook, `fail(n, kind)`, `fail("settle")`, `fail("end")` (dine-atl
    src/shared/test_fail.h)."""
    return Command("fail", args)


def activate(label: str) -> Command:
    """The agent's act on the element with that label: a view's tap, an EditText's focus, a dialog
    button's activation."""
    return Command("activate", (label,))


def insert(hint: str, text: str, key: tuple[int, int] | None = None) -> Command:
    """Text into the field with that hint (or "hint: text"); `key` (GDK keyval, keycode) pressed and
    released after it in the same main-loop call."""
    return Command("insert", (hint, text, *(key or ())))


def gdkkey(action: str, keyval: int, keycode: int, state: int = 0) -> Command:
    return Command("gdkkey", (action, keyval, keycode, state))


def state(label: str) -> Command:
    """Replies the toolkit's {"sensitive", "focused"} of the element with that label."""
    return Command("state", (label,))


def settle(ms: int) -> Command:
    return Command("settle", (ms,))


def declined(label: str) -> Command:
    """An activation the element refuses (a disabled button): it passes only refused."""
    return Command("declined", (label,))


def drag(start: Value, end: Value, ms: int) -> Command:
    """A finger from one screen point to another in `ms`: ios."""
    return Command("drag", (start, end, ms))


def finger(x: Value, y: Value = None, ms: int = 60) -> Command:
    """A finger on a screen point for `ms`: a tap, or a hold. x, y points, or x a point and no y. ios."""
    if y is None:
        return Command("drag", (x, x, ms))
    return Command("drag", ((x, y), (x, y), ms))


def pinch(x: float, y: float, start: float, end: float, ms: int = 300) -> Command:
    """Two fingers left and right of a screen point, `start` points apart, then `end`: ios."""
    return Command("pinch", (x, y, start, end, ms))


def press(name: str) -> Command:
    """A hardware key by uidrive's name (return, tab, a, …): ios."""
    return Command("press", (name,))


def appearance(style: str) -> Command:
    """light, dark or system: the key window's interface style, ios."""
    return Command("appearance", (style,))


def screen(timeout: float = 5, **want) -> Poll:
    """The phone's own state: statusBar (it shows), staysOn (no idle timer). ios."""
    return poll(Command("screen"), lambda r: want.items() <= r.items(), timeout, f"the screen isn't {want}")


def keep(name: str, value: Value) -> Keep:
    """Resolves the value now into ctx.kept[name]: a point taken before the screen changes."""
    return Keep(name, value)


def kept(name: str, dx: int = 0, dy: int = 0) -> Callable[[Ctx], tuple]:
    """A kept point, moved by dx, dy."""
    def point(ctx: Ctx) -> tuple:
        x, y = ctx.kept[name]
        return x + dx, y + dy
    return point


def only(targets: str | tuple[str, ...], item) -> Only:
    """A step, an expected line or a class that holds on these targets only."""
    return Only((targets,) if isinstance(targets, str) else tuple(targets), item)


def tag(name: str) -> Tag:
    """A class: the app's log lines with that log tag."""
    return Tag(name)


def replied(**fields) -> Replied:
    """The target's reply to the last command has these fields."""
    return Replied(fields)


def poll(cmd: Command, ok: Callable[[dict], bool], timeout: float, what: str) -> Poll:
    """Sends the query until ok(reply), at most `timeout` s; `what` names the failure."""
    return Poll(cmd, ok, timeout, what)


def _labels(reply: dict) -> list[str]:
    return [label for _, label in reply["labels"]]


def shows(label: str, timeout: float = 30) -> Poll:
    return poll(Command("ls"), lambda r: label in _labels(r), timeout, f"no {label!r} shown")


def gone(label: str, timeout: float = 5) -> Poll:
    return poll(Command("ls"), lambda r: label not in _labels(r), timeout, f"{label!r} still shown")


def _field_reads(reply: dict, hint: str, text: str) -> bool:
    labels = _labels(reply)
    if "values" in reply:   # uidrive: a field's label is its hint, its text the value
        return [v or "" for l, v in zip(labels, reply["values"]) if l == hint] == [text]
    want = [f"{hint}: {text}" if text else hint]   # the gtk agent's "hint: text"
    return [l for l in labels if l == hint or l.startswith(hint + ": ")] == want


def field(hint: str, text: str, timeout: float = 5) -> Poll:
    """The field with that hint reads `text`."""
    return poll(Command("ls"), lambda r: _field_reads(r, hint, text), timeout,
                f"the field {hint!r} doesn't read {text!r}")


def golden(file: str, pattern: str) -> Golden:
    """Each raw line's first match of `pattern`, over the lines read so far, equals the golden file's lines."""
    return Golden(file, pattern)


def dump(golden: str | None = None, check: Callable[[Ctx], str | None] | None = None,
         name: str | None = None) -> Dump:
    """Sends `dump` and reads it: parsed into ctx.tree (and ctx.trees[name]), compared with the golden
    in GOLDENS, checked; a line of the scenario's classes inside it fails."""
    return Dump(True, name, golden, check)


def tree(golden: str | None = None, check: Callable[[Ctx], str | None] | None = None,
         name: str | None = None) -> Dump:
    """`dump` without sending: the next dump, the first layout's under ATL_DUMP_VIEWTREE. Lines of the
    classes inside it are read past, not checked."""
    return Dump(False, name, golden, check)


def expect(*lines: Value) -> Expect:
    """The next lines of the scenario's classes are these, in this order: a string equal, a compiled
    regex matching all of the line."""
    return Expect(lines)


def apart(key: str, *lines: str) -> Apart:
    """The next lines of the scenario's classes are these. Those in which the regex `key` finds the same text come
    in this order; how the groups fall between each other isn't checked."""
    return Apart(key, lines)


def wait(*patterns: str) -> Wait:
    """Reads on, past lines of any kind, until each pattern matched a line, in any order."""
    return Wait(patterns)


def seek(pattern: str) -> Seek:
    """Reads on to a line that matches; a line of the classes that doesn't fails."""
    return Seek(pattern)


def logged(*patterns: str) -> Logged:
    """Each pattern matches a line read so far; `{build}` stands for the build dir."""
    return Logged(patterns)


def absent(*patterns: str) -> Absent:
    """No line read so far matches any of them."""
    return Absent(patterns)


def check(fn: Callable[[Ctx], str | None]) -> Check:
    """fn(ctx) returns the problem, or None."""
    return Check(fn)


def in_order(*patterns: str) -> Check:
    """The first line of each pattern comes after that of the one before it."""
    def look(ctx):
        at = -1
        for pattern in patterns:
            found = next((i for i, line in enumerate(ctx.lines) if re.search(pattern, line)), None)
            if found is None or found < at:
                return f"{pattern} {'is missing' if found is None else 'came too early'}"
            at = found
        return None
    return check(look)


def ends(status: int | None) -> Ends:
    """ATL ends by itself with this exit status (None: any): read to the end of its output, then wait for it; a line
    of the classes read after the steps fails. No closing barrier; only logged, absent, check and golden
    may follow. As on(n, ends(status)) app n ends with it and the others go on: reads on to its end
    unless that was read already; a line of the classes before it fails."""
    return Ends(status)


def fails(code: str, summary: str, thread: str | None = None, trace: str | None = None, status: int = 10) -> Ends:
    """ends(status) of an app that fails: also reads on to its report, `atl: app failed: <code> <package>: <summary>`.
    Of the lines of FAULTS' kinds the log may then have this one report, the stack trace that `thread` or `trace`
    names, and A04's own line."""
    return Ends(status, failure=Failure(code, summary, thread, trace))


def pause(seconds: float) -> Pause:
    """Reads on for this long; ATL must not end meanwhile."""
    return Pause(seconds)


@dataclass(frozen=True)
class Scenario:
    name: str
    start: Start | tuple[Start, ...]   # several: one app each, in one process
    steps: Sequence
    lines: tuple = ()   # the classes `expect` sees: prefixes, or compiled regexes searched; `viewtree: end` always
    targets: tuple[str, ...] = ("headless",)
    forbid: tuple[str, ...] = ()   # patterns no line may match, its log prefix dropped, besides FAULTS
    allow: tuple[str, ...] = ()    # lines of FAULTS' kinds that this row's checks need, matched with the prefix
    serial: bool = False   # timing-bound: runs alone, after the other rows
    one_process: bool = True   # False: a headless row that doesn't hold on headless-one
    timeout: float | None = None   # s; None: the target's
    beside: tuple[Apk, ...] = ()   # APKs that its app reads, built into its own's directory
    own_process: bool = False   # ios: it shares its Dine with no other row

    @property
    def starts(self) -> tuple[Start, ...]:
        return self.start if isinstance(self.start, tuple) else (self.start,)

    @property
    def apks(self) -> list[Apk]:
        """Its apps' APKs, in the order they start."""
        return [s.apk for s in self.starts] + [s.args[0] for s in self.steps
                                               if isinstance(s, Command) and s.verb == "start"]

    def runs_on(self, target: "Target") -> bool:
        return target.name in self.targets or self.one_process and target.like in self.targets

    def of_class(self, raw: str) -> bool:
        text = strip(raw)
        return text == DUMP_END or any(_is_of(c, raw, text) for c in self.lines)

    def for_target(self, target: "Target") -> "Scenario":
        """The scenario as it runs on the target: its only() items kept or dropped, and, where apps start
        one at a time, each app sent Home before the next one's start."""
        def keep(items):
            return tuple(i.item if isinstance(i, Only) else i
                         for i in items if not isinstance(i, Only) or {target.name, target.like} & {*i.targets})
        steps = [Expect(keep(s.lines)) if isinstance(s, Expect) else s for s in keep(self.steps)]
        first, *later = self.starts
        if later and target.one_at_a_time:
            for i in range(len(later), 0, -1):
                steps[:0] = [Wait(("- onResume - yay!",)), on(i, minimize()),
                             Wait(("nav: container dismissed home", "- onStop - yay!")),
                             start(later[i - 1].apk, later[i - 1].activity)]
            return dataclasses.replace(self, start=first, steps=steps, lines=keep(self.lines))
        return dataclasses.replace(self, steps=steps, lines=keep(self.lines))


FAILS = ("throw", "stop")   # what a sweep's failing call does (dine-atl src/shared/test_fail.h)


def _status_of_run(ctx: Ctx) -> int:
    return 10 if ctx.matches("^atl: app failed: ") else 0


@dataclass(frozen=True)
class Sweep:
    """A row of many runs, a process each: a run that counts the methods C calls on the path, then one per call
    in which that one fails."""
    name: str
    start: Start
    kind: str   # of FAILS
    before: Sequence | None   # the steps to where the path begins; None: it is the app's start
    path: Sequence
    at_least: int   # calls the counting run has to find
    targets: tuple[str, ...] = ("headless-one",)
    beside: tuple[Apk, ...] = ()

    @property
    def apks(self) -> list[Apk]:
        return [self.start.apk]

    def runs_on(self, target: "Target") -> bool:
        return target.name in self.targets

    def run(self, n: int) -> Scenario:
        """n 0: the counting run."""
        start, armed = self.start, [fail("settle"), fail(n, self.kind)]
        if self.before is None:
            start, armed = dataclasses.replace(start, env={**start.env, "ATL_FAIL": f"{n} {self.kind}"}), []
        steps = [*(self.before or ()), *armed]
        for i, step in enumerate(self.path):
            steps += [fail("settle"), step] if i else [step]
        return Scenario(self.name, start, [*steps, fail("end"), Ends(_status_of_run)], targets=self.targets,
                        allow=(r"^\tat ", "^FATAL EXCEPTION: ", "^atl: app failed: A01 ") if n and self.kind == "throw" else ())


@dataclass(frozen=True)
class FailRun:
    """What a run of a sweep printed."""
    calls: int
    members: tuple[str, ...]   # the counting run's calls, in order
    hit: str | None            # the call that failed
    stopping: bool
    reports: int               # of an app that failed
    ended: str                 # what became of the failure: reported, cleared, stopped, or left to Java


_FAILED = re.compile(r"^atl: fail: (\d+) calls, (?:not hit|hit (\S+?))(, stopping)?$")


def fail_run(lines: list[str]) -> FailRun | None:
    """None: ATL ended before it printed its count."""
    found = [m for m in map(_FAILED.match, lines) if m]
    if not found:
        return None
    members = tuple(m[1] for m in (re.match(r"^atl: fail: call \d+ (\S+)$", line) for line in lines) if m)
    reports = sum(line.startswith("atl: app failed: ") for line in lines)
    ended = ("reported" if reports else
             "cleared" if "atl: app exception cleared:" in lines else "stopped" if found[-1][3] else "left to Java")
    return FailRun(int(found[-1][1]), members, found[-1][2], bool(found[-1][3]), reports, ended)


def fail_run_problem(sweep: Sweep, member: str, run: FailRun | None) -> str | None:
    """member: the call the counting run made where this run's failed."""
    if not run:
        return "no count: ATL ended early"
    if run.hit != member:
        return f"{run.hit or 'no call'} failed, not {member}"
    if sweep.kind == "stop" and not run.stopping:
        return "the thread didn't stop"
    if sweep.kind == "stop" and run.reports:
        return f"{run.reports} reports of an app that had ended"
    if sweep.kind == "throw" and run.reports != run.stopping:   # the thread stops with one report, or goes on with none
        return f"{run.reports} reports, the thread {'stopped' if run.stopping else 'goes on'}"
    return None


def _is_of(c, raw: str, text: str) -> bool:
    if isinstance(c, Tag):
        m = LOG_TAG.match(raw)
        return bool(m) and m[1] == c.name
    return text.startswith(c) if isinstance(c, str) else bool(c.search(text))


def _onlys(sc: Scenario):
    for item in (*sc.steps, *sc.lines, *(i for s in sc.steps if isinstance(s, Expect) for i in s.lines)):
        if isinstance(item, Only):
            yield item


def ends_by_itself(sc: Scenario) -> bool:
    return any(isinstance(s, Ends) and s.app is None for s in sc.steps)


@dataclass(frozen=True)
class Target:
    name: str
    expectations: str
    verbs: frozenset[str]
    jobs: int | None = None   # rows at once; None: one per CPU
    options: frozenset[str] = frozenset()   # the START_OPTIONS it takes
    timeout: float | None = None   # s a row may take; None: TIMEOUT
    line_timeout: float | None = None   # None: LINE_TIMEOUT
    faults: tuple[str, ...] = ()   # lines of FAULTS' kind on this target
    several: bool = False   # it runs several apps in one process
    one_at_a_time: bool = False   # an app starts only while no other is in front
    like: str | None = None   # that target's rows and only() items hold here too


START_OPTIONS = ("dpi", "back", "vm_args", "jit", "wrap")   # Start fields a target may not take
NO_APP = frozenset({"start", "away", "appearance", "freeze", "tap_window", "dine_window", "screen"})   # verbs about the process, Dine or the phone, not one app
HEADLESS = Target("headless", "linux-x86_64-headless",
                  frozenset({"back", "minimize", "restore", "insets", "size", "tap", "touch", "key", "text", "night",
                             "answer", "dump"}), options=frozenset(START_OPTIONS))
# the same host built for several apps in one process
HEADLESS_ONE = dataclasses.replace(HEADLESS, name="headless-one", expectations="linux-x86_64-headless-one",
                                   options=HEADLESS.options - {"jit"}, verbs=HEADLESS.verbs | {"fail", "close", "wait", "freeze", "start"},
                                   several=True, like="headless")
# one at a time: the rows' windows share a display, and a new window takes its focus
GTK = Target("gtk", "linux-x86_64-gtk",
             frozenset({"back", "touch", "activate", "insert", "gdkkey", "state", "settle", "ls", "dump"}), jobs=1,
             options=frozenset({"vm_args", "jit", "wrap"}))
# Dine on the phone: its start's failures and Java's fatal lines, beside FAULTS
IOS_FAULTS = (r"atl: no VM: ", r"atl: this process", r"atl: can't attach the app's thread",
              r"isn't in the bundle", r"atl app main returned (?!0\b)",
              r"atl: app exception cleared", r"nav: surface \d+x\d+ size constraints (?!2\b)",
              r"the navigation stack will not be updated", r"atl: no key window")
# one phone, one Dine at a time, which rows share (appui.py's run_phone)
IOS = Target("ios", "ios-arm64-uikit",
             frozenset({"back", "minimize", "restore", "close", "wait", "start", "away", "activate", "declined", "insert", "tap", "tap_window",
                        "dine_window", "drag", "pinch", "press",
                        "appearance", "screen", "ls", "dump"}), jobs=1, timeout=120, line_timeout=60, faults=IOS_FAULTS,
             several=True, one_at_a_time=True)
TARGETS = {t.name: t for t in (HEADLESS, HEADLESS_ONE, GTK, IOS)}


class Session(Protocol):
    """One row's running app on a target, as `play` drives it."""
    stream: "Stream"

    def send(self, cmd: Command) -> dict | None: ...   # the target's reply, if it gives one

    def centre(self, at: At, ctx: Ctx) -> tuple[int, int]: ...

    def ended(self, app: int) -> str: ...   # the line of that app's end, its status in group 1

    def wait(self, timeout: float) -> int | None: ...

    def reports(self) -> list[str]: ...   # the texts of the prefix's failure reports, the oldest first; headless and ios


def unsupported(sc: Scenario, target: Target) -> str | None:
    """Why the scenario can't load on the target, or None."""
    listed = {*sc.targets, *(name for name, t in TARGETS.items() if sc.runs_on(t))}
    for item in _onlys(sc):
        if missing := next((t for t in item.targets if t not in listed), None):
            return f"only() names target {missing}, which the scenario doesn't list"
    if len(sc.starts) > 1 and not target.several:
        return f"several apps aren't on target {target.name}"
    for option in START_OPTIONS:
        if getattr(sc.starts[0], option) and option not in target.options:
            return f"Start({option}=…) isn't on target {target.name}"
    for option in ("env", *START_OPTIONS):
        if any(getattr(s, option) for s in sc.starts[1:]):
            return f"Start({option}=…) is the process's: only the first Start takes it"
    sc = sc.for_target(target)
    apps = len(sc.apks)
    over: set[int] = set()   # apps that ended
    ended = False
    started = len(sc.starts)
    for step in sc.steps:
        verb = (step.verb if isinstance(step, Command) else step.cmd.verb if isinstance(step, Poll)
                else "dump" if isinstance(step, Dump) and step.send else None)
        if verb and verb not in target.verbs:
            return f"{verb} isn't on target {target.name}"
        app = step.cmd.app if isinstance(step, Poll) else getattr(step, "app", None)
        if app is not None:
            if not target.several:
                return f"on() isn't on target {target.name}"
            if verb in NO_APP:
                return f"{verb} is no one app's: without on()"
            if not 1 <= app <= apps:
                return f"on({app}, …): the scenario starts {apps} app{'s' if apps > 1 else ''}"
            if verb and target.one_at_a_time and sc.apks[app - 1] in sc.apks[app:started]:
                return f"{verb} for app {app}, whose APK has started again: target {target.name} takes an app by its APK"
        if verb == "start":
            started += 1
        if (verb and verb not in NO_APP or isinstance(step, Ends) and app) and (app or 1) in over:
            return f"{verb or 'ends'} for app {app or 1}, which has ended"
        if ended and not isinstance(step, CHECKS):
            return (f"{verb or type(step).__name__.lower()} after ends: only logged, absent, check and golden may "
                    f"follow it")
        if isinstance(step, Ends):
            if app:
                over.add(app)
            else:
                ended = True
    if not ended and len(over) == apps:
        return "every app ends: ends(status) has to say how the process does"
    if not ended and "dump" not in target.verbs:
        return f"the closing dump isn't on target {target.name}"
    return None


class Failed(Exception):
    pass


class TimedOut(Exception):
    pass


def strip(line: str) -> str:
    return LOG_PREFIX.sub("", line, count=1)


def endings(sc: Scenario) -> list[tuple[str, Ends]]:
    """The ends its steps wait for, each with the package that ends."""
    apks = sc.apks
    return [(apks[(step.app or 1) - 1].reported_for(step.failure), step) for step in sc.steps
            if isinstance(step, Ends) and (step.app or len(apks) == 1)]


_REPORT = re.compile(r"^atl: app failed: (\S+) (\S+): (.*)$")
_FATAL = re.compile(r"^FATAL EXCEPTION: (.*)$")
_THROWN = re.compile(r"^(?:[\w$]+\.)+[\w$]*(?:Exception|Error|Death)[\w$]*(?::|$)")   # a trace's first line
_RETURNED = re.compile(r"^atl app main returned (-?\d+)$")   # Dine's line of an app's end


class _Expected:
    """What the expected ends print of FAULTS' kinds, each line once, as the log's lines come."""

    def __init__(self, ends: Sequence[tuple[str, Ends]]):
        self._failures = [(package, step.failure) for package, step in ends if step.failure]
        self._reports, self._traces = list(self._failures), [f for f in self._failures if f[1].thread or f[1].trace]
        self._jni = sum(failure.code == "A04" for _, failure in self._failures)
        self._returns = [step.status for _, step in ends if step.status is None or isinstance(step.status, int)]
        self._open: tuple[str, Failure] | None = None   # its trace may go on
        self._framed = False   # a frame of it came
        self._late: list[tuple[str, Failure]] = []   # reported without their trace

    def _opens(self, fits: Callable[[Failure], Any]) -> bool:
        self._open = next((f for f in self._traces if fits(f[1])), None)
        if self._open:
            self._traces.remove(self._open)
            self._framed = False
        return bool(self._open)

    def takes(self, line: str) -> bool:
        if m := _REPORT.match(line):
            hit = next((f for f in self._reports if (f[1].code, f[0]) == (m[1], m[2]) and re.fullmatch(f[1].summary, m[3])), None)
            if hit:
                self._reports.remove(hit)
                self._late += [f for f in self._traces if f is hit]
                self._traces = [f for f in self._traces if f is not hit]
                if hit is self._open:
                    self._open = None
            return bool(hit)
        if m := _FATAL.match(line):
            return self._opens(lambda f: f.thread and re.fullmatch(f.thread, m[1]))
        if any(f.trace and re.search(f.trace, line) for _, f in self._traces):
            return self._opens(lambda f: f.trace and re.search(f.trace, line))
        if "JNI DETECTED ERROR" in line and self._jni:
            self._jni -= 1
            return True
        if m := _RETURNED.match(line):
            for status in (int(m[1]), None):
                if status in self._returns:
                    self._returns.remove(status)
                    return True
        if self._open and self._framed and _THROWN.match(line):   # another trace
            self._open = None
        if self._open and line.startswith("\tat "):
            self._framed = True
        return bool(self._open) and (line.startswith("\tat ") or self._open[1].code == "A09" and "UnsatisfiedLinkError" in line)

    def missing(self) -> str | None:
        if self._reports:
            package, failure = self._reports[0]
            return f"no report {failure.code} of {package}"
        if self._late:
            package, failure = self._late[0]
            return f"no line {failure.trace!r} of {package}" if failure.trace else f"no FATAL EXCEPTION: {failure.thread} of {package}"
        return None


def faults(lines: list[str], forbid: Sequence[str] = (), allow: Sequence[str] = (),
           extra: Sequence[str] = (), ends: Sequence[tuple[str, Ends]] = ()) -> str | None:
    """The first line of FAULTS' or `extra`'s kinds that neither the expected `ends` (endings()) print nor an
    `allow` pattern covers, or that a `forbid` one matches behind its log prefix; else what an expected failure didn't print."""
    expected = _Expected(ends)
    for line in lines:
        if any(re.search(p, strip(line)) for p in forbid):
            return line
        taken = expected.takes(line)
        if (FAULTS.search(line) or any(re.search(p, line) for p in extra)) and not (
                taken or any(re.search(p, line) for p in allow)):
            return line
    return expected.missing()


class Stream:
    """Raw output lines as they come; a reader thread feeds it and closes it at EOF."""

    def __init__(self):
        self._lines: queue.SimpleQueue = queue.SimpleQueue()
        self._consumed: list[str] = []
        self._times: list[float] = []
        self.ended = False
        self.last: str | None = None   # the raw line `next` returned last

    @classmethod
    def of(cls, lines, close: bool = True) -> "Stream":
        s = cls()
        for line in lines:
            s.feed(line)
        if close:
            s.close()
        return s

    def feed(self, line: str, t: float | None = None) -> None:
        self._lines.put((line, time.monotonic() if t is None else t))

    def close(self) -> None:
        self._lines.put(None)

    def next(self, timeout: float) -> str | None:
        """None: no line in `timeout`, or the stream ended (`ended`)."""
        try:
            item = self._lines.get(timeout=max(timeout, 0))
        except queue.Empty:
            return None
        if item is None:
            self._lines.put(None)
            self.ended = True
            return None
        self._consumed.append(item[0])
        self._times.append(item[1])
        self.last = item[0]
        return item[0]

    def consumed(self) -> list[str]:
        return list(self._consumed)

    def times(self) -> list[float]:
        """When each consumed line came, time.monotonic()."""
        return list(self._times)


def play(sc: Scenario, session: Session, goldens: Path, build: Path, deadline: float, update_goldens: bool,
         line_timeout: float | None = None) -> None:
    """Runs the steps, then, unless the scenario ends by itself, the closing barrier: a dump of each app that
    goes on, whose end must be the next line of the classes. Raises Failed or TimedOut."""
    stream = session.stream
    ctx = Ctx(stream, session)
    quiet = LINE_TIMEOUT if line_timeout is None else line_timeout
    row_s = round(deadline - time.monotonic())
    several = len(sc.apks) > 1
    reports: dict[str, int] = {}   # how many of a package's were read: each of its runs may have one

    def take(wait_s: float) -> str | None:
        """The next line, or None: none came in wait_s, the stream ended, or the deadline passed."""
        remaining = deadline - time.monotonic()
        # not read once the time is up: a stream that never runs dry would never return None
        line = stream.next(min(wait_s, remaining)) if remaining > 0 else None
        if line is None:
            return None
        text = strip(line)
        if text.startswith("commands: "):   # the cli host's answer to a line it didn't take
            raise Failed(text)
        return text

    def read(want: str) -> str:
        text = take(quiet)
        if text is None:
            if time.monotonic() >= deadline:
                raise TimedOut(f"no {want} in {row_s} s")
            raise Failed(f"ATL went quiet or exited before {want}")
        return text

    def next_of_class(want: str) -> str:
        while True:
            text = read(want)
            if sc.of_class(stream.last):
                return text

    def amiss(text: str) -> bool:
        """A line of the classes where an end is read; a first layout's dump ends there too."""
        return text != DUMP_END and sc.of_class(stream.last)

    def read_dump(step: Dump) -> None:
        raw, kept = [], []
        while True:
            text = read(f"the end of a view-tree dump{f' for {step.golden}' if step.golden else ''}")
            raw.append(stream.last)
            if text == DUMP_END:
                break
            if text.startswith(DUMP_LINES):
                kept.append(text)
            elif step.send and sc.of_class(stream.last):   # the first layout's comes amid the app's own lines
                raise Failed(f'got "{text}" in a view-tree dump')
        ctx.tree = call(lambda _: Tree.parse(raw), ctx)
        if step.name:
            ctx.trees[step.name] = ctx.tree
        if step.golden:
            got = [t for t in kept if t.startswith("viewtree:")] + [DUMP_END]
            path = goldens / step.golden
            if update_goldens:
                path.write_text("".join(line + "\n" for line in got))
            else:
                want = path.read_text().splitlines()
                if got != want:
                    diff = "\n".join(difflib.unified_diff(want, got, str(path), "got", lineterm=""))
                    raise Failed(f"view tree differs from {path}:\n{diff}")
        if step.check and (problem := call(step.check, ctx)):
            raise Failed(problem)

    def send(cmd: Command) -> None:
        args = []
        for a in cmd.args:
            v = resolve(a, ctx)
            if isinstance(v, tuple):   # a point
                args.extend(v)
            else:
                args.append(v)
        app = cmd.app or (1 if several and cmd.verb not in NO_APP else None)
        ctx.reply = session.send(Command(cmd.verb, tuple(args), app))

    def reported(step: Ends, read: Callable[[str], str] | None) -> None:
        """The app's report: read already or, on ios, where Dine's own lines may come first, still to come."""
        failure = step.failure
        package = sc.apks[(step.app or 1) - 1].reported_for(failure)
        want = f"the report {failure.code} of {package}"
        pattern = rf"^atl: app failed: (\S+) {re.escape(package)}: (.*)$"
        before = reports.get(package, 0)
        reports[package] = before + 1
        if len(hits := ctx.matches(pattern)) > before:
            hit = hits[before]
        elif not read:
            raise Failed(f"no line of {want}")
        else:
            while not (hit := re.search(pattern, got := read(want))):
                if amiss(got):
                    raise Failed(f'got "{got}", want {want}')
        if hit[1] != failure.code or not re.fullmatch(failure.summary, hit[2]):
            raise Failed(f'got "{hit[0]}", want {failure.code} with {failure.summary!r}')

    def app_ends(step: Ends) -> None:
        pattern = session.ended(step.app)
        if not (hits := ctx.matches(pattern)):
            while not (hit := re.search(pattern, got := read(f"the end of app {step.app}"))):
                if amiss(got):
                    raise Failed(f'got "{got}", want the end of app {step.app}')
            hits = [hit]
        if (want := resolve(step.status, ctx)) not in (None, int(hits[0][1])):
            raise Failed(f"app {step.app} ended with status {hits[0][1]}, want {want}")
        if step.failure:
            reported(step, read)

    for step in sc.steps:
        if isinstance(step, Command):
            send(step)
        elif isinstance(step, Expect):
            for item in step.lines:
                want = resolve(item, ctx)
                if isinstance(want, re.Pattern):
                    got = next_of_class(f"a line matching {want.pattern!r}")
                    if not want.fullmatch(got):
                        raise Failed(f'got "{got}", want a line matching {want.pattern!r}')
                else:
                    got = next_of_class(f'"{want}"')
                    if got != want:
                        raise Failed(f'got "{got}", want "{want}"')
        elif isinstance(step, Apart):
            def group(line: str) -> str:
                m = re.search(step.key, line)
                return m[0] if m else line
            left = list(step.lines)
            while left:
                got = next_of_class(f'"{left[0]}"' + (f" (and {len(left) - 1} more)" if len(left) > 1 else ""))
                want = next((line for line in left if group(line) == group(got)), None)
                if got != want:
                    raise Failed(f'got "{got}", want ' + (f'"{want}"' if want else f"one of {left}"))
                left.remove(want)
        elif isinstance(step, Wait):
            left = list(step.patterns)
            while left:
                line = read(f"a line matching {left[0]!r}" + (f" (and {len(left) - 1} more)" if len(left) > 1 else ""))
                left = [p for p in left if not re.search(p, line)]
        elif isinstance(step, Seek):
            while not re.search(step.pattern, got := read(f"a line matching {step.pattern!r}")):
                if sc.of_class(stream.last):
                    raise Failed(f'got "{got}", want a line matching {step.pattern!r}')
        elif isinstance(step, Logged):
            seen = ctx.lines
            for pattern in step.patterns:
                pattern = pattern.replace("{build}", re.escape(str(build)))
                if not any(re.search(pattern, line) for line in seen):
                    raise Failed(f"no line matching {pattern!r}")
        elif isinstance(step, Absent):
            for line in ctx.lines:
                if hit := next((p for p in step.patterns if re.search(p, line)), None):
                    raise Failed(f'"{line}" matches {hit!r}')
        elif isinstance(step, Check):
            if problem := call(step.fn, ctx):
                raise Failed(problem)
        elif isinstance(step, Replied):
            if not isinstance(ctx.reply, dict) or any(ctx.reply.get(k, ...) != v for k, v in step.fields.items()):
                raise Failed(f"the reply is {ctx.reply}, want {step.fields}")
        elif isinstance(step, Poll):
            until = min(time.monotonic() + step.timeout, deadline)
            while True:
                send(step.cmd)
                if call(lambda _: step.ok(ctx.reply), ctx):
                    break
                if time.monotonic() >= until:
                    raise Failed(f"{step.what} within {step.timeout:g} s; the last reply: {ctx.reply}")
                time.sleep(POLL_EVERY)
        elif isinstance(step, Golden):
            pattern = re.compile(step.pattern)
            got = [m[0] for line in stream.consumed() if (m := pattern.search(line))]
            path = goldens / step.file
            if update_goldens:
                path.write_text("".join(line + "\n" for line in got))
            elif got != (want := path.read_text().splitlines()):
                diff = "\n".join(difflib.unified_diff(want, got, str(path), "got", lineterm=""))
                raise Failed(f"{path} differs from the run's lines:\n{diff}")
        elif isinstance(step, Dump):
            if step.send:
                send(Command("dump", app=step.app))
            read_dump(step)
        elif isinstance(step, Keep):
            ctx.kept[step.name] = resolve(step.value, ctx)
        elif isinstance(step, Pause):
            until = time.monotonic() + step.seconds
            while (left := until - time.monotonic()) > 0:
                if take(left) is None:
                    if time.monotonic() >= deadline:
                        raise TimedOut(f"the {step.seconds} s pause ran past the row's {row_s} s")
                    if stream.ended:
                        raise Failed(f"ATL ended during the {step.seconds} s pause")
        elif isinstance(step, Ends) and step.app:
            app_ends(step)
        elif isinstance(step, Ends):
            while True:
                if (text := take(quiet)) is not None:
                    if amiss(text):
                        raise Failed(f'got "{text}" after the last step')
                    continue
                if stream.ended:
                    break
                if time.monotonic() >= deadline:
                    raise TimedOut(f"ATL didn't end in {row_s} s")
                raise Failed(f"ATL went quiet for {quiet:g} s and didn't end")
            rc = session.wait(max(min(quiet, deadline - time.monotonic()), 0))
            if rc is None:
                raise Failed("ATL closed its output but still runs")
            if (want := resolve(step.status, ctx)) not in (None, rc):
                raise Failed(f"exit status {rc}, want {want}")
            if step.failure:
                reported(step, None)
        else:
            raise TypeError(f"not a step: {step!r}")

    if ends_by_itself(sc):
        return
    over = {step.app for step in sc.steps if isinstance(step, Ends)}
    for app in range(1, len(sc.apks) + 1):
        if app in over:
            continue
        send(Command("dump", app=app if several else None))
        got = next_of_class(f'"{DUMP_END}"')
        if got != DUMP_END:
            raise Failed(f'got "{got}" after the last step, want "{DUMP_END}"')
