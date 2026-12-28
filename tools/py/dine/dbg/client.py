# SPDX-License-Identifier: MIT
"""Client side of `dine dbg`: talk to the server, and start/stop it."""

import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

from .. import ios, paths
from ..paths import DineError
from . import session
from .targets import TARGETS

NOT_RUNNING = 4
# Slack on top of the command's own deadline: the server's lock wait (5 s) and interrupt (5 s).
MARGIN = 15


class NotRunning(Exception):
    pass


def call(cmd: str, args: dict | None = None, timeout: float = 30, max_lines: int = 60,
         argv: str | None = None) -> dict:
    if session.server_pid() is None:
        raise NotRunning
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.settimeout(timeout + MARGIN)
    try:
        s.connect(str(session.SOCKET))
        s.sendall((json.dumps({"cmd": cmd, "args": args or {}, "timeout": timeout, "max_lines": max_lines,
                               "argv": argv, "code": session.code_fingerprint()}) + "\n").encode())
        buf = b""
        while not buf.endswith(b"\n"):
            chunk = s.recv(65536)
            if not chunk:
                break
            buf += chunk
    except (FileNotFoundError, ConnectionRefusedError):
        raise NotRunning from None
    except socket.timeout:
        return {"code": 1, "text": f"no answer from the server within {timeout + MARGIN:g}s "
                                   "(tools/dine dbg status; its log: tools/dine dbg log path)"}
    finally:
        s.close()
    if not buf:
        return {"code": 1, "text": "server closed the connection without answering"}
    return json.loads(buf)


def note(kind: str, text: str, mark: bool = False) -> None:
    """Log a device action in the running debug session; mark before the action, so waits see its effects."""
    if session.server_pid():
        try:
            call("note", {"kind": kind, "text": text, "mark": mark}, timeout=5)
        except NotRunning:
            pass


def launch(app: str, suspended: bool = False, env: dict[str, str] | None = None) -> int:
    """`ios launch`, noted in the running debug session; refused while the server holds the app under
    lldb, whose process the launch would kill."""
    if session.server_pid():
        st = call("status", timeout=10).get("state") or {}
        if st.get("attached"):
            raise DineError(f"the debug server is attached to pid {st.get('pid')}, which blocks a relaunch: "
                            "tools/dine dbg detach first")
    note("launching", f"launching {app}", mark=True)
    pid = ios.launch(app, suspended, env)
    note("launched", f"launched {app} pid {pid}" + (" (suspended)" if suspended else ""))
    return pid


def start_server(target: str, app: str, timeout: float) -> tuple[int, str]:
    lock = session.lock()
    if lock is None:
        pid = session.server_pid()
        which = f"pid {pid}, session {session.CURRENT.resolve()}" if pid else "it is starting or stopping"
        return 1, f"already running ({which}); one server at a time: tools/dine dbg stop-server first"
    try:
        session.clear()
        return _spawn(target, app, timeout, lock)
    finally:
        os.close(lock)


def _spawn(target: str, app: str, timeout: float, lock: int) -> tuple[int, str]:
    cls = TARGETS[target]
    cls.preflight(app)
    directory = session.new_session_dir()
    env = {**os.environ, **cls.server_env()}
    env["PYTHONPATH"] = os.pathsep.join(filter(None, [str(paths.PY), env.get("PYTHONPATH")]))
    log = open(directory / "server.log", "w")
    proc = subprocess.Popen(
        [sys.executable, "-m", "dine.dbg.server", "--target", target, "--app", app,
         "--session", str(directory), "--lock-fd", str(lock)],
        stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, env=env,
        cwd=paths.ROOT, start_new_session=True, pass_fds=(lock,))
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            return 1, f"server exited with {proc.returncode} during setup:\n{_tail(directory / 'server.log')}"
        if session.server_pid() == proc.pid and session.SOCKET.exists():
            st = call("status", timeout=10)
            return st["code"], st["text"]
        time.sleep(0.2)
    proc.terminate()
    return 1, f"server not ready after {timeout:g}s, terminated:\n{_tail(directory / 'server.log')}"


def _tail(path: Path, n: int = 20) -> str:
    try:
        return "\n".join(path.read_text(errors="replace").splitlines()[-n:])
    except OSError:
        return "(no log)"
