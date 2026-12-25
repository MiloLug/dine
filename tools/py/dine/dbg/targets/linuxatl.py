# SPDX-License-Identifier: MIT
"""What the Linux targets share: an ATL build the server runs as its child, the run's output as the
log, lldb attached to it locally."""

from __future__ import annotations

import json
import os
import signal
import subprocess
from pathlib import Path

from ...paths import DineError
from .base import CmdError
from .lldbcmds import LldbCommands, lldb_env


class LinuxAtl(LldbCommands):
    """Mixin for a Target. It sets `proc` (the running ATL's Popen, or None) and `host` (None until
    the first attach); per target, `build()` (the build dir) and `rebuild` (the command that builds it)."""

    relaunch = "tools/dine dbg fresh"
    capture = "tools/dine dbg fresh"
    no_process = "ATL isn't running: tools/dine dbg fresh"
    rebuild = "?"

    @classmethod
    def build(cls) -> Path:
        raise NotImplementedError

    @classmethod
    def check_build(cls, app: str, needs_hooks: str) -> None:
        """needs_hooks: what ATL lacks without test_hooks."""
        if not Path(app).is_file():
            raise DineError(f"no APK {app}: --app takes the APK's path")
        build = cls.build()
        info = build / "meson-info/intro-buildoptions.json"
        if not info.exists():
            raise DineError(f"no {cls.name} ATL build in {build}: {cls.rebuild}")
        if not next((o["value"] for o in json.loads(info.read_text()) if o["name"] == "test_hooks"), False):
            raise DineError(f"{build} has test_hooks off, so ATL has no {needs_hooks}: "
                            "reconfigure it with -Dtest_hooks=true")
        from ... import linux   # not at the top: the server imports this module, and linux.py is the client's
        linux.require_fresh(build, cls.rebuild)

    @classmethod
    def server_env(cls) -> dict[str, str]:
        # lldb only for attach: a server without it still runs the UI
        try:
            return lldb_env()
        except DineError:
            return {}

    def shutdown(self, kill_app: bool) -> str:
        out = []
        if self.host is not None:
            if self.host.wedged:
                out.append(f"lldb is stuck ({self.host.wedged})")
            elif self.host.state in ("running", "stopped"):
                try:
                    out.append(self.host.kill())
                except CmdError as e:
                    out.append(str(e))   # do_kill's signals end it
            self.host.close()
        out.append(self.do_kill())
        return "\n".join(out)

    def _running(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    def state(self) -> dict:
        if self.host is not None and self.host.state in ("running", "stopped"):
            return self._lldb_state()
        if self.proc is None:
            return {"attached": False, "state": "none"}
        return {"attached": False, "state": "running" if self._running() else "exited", "pid": self.proc.pid}

    def syslog_running(self) -> bool:
        return self.proc is not None

    def watching_exit(self) -> bool:
        return self._running()

    @staticmethod
    def _end(proc: subprocess.Popen) -> None:
        """Ends ATL's process group (it runs in a session of its own)."""
        for sig in (signal.SIGTERM, signal.SIGKILL):
            try:
                os.killpg(proc.pid, sig)
                proc.wait(timeout=5)
                return
            except ProcessLookupError:
                return
            except subprocess.TimeoutExpired:
                pass

    def _exit_text(self) -> str:
        status = self.proc.wait(5)
        return f"killed by {signal.Signals(-status).name}" if status < 0 else f"status {status}"

    def _main_thread(self, process):
        pid = process.GetProcessID()
        return next((t for t in process if t.GetThreadID() == pid), process.GetThreadAtIndex(0))

    def do_attach(self, pid=None, timeout=60):
        if not self._running():
            raise CmdError(self.no_process)
        if pid not in (None, self.proc.pid):
            raise CmdError(f"the {self.name} target debugs the ATL it runs, pid {self.proc.pid}")
        if self.host is None:
            try:
                from ..lldbhost import LldbHost
            except ImportError as e:
                raise CmdError(f"no lldb in the server ({e}): build it with $DINE_LLDB --version, then "
                               "tools/dine dbg stop-server; start-server") from None
            self.host = LldbHost(self.store, launch_hint="tools/dine dbg fresh")
            self.host.create_target(self.build() / "android-translation-layer")
        self.host.need("none", "detached", "exited")
        return self.host.attach(self.proc.pid, timeout)
