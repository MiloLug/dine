# SPDX-License-Identifier: MIT
"""ATL's headless build under its cli host's `-c` (dine-atl src/backends/host/cli/main.c), for the
interpreter suite and the dbg target `headless`."""

import signal
import subprocess
import threading
import time
from pathlib import Path
from typing import Callable, Sequence

BINARY = "./android-translation-layer"
# set by the caller's shell, they would change or hide the lines a run reads
UNSET = ("ANDROID_LOG_TAGS", "ATL_DIALOG_ANSWERS", "DISPLAY", "WAYLAND_DISPLAY")

# `dbg ui press` names (uidrive's set) to Android key codes and the character each types
KEYS = {
    **{str(d): (7 + d, ord(str(d))) for d in range(10)},
    **{chr(c): (29 + c - ord("a"), c) for c in range(ord("a"), ord("z") + 1)},
    "backspace": (67, 0), "down": (20, 0), "escape": (111, 0), "left": (21, 0), "return": (66, 10),
    "right": (22, 0), "space": (62, 32), "tab": (61, 9), "up": (19, 0),
}


class Gone(Exception):
    """A line was sent to an ATL that has exited."""


def command(apk: Path, activity: str | None, dpi: int | None = None, back: bool = False,
            vm_args: tuple[str, ...] = (), jit: bool = False, more: Sequence[tuple[Path, str]] = ()) -> list[str]:
    """argv, run from the build dir. back: `-b`, minimized before the start; jit: without `-Xint`; more: the
    APK and activity of each further app, for the one-process build."""
    vm_args = vm_args if jit else ("-Xint", *vm_args)
    return [BINARY, "-c", *(["-d", str(dpi)] if dpi else []), *(["-b"] if back else []), str(apk),
            *(["-l", activity] if activity else []),
            *(a for file, act in more for a in ("-l", act, str(file))), *(a for arg in vm_args for a in ("-X", arg))]


def env(base: dict[str, str], data: Path, extra: dict[str, str] | None = None) -> dict[str, str]:
    """data: DINE_PREFIX, the run's own app data."""
    e = {k: v for k, v in base.items() if k not in UNSET}
    e.update(ANDROID_PRINTF_LOG="brief", RUN_FROM_BUILDDIR="1", DINE_PREFIX=str(data), **(extra or {}))
    return e


def wire(verb: str, args: tuple, app: int | None = None) -> str:
    """The `-c` line for a verb, for app `app` of the one-process build; `text commit|compose` escape what the
    cli host unescapes."""
    if verb == "text" and args and args[0] in ("commit", "compose"):
        args = (args[0], *(str(a).replace("\\", "\\\\").replace("\n", "\\n") for a in args[1:]))
    return " ".join([*([f"@{app}"] if app else []), verb, *map(str, args)])


def decode(raw: bytes) -> str:
    # not "replace": an invalid byte must not equal an expected U+FFFD
    return raw.decode(errors="surrogateescape").rstrip("\n")


def _end(proc: subprocess.Popen) -> None:
    proc.kill()
    proc.wait()


class Atl:
    """One ATL process. stdout and stderr share one pipe: app Log lines go to stderr, the host's to
    stdout, and only one pipe keeps their order. `on_line(text, t)` runs on the reader thread, with
    None at EOF. `spawn`/`end`: the caller's, so its signal cleanup knows the process."""

    def __init__(self, argv: list[str], cwd: Path, env: dict[str, str] | None,
                 on_line: Callable[[str | None, float], None],
                 spawn: Callable[..., subprocess.Popen] | None = None,
                 end: Callable[[subprocess.Popen], None] = _end):
        self._end = end
        self._lock = threading.Lock()
        start = spawn or (lambda cmd, **kw: subprocess.Popen(cmd, start_new_session=True, **kw))
        self.proc = start(argv, cwd=cwd, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT)
        self.pid = self.proc.pid

        def read():
            for raw in iter(self.proc.stdout.readline, b""):
                on_line(decode(raw), time.monotonic())
            on_line(None, time.monotonic())

        self._reader = threading.Thread(target=read, daemon=True)
        self._reader.start()

    def send(self, line: str) -> None:
        with self._lock:
            try:
                self.proc.stdin.write(f"{line}\n".encode(errors="surrogateescape"))
                self.proc.stdin.flush()
            except (BrokenPipeError, ValueError):
                raise Gone(f'ATL exited before "{line}"') from None

    def freeze(self, seconds: float) -> None:
        self.proc.send_signal(signal.SIGSTOP)
        time.sleep(seconds)
        self.proc.send_signal(signal.SIGCONT)

    def poll(self) -> int | None:
        return self.proc.poll()

    def wait(self, timeout: float) -> int | None:
        """The exit status, or None while it still runs after `timeout`."""
        try:
            return self.proc.wait(max(timeout, 0))
        except subprocess.TimeoutExpired:
            return None

    def stop(self) -> int | None:
        """Ends it if it still runs; the status it had ended with by itself, else None."""
        status = self.proc.poll()
        self._end(self.proc)
        self._reader.join(5)
        for pipe in (self.proc.stdin, self.proc.stdout):
            try:
                pipe.close()
            except BrokenPipeError:
                pass
        return status
