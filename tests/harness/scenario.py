"""The interpreter suite's scenario format (dine-atl/tests/interpreter/README.md) and the matcher that
plays one scenario against a target's output stream."""

import difflib
import queue
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Protocol, Sequence

from common import ROOT
from dine.viewtree import Tree

HEADLESS_TESTS = ROOT / "dine-atl/tests/headless"   # the test APKs' sources and the goldens
TIMEOUT = 60        # s a row may take
LINE_TIMEOUT = 30   # s of quiet before a wanted line fails
FAULTS = re.compile(r"^\tat |UnsatisfiedLinkError|JNI DETECTED ERROR|Runtime aborting|hacky_uncaught_exception_handler|^dump: busy")
LOG_PREFIX = re.compile(r"^[VDIWEFA]/[^(]*\(\s*\d+\): ")   # ANDROID_PRINTF_LOG=brief
DUMP_END = "viewtree: end"
DUMP_LINES = ("viewtree:", "textcolor: ", "textruns:")


@dataclass(frozen=True)
class Apk:
    name: str
    src: Path | None = None    # built by the runner
    file: Path | None = None   # used as it is


def source(name: str) -> Apk:
    return Apk(name, src=HEADLESS_TESTS / name)


def third_party(file: str) -> Apk:
    return Apk(Path(file).stem, file=ROOT / "third_party/apks" / file)


@dataclass(frozen=True)
class Start:
    apk: Apk
    activity: str
    dpi: int | None = None
    back: bool = False   # -b: minimized before the start
    env: dict[str, str] = field(default_factory=dict)
    vm_args: tuple[str, ...] = ()


class Ctx:
    """What a computed argument, an expected line or a check reads: the lines read so far (log prefix
    dropped), when each came, and the dumps parsed so far."""

    def __init__(self, stream: "Stream"):
        self._stream = stream
        self.tree: Tree | None = None   # the last dump's
        self.trees: dict[str, Tree] = {}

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
        x, y = ctx.tree_named(self.tree).find(self.text, self.cls, self.nth).centre
        return x + self.dx, y + self.dy


def at(text: str | None = None, cls: str | None = None, nth: int | None = None, dx: int = 0, dy: int = 0,
       tree: str | None = None) -> At:
    return At(text, cls, nth, dx, dy, tree)


@dataclass(frozen=True)
class Command:
    verb: str
    args: tuple = ()


@dataclass(frozen=True)
class Expect:
    lines: tuple


@dataclass(frozen=True)
class Wait:
    pattern: str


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


@dataclass(frozen=True)
class Ends:
    status: int


@dataclass(frozen=True)
class Pause:
    seconds: float


CHECKS = (Logged, Absent, Check)   # the steps that may follow Ends


def back() -> Command:
    return Command("back")


def minimize() -> Command:
    return Command("minimize")


def restore() -> Command:
    return Command("restore")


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


def dump(golden: str | None = None, check: Callable[[Ctx], str | None] | None = None,
         name: str | None = None) -> Dump:
    """Sends `dump` and reads it: parsed into ctx.tree (and ctx.trees[name]), compared with the golden
    in HEADLESS_TESTS, checked; a line of the scenario's classes inside it fails."""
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


def wait(pattern: str) -> Wait:
    """Reads on, past lines of any kind, to one that matches."""
    return Wait(pattern)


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


def ends(status: int) -> Ends:
    """ATL ends by itself with this exit status: read to the end of its output, then wait for it. No
    closing barrier; only logged, absent and check may follow."""
    return Ends(status)


def pause(seconds: float) -> Pause:
    """Reads on for this long; ATL must not end meanwhile."""
    return Pause(seconds)


@dataclass(frozen=True)
class Scenario:
    name: str
    start: Start
    steps: Sequence
    lines: tuple = ()   # the classes `expect` sees: prefixes, or compiled regexes searched; `viewtree: end` always
    targets: tuple[str, ...] = ("headless",)
    forbid: tuple[str, ...] = ()   # patterns the whole log must not match, besides FAULTS
    allow: tuple[str, ...] = ()    # lines of FAULTS' kinds that this row's checks need
    serial: bool = False   # timing-bound: runs alone, after the other rows

    def of_class(self, text: str) -> bool:
        return text == DUMP_END or any(text.startswith(c) if isinstance(c, str) else c.search(text)
                                       for c in self.lines)


def ends_by_itself(sc: Scenario) -> bool:
    return any(isinstance(s, Ends) for s in sc.steps)


@dataclass(frozen=True)
class Target:
    name: str
    expectations: str
    verbs: frozenset[str]


