# SPDX-License-Identifier: MIT
"""End to end over the socket with the fake target: tools/dine dbg … as subprocesses."""

import argparse
import contextlib
import io
import itertools
import os
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from dine import cli

DINE = Path(__file__).resolve().parents[4] / "tools/dine"


class FakeServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # AF_UNIX paths are capped at ~108 bytes: keep the dir short.
        cls.dir = tempfile.mkdtemp(prefix="dinet-", dir="/tmp")
        cls.env = {**os.environ, "DINE_DBG_DIR": cls.dir}
        cls.dbg("start-server", "--target", "fake", "--timeout", "20", check=0)

    @classmethod
    def tearDownClass(cls):
        cls.dbg("stop-server")
        shutil.rmtree(cls.dir, ignore_errors=True)

    @classmethod
    def dbg(cls, *args, check=None):
        r = subprocess.run([str(DINE), "dbg", *args], env=cls.env, capture_output=True, text=True, timeout=60)
        if check is not None and r.returncode != check:
            raise AssertionError(f"dbg {' '.join(args)} → {r.returncode}\n{r.stdout}{r.stderr}")
        return r

    def test_second_server_refused(self):
        self.assertEqual(self.dbg("start-server", "--target", "fake").returncode, 1)

    def test_wait_requires_syslog(self):
        self.dbg("syslog", "stop", check=0)
        r = self.dbg("wait", "--log", "x", "--timeout", "1")
        self.assertEqual(r.returncode, 1)
        self.assertIn("syslog start", r.stdout)

    def test_log_wait_and_timeout(self):
        self.dbg("syslog", "start", check=0)
        self.dbg("fake", "log", "loaded 3 apps", "--delay", "0.3", check=0)
        r = self.dbg("wait", "--log", "loaded apps", "--timeout", "5", check=0)
        self.assertIn("loaded 3 apps", r.stdout)
        start = time.monotonic()
        self.dbg("wait", "--log", "never", "--timeout", "0.5", "--since", "now", check=2)
        self.assertLess(time.monotonic() - start, 5)

    def test_stop_continue_race_and_exit(self):
        self.dbg("syslog", "start", check=0)
        self.dbg("attach", check=0)
        self.dbg("continue", check=0)
        self.dbg("fake", "stop", "HelloView.swift:8", check=0)
        self.dbg("wait", "--at", "HelloView.swift:8", "--timeout", "5", check=0)
        self.dbg("continue", check=0)
        self.dbg("fake", "exit", "3", "--delay", "0.3", check=0)
        self.dbg("wait", "--log", "never", "--timeout", "20", check=3)
        self.dbg("detach", check=1)

    def test_locked_command_timeout_is_interrupted(self):
        start = time.monotonic()
        r = self.dbg("fake", "slow", "30", "--timeout", "1")
        self.assertEqual(r.returncode, 1)
        self.assertIn("timed out after 1s", r.stdout)
        self.assertLess(time.monotonic() - start, 10)
        self.dbg("fake", "slow", "0", check=0)

    def test_interrupt_frees_a_busy_server(self):
        slow = subprocess.Popen([str(DINE), "dbg", "fake", "slow", "30", "--timeout", "40"], env=self.env,
                                stdout=subprocess.PIPE, text=True)
        time.sleep(0.5)
        self.assertIn("busy: `slow`", self.dbg("status", check=0).stdout)
        self.dbg("interrupt", check=0)
        self.assertEqual(slow.wait(10), 1)
        self.dbg("fake", "slow", "0", check=0)

    def test_ui_activate_prints_the_new_screen(self):
        self.dbg("fake", "ui", "hello++|probe", check=0)
        r = self.dbg("ui", "activate", "hello", check=0)
        self.assertEqual(r.stdout.splitlines(), ["activated 'hello++'", "screen: hello++ | probe"])
        self.assertIn("#1 probe", self.dbg("ui", "ls", check=0).stdout)
        self.assertIn("no element matches", self.dbg("ui", "activate", "nope", check=1).stdout)
        self.assertEqual(self.dbg("ui", "action", "Home", check=0).stdout.splitlines()[0], "ran 'Home'")
        self.assertEqual(self.dbg("ui", "appearance", "dark", check=0).stdout.splitlines()[0], "appearance dark")

    def test_status_and_log(self):
        self.assertIn("target fake", self.dbg("status", check=0).stdout)
        self.assertIn("events.jsonl", self.dbg("log", "path", check=0).stdout)


