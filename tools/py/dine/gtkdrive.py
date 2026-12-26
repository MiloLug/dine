# SPDX-License-Identifier: MIT
"""ATL's gtk build driven through its gtk agent (dine-atl src/backends/ui/gtk/agent.c): the command
line, the env and a client of the agent's socket, for the interpreter suite's gtk target."""

import json
import socket
import time
from pathlib import Path
from typing import Callable

from .dbg import agent
from .dbg.targets.base import CmdError

BINARY = "./android-translation-layer"
# set by the caller's shell, they would change the lines a run reads
UNSET = ("ANDROID_LOG_TAGS", "ATL_DIALOG_ANSWERS")
SOCKET_WAIT = 30   # s: the agent starts once the window is shown

# headless.KEYS' names to a GDK keyval and the US keymap's hardware keycode (evdev + 8)
_EVDEV = {**{str(d): 1 + (d or 10) for d in range(10)},
          **dict(zip("qwertyuiop", range(16, 26))), **dict(zip("asdfghjkl", range(30, 39))),
          **dict(zip("zxcvbnm", range(44, 51)))}
KEYS = {
    **{c: (ord(c), _EVDEV[c] + 8) for c in _EVDEV},
    "backspace": (0xFF08, 22), "down": (0xFF54, 116), "escape": (0xFF1B, 9), "left": (0xFF51, 113),
    "return": (0xFF0D, 36), "right": (0xFF53, 114), "space": (0x20, 65), "tab": (0xFF09, 23), "up": (0xFF52, 111),
}


class AgentError(Exception):
    """The agent's error reply, or why there is no agent to ask."""


def command(apk: Path, activity: str, vm_args: tuple[str, ...] = (), jit: bool = False) -> list[str]:
    """argv, run from the build dir. jit: without `-Xint`."""
    vm_args = vm_args if jit else ("-Xint", *vm_args)
    return [BINARY, str(apk), "-l", activity, *(a for arg in vm_args for a in ("-X", arg))]


def keyring_env(data: Path) -> dict[str, str]:
    """libsecret's file backend in a keyring beside the run's DINE_PREFIX: no Secret Service, and a
    clear, which empties the whole file whatever the package, reaches only this run's keys."""
    return {"SECRET_BACKEND": "file", "SECRET_FILE_TEST_PATH": str(data.parent / "keyring"),
            "SECRET_FILE_TEST_PASSWORD": "dine"}


def speech_env() -> dict[str, str]:
    """libspeechd finds no speech-dispatcher and starts none: a run makes no sound."""
    return {"SPEECHD_ADDRESS": "inet_socket:127.0.0.1:1", "SPEECHD_CMD": "/bin/false"}


def env(base: dict[str, str], data: Path, socket_path: Path, extra: dict[str, str] | None = None) -> dict[str, str]:
    """data: DINE_PREFIX, the run's own app data; the display comes from `base`."""
    e = {k: v for k, v in base.items() if k not in UNSET}
    e.update(ANDROID_PRINTF_LOG="brief", RUN_FROM_BUILDDIR="1", DINE_PREFIX=str(data), ATL_DBG_AGENT=str(socket_path),
             **keyring_env(data), **speech_env(), **(extra or {}))
    return e


def _connect(path: Path):
    def connect(wait: float) -> socket.socket:
        # the agent binds its socket a moment before it listens
        until = time.monotonic() + wait
        while True:
            sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            sock.settimeout(wait)
            try:
                sock.connect(str(path))
            except (ConnectionRefusedError, FileNotFoundError):
                sock.close()
                if time.monotonic() > until:
                    raise
                time.sleep(0.05)
                continue
            sock.setblocking(True)
            return sock
    return connect


class Agent:
    """The agent at `socket_path`; `gone()` says why ATL is no longer there, or None."""

    def __init__(self, socket_path: Path, gone: Callable[[], str | None]):
        self.path, self.gone = socket_path, gone

    def ask(self, line: str, timeout: float = 10) -> dict:
        deadline = time.monotonic() + SOCKET_WAIT
        while not self.path.exists():
            if (why := self.gone()) or time.monotonic() > deadline:
                raise AgentError(why or f"the agent made no socket in {SOCKET_WAIT} s")
            time.sleep(0.05)
        try:
            return agent.request(line, timeout, connect=_connect(self.path))
        except (CmdError, OSError) as e:
            raise AgentError(f"the agent: {e} ({self.gone() or 'ATL runs'})") from None

    def labels(self) -> agent.Labels:
        return agent.labels_of(self.ask("ls"))

    def wait_label(self, label: str, timeout: float = 30) -> agent.Labels:
        deadline = time.monotonic() + timeout
        while True:
            labels = self.labels()
            if any(l == label for _, l in labels):
                return labels
            if time.monotonic() > deadline:
                raise AgentError(f"no {label!r} on screen; there is: {[l for _, l in labels]}")
            time.sleep(0.2)

    def _element(self, label: str) -> str:
        """`N "LABEL"` of the element with that label in a fresh walk."""
        labels = self.wait_label(label)
        try:
            n = agent.pick(labels, label)
        except CmdError as e:
            raise AgentError(str(e)) from None
        return f"{n} {json.dumps(labels[n][1])}"

    def activate(self, label: str) -> dict:
        return self.ask(f"activate {self._element(label)}")

    def at(self, label: str) -> tuple[float, float]:
        r = self.ask(f"at {self._element(label)}")
        return r["x"], r["y"]

    def state(self, label: str) -> dict:
        return self.ask(f"state {self._element(label)}")

    def insert(self, hint: str, text: str, key: tuple[int, int] | None = None) -> dict:
        """Into the field with that hint, which the agent words "hint: text" once it holds text."""
        labels = self.labels()
        n = next((i for i, (_, l) in enumerate(labels) if l == hint or l.startswith(hint + ": ")), None)
        if n is None:
            raise AgentError(f"no field {hint!r} on screen; there is: {[l for _, l in labels]}")
        return self.ask(f"insert {n} {json.dumps([labels[n][1], text, *(key or ())])}")

    def touch(self, what: str, seq: int, x: float, y: float) -> dict:
        return self.ask(f"touch {what} {seq} {x:.2f} {y:.2f}")

    def key(self, what: str, keyval: int, keycode: int, state: int = 0) -> dict:
        return self.ask(f"key {what} {keyval} {keycode} {state}")

    def settle(self, ms: int) -> dict:
        return self.ask(f"settle {ms}", timeout=ms / 1000 + 10)

    def back(self) -> dict:
        """Android's Back: {"result": what it closed ("menu", "dialog", "window", "activity") or None}."""
        self.ask("back")
        r = self.settle(3000)
        if not r["ran"]:
            raise AgentError("the agent's back didn't run within 3 s")
        return {"result": r["result"]}

    def dump(self) -> dict:
        return self.ask("dump")

    def wait_end(self, timeout: float) -> bool:
        """Whether nobody listens on the socket any more within `timeout` s: the agent's process has ended."""
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                _connect(self.path)(0).close()
            except (ConnectionRefusedError, FileNotFoundError):
                return True
            time.sleep(0.1)
        return False