HEADLESS = Target("headless", "linux-x86_64-headless",
                  frozenset({"back", "minimize", "restore", "insets", "size", "tap", "touch", "key", "text", "night",
                             "answer", "dump"}))
TARGETS = {t.name: t for t in (HEADLESS,)}


class Session(Protocol):
    """One row's running app on a target, as `play` drives it."""
    stream: "Stream"

    def send(self, cmd: Command) -> None: ...

    def wait(self, timeout: float) -> int | None: ...


def unsupported(sc: Scenario, target: Target) -> str | None:
    """Why the scenario can't load on the target, or None."""
    ended = False
    for step in sc.steps:
        verb = step.verb if isinstance(step, Command) else "dump" if isinstance(step, Dump) and step.send else None
        if verb and verb not in target.verbs:
            return f"{verb} isn't on target {target.name}"
        if ended and not isinstance(step, CHECKS):
            return f"{verb or type(step).__name__.lower()} after ends: only logged, absent and check may follow it"
        ended = ended or isinstance(step, Ends)
    return None


class Failed(Exception):
    pass


class TimedOut(Exception):
    pass


def strip(line: str) -> str:
    return LOG_PREFIX.sub("", line, count=1)


def faults(lines: list[str], forbid: Sequence[str] = (), allow: Sequence[str] = ()) -> str | None:
    """The first line of FAULTS' kinds no `allow` pattern covers, or matching a `forbid` one."""
    for line in lines:
        if any(re.search(p, line) for p in forbid):
            return line
        if FAULTS.search(line) and not any(re.search(p, line) for p in allow):
            return line
    return None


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


def play(sc: Scenario, session: Session, goldens: Path, build: Path, deadline: float, update_goldens: bool) -> None:
    """Runs the steps, then, unless the scenario ends by itself, the closing barrier: a dump, whose end
    must be the next line of the classes. Raises Failed or TimedOut."""
    stream = session.stream
    ctx = Ctx(stream)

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
        text = take(LINE_TIMEOUT)
        if text is None:
            if time.monotonic() >= deadline:
                raise TimedOut(f"no {want} in {TIMEOUT} s")
            raise Failed(f"ATL went quiet or exited before {want}")
        return text

    def next_of_class(want: str) -> str:
        while True:
            text = read(want)
            if sc.of_class(text):
                return text

    def read_dump(step: Dump) -> None:
        raw, kept = [], []
        while True:
            text = read(f"the end of a view-tree dump{f' for {step.golden}' if step.golden else ''}")
            raw.append(stream.last)
            if text == DUMP_END:
                break
            if text.startswith(DUMP_LINES):
                kept.append(text)
            elif step.send and sc.of_class(text):   # the first layout's comes amid the app's own lines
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
        session.send(Command(cmd.verb, tuple(args)))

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
        elif isinstance(step, Wait):
            while not re.search(step.pattern, read(f"a line matching {step.pattern!r}")):
                pass
        elif isinstance(step, Seek):
            while not re.search(step.pattern, got := read(f"a line matching {step.pattern!r}")):
                if sc.of_class(got):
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
        elif isinstance(step, Dump):
            if step.send:
                send(Command("dump"))
            read_dump(step)
        elif isinstance(step, Pause):
            until = time.monotonic() + step.seconds
            while (left := until - time.monotonic()) > 0:
                if take(left) is None:
                    if time.monotonic() >= deadline:
                        raise TimedOut(f"the {step.seconds} s pause ran past the row's {TIMEOUT} s")
                    if stream.ended:
                        raise Failed(f"ATL ended during the {step.seconds} s pause")
        elif isinstance(step, Ends):
            while True:
                if take(LINE_TIMEOUT) is not None:
                    continue
                if stream.ended:
                    break
                if time.monotonic() >= deadline:
                    raise TimedOut(f"ATL didn't end in {TIMEOUT} s")
                raise Failed(f"ATL went quiet for {LINE_TIMEOUT} s and didn't end")
            rc = session.wait(max(min(LINE_TIMEOUT, deadline - time.monotonic()), 0))
            if rc is None:
                raise Failed("ATL closed its output but still runs")
            if rc != step.status:
                raise Failed(f"exit status {rc}, want {step.status}")
        else:
            raise TypeError(f"not a step: {step!r}")

    if ends_by_itself(sc):
        return
    send(Command("dump"))
    got = next_of_class(f'"{DUMP_END}"')
    if got != DUMP_END:
        raise Failed(f'got "{got}" after the last step, want "{DUMP_END}"')