class ShutdownTest(unittest.TestCase):
    def test_stop_server_while_busy(self):
        d = tempfile.mkdtemp(prefix="dinet-", dir="/tmp")
        env = {**os.environ, "DINE_DBG_DIR": d}
        run = lambda *a: subprocess.run([str(DINE), "dbg", *a], env=env, capture_output=True, text=True, timeout=60)
        try:
            self.assertEqual(run("start-server", "--target", "fake").returncode, 0)
            slow = subprocess.Popen([str(DINE), "dbg", "fake", "slow", "30", "--timeout", "40"], env=env,
                                    stdout=subprocess.DEVNULL)
            time.sleep(0.5)
            start = time.monotonic()
            r = run("stop-server")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertLess(time.monotonic() - start, 15)
            self.assertEqual(run("status").returncode, 4)
            slow.wait(10)
        finally:
            shutil.rmtree(d, ignore_errors=True)


def servers(dbg_dir: str) -> list[int]:
    found = []
    for proc in Path("/proc").glob("[0-9]*"):
        try:
            if b"dine.dbg.server" in (proc / "cmdline").read_bytes() and \
                    f"DINE_DBG_DIR={dbg_dir}".encode() in (proc / "environ").read_bytes().split(b"\0"):
                found.append(int(proc.name))
        except OSError:
            pass
    return found


class OneServerTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="dinet-", dir="/tmp")
        self.env = {**os.environ, "DINE_DBG_DIR": self.dir}
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.addCleanup(self.end_servers)

    def end_servers(self):
        self.dbg("stop-server")
        for pid in servers(self.dir):
            os.kill(pid, 15)

    def dbg(self, *args):
        return subprocess.run([str(DINE), "dbg", *args], env=self.env, capture_output=True, text=True, timeout=60)

    def test_two_starts_at_once_leave_one_server(self):
        starts = [subprocess.Popen([str(DINE), "dbg", "start-server", "--target", "fake", "--timeout", "20"], env=self.env,
                                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) for _ in range(2)]
        outs = [p.communicate(timeout=60)[0] for p in starts]
        self.assertEqual(sorted(p.returncode for p in starts), [0, 1], outs)
        self.assertIn("already running", "".join(outs))
        self.assertEqual(len(servers(self.dir)), 1)
        self.assertEqual(self.dbg("status").returncode, 0)

    def test_stop_then_start_at_once(self):
        for _ in range(2):
            self.assertEqual(self.dbg("start-server", "--target", "fake").returncode, 0)
            self.assertEqual(self.dbg("stop-server").returncode, 0)
            self.assertEqual(servers(self.dir), [])


class StopWaitTest(unittest.TestCase):
    def stop(self, pid: int) -> tuple[int, str]:
        out = io.StringIO()
        with mock.patch.object(cli.session, "server_pid", return_value=pid), \
                mock.patch.object(cli.client, "call", return_value={"code": 0, "text": "server stopped"}), \
                mock.patch.object(cli.time, "monotonic", side_effect=itertools.count()), \
                mock.patch.object(cli.time, "sleep"), contextlib.redirect_stdout(out):
            rc = cli._stop_server(argparse.Namespace(kill_app=False, timeout=5, max_lines=60))
        return rc, out.getvalue()

    def test_the_wait_ends_with_the_process_whoever_holds_the_lock(self):
        gone = subprocess.Popen(["true"])
        gone.wait()
        self.assertEqual(self.stop(gone.pid), (0, "server stopped\n"))

    def test_an_exited_server_nobody_reaped_is_gone(self):
        child = subprocess.Popen(["true"])
        self.addCleanup(child.wait)
        os.waitid(os.P_PID, child.pid, os.WEXITED | os.WNOWAIT)
        self.assertEqual(self.stop(child.pid), (0, "server stopped\n"))


class NoServerTest(unittest.TestCase):
    def test_exit_4(self):
        with tempfile.TemporaryDirectory(dir="/tmp") as d:
            r = subprocess.run([str(DINE), "dbg", "status"], env={**os.environ, "DINE_DBG_DIR": d},
                               capture_output=True, text=True, timeout=30)
            self.assertEqual(r.returncode, 4)


if __name__ == "__main__":
    unittest.main()
