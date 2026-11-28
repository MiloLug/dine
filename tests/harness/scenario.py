"""The interpreter suite's scenario format (dine-atl/tests/interpreter/README.md) and the matcher that
plays one scenario against a target's output stream."""

import difflib
import queue
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Sequence

from common import ROOT

HEADLESS_TESTS = ROOT / "dine-atl/tests/headless"   # the test APKs' sources and the goldens
TIMEOUT = 60        # s a row may take
LINE_TIMEOUT = 30   # s of quiet before a wanted line fails
FAULTS = re.compile(r"^\tat |UnsatisfiedLinkError|JNI DETECTED ERROR|Runtime aborting|hacky_uncaught_exception_handler")
LOG_PREFIX = re.compile(r"^[VDIWEFA]/[^(]*\(\s*\d+\): ")   # ANDROID_PRINTF_LOG=brief
DUMP_END = "viewtree: end"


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


@dataclass(frozen=True)
class Command:
    verb: str
    args: tuple = ()


@dataclass(frozen=True)
class Expect:
    lines: tuple[str, ...]


@dataclass(frozen=True)
class Wait:
    pattern: str


@dataclass(frozen=True)
class Logged:
    patterns: tuple[str, ...]


@dataclass(frozen=True)
class Golden:
    file: str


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


def tap(text: str) -> Command:
    return Command("tap", (text,))


def touch(action: str, pointer: int, x, y) -> Command:
    return Command("touch", (action, pointer, x, y))


def expect(*lines: str) -> Expect:
    """The next lines of the scenario's classes are exactly these, in this order."""
    return Expect(lines)


def wait(pattern: str) -> Wait:
    """Reads on, past lines of any kind, to one that matches."""
    return Wait(pattern)


def logged(*patterns: str) -> Logged:
    """Each pattern matches a line read so far; `{build}` stands for the build dir."""
    return Logged(patterns)


def golden(file: str) -> Golden:
    """The next view-tree dump equals the golden in HEADLESS_TESTS."""
    return Golden(file)


@dataclass(frozen=True)
class Scenario:
    name: str
    start: Start
    steps: Sequence
    lines: tuple[str, ...] = ()   # prefixes of the lines `expect` sees, besides the dump's end
    targets: tuple[str, ...] = ("headless",)


@dataclass(frozen=True)
class Target:
    name: str
    expectations: str
    verbs: frozenset[str]
    wire: Callable[[Command], str]


def _headless_wire(cmd: Command) -> str:
    # the cli host's words for them
    verb = {"minimize": "home", "restore": "front"}.get(cmd.verb, cmd.verb)
    return " ".join([verb, *map(str, cmd.args)])


HEADLESS = Target("headless", "linux-x86_64-headless",
                  frozenset({"back", "minimize", "restore", "insets", "size", "tap", "touch"}), _headless_wire)
TARGETS = {t.name: t for t in (HEADLESS,)}


def unsupported(sc: Scenario, target: Target) -> str | None:
    for step in sc.steps:
        if isinstance(step, Command) and step.verb not in target.verbs:
            return f"{step.verb} isn't on target {target.name}"
    return None


class Failed(Exception):
    pass


class TimedOut(Exception):
    pass


def decode(raw: bytes) -> str:
    # not "replace": an invalid byte must not equal an expected U+FFFD
    return raw.decode(errors="surrogateescape").rstrip("\n")


def strip(line: str) -> str:
    return LOG_PREFIX.sub("", line, count=1)


def faults(lines: list[str]) -> str | None:
    return next((line for line in lines if FAULTS.search(line)), None)


class Stream:
    """Raw output lines as they come; a reader thread feeds it and closes it at EOF."""

    def __init__(self):
        self._lines: queue.SimpleQueue = queue.SimpleQueue()
        self._consumed: list[str] = []

    @classmethod
    def of(cls, lines) -> "Stream":
        s = cls()
        for line in lines:
            s.feed(line)
        s.close()
        return s

    def feed(self, line: str) -> None:
        self._lines.put(line)

    def close(self) -> None:
        self._lines.put(None)

    def next(self, timeout: float) -> str | None:
        """None: no line in `timeout`, or the stream ended."""
        try:
            line = self._lines.get(timeout=max(timeout, 0))
        except queue.Empty:
            return None
        if line is None:
            self._lines.put(None)
            return None
        self._consumed.append(line)
        return line

    def consumed(self) -> list[str]:
        return list(self._consumed)


def play(sc: Scenario, target: Target, stream: Stream, send: Callable[[str], None], goldens: Path, build: Path,
         deadline: float, update_goldens: bool) -> None:
    """Runs the steps, then the closing barrier: a dump, whose end must be the next line of the classes.
    Raises Failed or TimedOut."""

    def read(want: str) -> str:
        remaining = deadline - time.monotonic()
        # not read once the time is up: a stream that never runs dry would never return None
        line = stream.next(min(LINE_TIMEOUT, remaining)) if remaining > 0 else None
        if line is None:
            if time.monotonic() >= deadline:
                raise TimedOut(f"no {want} in {TIMEOUT} s")
            raise Failed(f"ATL went quiet or exited before {want}")
        text = strip(line)
        if text.startswith("commands: "):   # the cli host's answer to a line it didn't take
            raise Failed(text)
        return text

    def next_of_class(want: str) -> str:
        while True:
            text = read(want)
            if text == DUMP_END or text.startswith(sc.lines):
                return text

    for step in sc.steps:
        if isinstance(step, Command):
            send(target.wire(step))
        elif isinstance(step, Expect):
            for want in step.lines:
                got = next_of_class(f'"{want}"')
                if got != want:
                    raise Failed(f'got "{got}", want "{want}"')
        elif isinstance(step, Wait):
            while not re.search(step.pattern, read(f"a line matching {step.pattern!r}")):
                pass
        elif isinstance(step, Logged):
            seen = [strip(line) for line in stream.consumed()]
            for pattern in step.patterns:
                pattern = pattern.replace("{build}", re.escape(str(build)))
                if not any(re.search(pattern, line) for line in seen):
                    raise Failed(f"no line matching {pattern!r}")
        elif isinstance(step, Golden):
            dump = []
            while not dump or dump[-1] != DUMP_END:
                text = read(f"the end of a view-tree dump for {step.file}")
                if text.startswith("viewtree:"):
                    dump.append(text)
            path = goldens / step.file
            if update_goldens:
                path.write_text("".join(line + "\n" for line in dump))
                continue
            want = path.read_text().splitlines()
            if dump != want:
                diff = "\n".join(difflib.unified_diff(want, dump, str(path), "got", lineterm=""))
                raise Failed(f"view tree differs from {path}:\n{diff}")
        else:
            raise TypeError(f"not a step: {step!r}")

    send("dump")
    got = next_of_class(f'"{DUMP_END}"')
    if got != DUMP_END:
        raise Failed(f'got "{got}" after the last step, want "{DUMP_END}"')
