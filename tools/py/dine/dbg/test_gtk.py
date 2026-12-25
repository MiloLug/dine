# SPDX-License-Identifier: MIT
"""The gtk target's process handling against a stub ATL; the display is the caller's environment."""

import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from dine import cli, linux
from dine.dbg import agent
from dine.dbg.logstore import LogStore
from dine.dbg.targets import gtk, lldbcmds
from dine.dbg.targets.base import CmdError
from dine.paths import DineError


class LldbEnvTest(unittest.TestCase):
    def test_atl_gets_no_lldb_library_dirs_or_python_path(self):
        lldb = lldbcmds._lldb_libs()
        env = {"LD_LIBRARY_PATH": ":".join([*lldb, "/prefix/lib"]), "PYTHONPATH": "/x", "A": "b"}
        self.assertEqual(lldbcmds.without_lldb_env(env), {"LD_LIBRARY_PATH": "/prefix/lib", "A": "b"})
        self.assertEqual(lldbcmds.without_lldb_env({"LD_LIBRARY_PATH": lldb[0]}), {})


class StubDisplay:
    def env(self):
        return dict(os.environ)


class GtkTargetTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.build = self.tmp / "build"
        self.build.mkdir()
        (self.tmp / "session").mkdir()
        self.store = LogStore(self.tmp / "session")
        self.addCleanup(self.store.close)
        patcher = mock.patch.object(gtk.paths, "ATL_GTK_BUILD", self.build)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.target = gtk.GtkTarget(self.store, str(self.tmp / "app.apk"))
        self.target.display = StubDisplay()
        self.addCleanup(self.target.do_kill)

    def stub(self, body: str):
        atl = self.build / "android-translation-layer"
        atl.write_text(f"#!/bin/sh\n{body}\n")
        atl.chmod(0o755)

    def events(self, kind: str) -> list[dict]:
        return [e for e in self.store.select(0) if e["kind"] == kind]

    def wait_for(self, kind: str) -> dict:
        deadline = time.monotonic() + 5
        while not self.events(kind):
            self.assertLess(time.monotonic(), deadline, f"no {kind} event")
            time.sleep(0.02)
        return self.events(kind)[0]

    def test_output_is_the_log_and_the_exit_an_event(self):
        self.stub('echo "I/x (1): hello $1"; echo "$ATL_DBG_AGENT" >&2; exit 3')
        self.assertRegex(self.target.do_launch(), r"^launched app.apk pid \d+$")
        exited = self.wait_for("exited")
        self.assertEqual(exited["data"]["status"], 3)
        self.assertRegex(exited["text"], r"^pid \d+ exited with status 3$")
        lines = [e["text"] for e in self.store.select(0) if e["src"] == "syslog"]
        self.assertEqual(lines, [f"I/x (1): hello {self.tmp / 'app.apk'}", str(self.target.socket)])
        self.assertEqual(self.target.state()["state"], "exited")
        self.assertFalse(self.target.watching_exit())

    def test_activity_goes_to_atl(self):
        self.stub('echo "$2 $3"; sleep 30')
        self.assertIn(" -l a/B pid ", self.target.do_launch(activity="a/B"))
        deadline = time.monotonic() + 5
        while not [e for e in self.store.select(0) if e["src"] == "syslog"]:
            self.assertLess(time.monotonic(), deadline)
            time.sleep(0.02)
        self.assertEqual([e["text"] for e in self.store.select(0) if e["src"] == "syslog"], ["-l a/B"])

    def test_kill_logs_the_exit_before_returning(self):
        # a child of its writes the last line after it exited
        self.stub("trap '(sleep 0.3; echo bye) & exit 1' TERM; echo up; sleep 30 & wait")
        self.target.do_launch()
        self.wait_for("line")
        self.assertEqual(self.target.state()["state"], "running")
        self.assertTrue(self.target.watching_exit())
        self.assertRegex(self.target.do_kill(), r"^killed pid \d+$")
        self.assertEqual([e["text"] for e in self.store.select(0) if e["src"] == "syslog"], ["up", "bye"])
        self.assertRegex(self.events("exited")[0]["text"], r"exited with status 1$")
        self.assertEqual(self.target.do_kill(), "ATL isn't running")

    def test_launch_refuses_a_second_run(self):
        self.stub("sleep 30")
        self.target.do_launch()
        with self.assertRaisesRegex(CmdError, "ATL runs already"):
            self.target.do_launch()

    def test_a_closed_connection_after_the_exit_means_the_agent_went_away(self):
        self.stub("exit 0")
        self.target.do_launch()
        with mock.patch.object(gtk.agent, "request", side_effect=agent.AgentClosed("closed")):
            with self.assertRaises(agent.AgentDown):
                self.target._request("settle 3000", 1)

    def test_a_closed_connection_while_running_stays_an_error(self):
        self.stub("sleep 30")
        self.target.do_launch()
        with mock.patch.object(gtk.agent, "request", side_effect=agent.AgentClosed("closed")):
            with self.assertRaises(agent.AgentClosed):
                self.target._request("ls", 1)

    def back(self, settle: dict) -> str:
        self.target._stopped_at = lambda: None
        self.target._request = lambda line, timeout: settle if line.startswith("settle") else {"ok": True}
        return self.target.do_ui_back()

    def test_back_says_what_it_closed(self):
        reply = {"labels": [[True, "A"]], "settled": True, "ran": True}
        for result, text in (("menu", "the menu closed"), ("dialog", "the dialog closed"),
                             ("window", "the popup window closed"), ("activity", "the activity finished"),
                             (None, "no menu, dialog, window or activity closed")):
            self.assertEqual(self.back({**reply, "result": result}).splitlines()[0], f"went back; {text}")

    def test_back_says_nothing_closed_before_it_ran(self):
        self.assertEqual(self.back({"labels": [], "settled": False, "ran": False, "result": None}),
                         "went back; the app's main thread hasn't run it yet after 3 s (busy?)")
        self.assertEqual(self.back({"stopped": "main.c:1"}), "went back; stopped at main.c:1")

    def drive(self, replies: dict[str, list[dict]] | None = None) -> list[str]:
        """Stubs the agent: each request's verb takes the next reply of its list (the last one again
        when it runs out); returns the lines sent."""
        sent = []
        replies = {"ls": [{"labels": [[True, "go"], [False, "x"]]}], "at": [{"x": 10.5, "y": 20}],
                   "touch": [{"ok": True, "claimed": True}], "key": [{"ok": True, "handled": True}],
                   **(replies or {})}

        def request(line, timeout):
            sent.append(line)
            got = replies[line.split(" ", 1)[0]]
            reply = got.pop(0) if len(got) > 1 else got[0]
            if "error" in reply:
                raise CmdError(reply["error"])
            return reply
        self.target._stopped_at = lambda: None
        self.target._request = request
        return sent

    def test_tap_a_label_touches_its_centre(self):
        sent = self.drive()
        self.assertEqual(self.target.do_ui_tap("go"), "tapped 'go' at 10.5,20\nscreen: go | x")
        self.assertEqual(sent, ["ls", 'at 0 "go"', "touch down 0 10.50 20.00", "touch up 0 10.50 20.00", "ls", "ls"])

    def test_tap_a_point(self):
        sent = self.drive()
        self.assertEqual(self.target.do_ui_tap("@3,4.25").splitlines()[0], "tapped @3,4.25")
        self.assertEqual(sent[:2], ["touch down 0 3.00 4.25", "touch up 0 3.00 4.25"])

    def test_tap_refuses_a_window_and_no_target(self):
        self.drive()
        for args in ((None,), ("go", 1)):
            with self.assertRaisesRegex(CmdError, "^usage: tools/dine dbg ui tap <label|#N|@X,Y>"):
                self.target.do_ui_tap(*args)

    def test_tap_off_screen_points_to_the_app(self):
        sent = self.drive({"at": [{"error": "off screen: its centre is outside a parent's bounds"}]})
        with self.assertRaisesRegex(CmdError, "^'go' is off screen .*the app's own controls.*TOOL-30\\)$"):
            self.target.do_ui_tap("go")
        self.assertFalse([l for l in sent if l.startswith("touch")])

    def test_activate_off_screen_points_to_the_app(self):
        self.drive({"activate": [{"error": "off screen: its centre is outside a parent's bounds"}]})
        with self.assertRaisesRegex(CmdError, "^'go' is off screen .*TOOL-30\\)$"):
            self.target.do_ui_activate("go")
        self.target._ls()
        with self.assertRaisesRegex(CmdError, "^'go' is off screen "):
            self.target.do_ui_activate("#0")

    def test_tap_stopped_by_a_breakpoint_sends_no_up(self):
        sent = self.drive({"touch": [{"stopped": "View.java:1"}]})
        self.assertEqual(self.target.do_ui_tap("@1,2"), "tapped @1,2; stopped at View.java:1")
        self.assertEqual(sent, ["touch down 0 1.00 2.00"])

    def test_settle_waits_for_two_same_walks(self):
        sent = self.drive({"ls": [{"labels": [[True, "a"]]}, {"labels": [[True, "b"]]}, {"labels": [[True, "b"]]}]})
        self.assertEqual(self.target.do_ui_tap("@1,2"), "tapped @1,2\nscreen: b")
        self.assertEqual(sent.count("ls"), 3)

    def test_drag_moves_every_16_ms(self):
        sent = self.drive()
        self.assertEqual(self.target.do_ui_drag("@0,0", "@0,100", ms=64).splitlines()[0],
                         "dragged @0,0 to @0,100 in 64 ms")
        touches = [l for l in sent if l.startswith("touch")]
        self.assertEqual(touches, ["touch down 0 0.00 0.00", "touch move 0 0.00 25.00", "touch move 0 0.00 50.00",
                                   "touch move 0 0.00 75.00", "touch move 0 0.00 100.00", "touch up 0 0.00 100.00"])

    def test_drag_usage(self):
        self.drive()
        for kw in ({"text": None}, {"text": "@1,1", "ms": 0}, {"text": "@1,1", "window": 2}):
            with self.assertRaisesRegex(CmdError, "^usage: tools/dine dbg ui drag"):
                self.target.do_ui_drag("@0,0", **kw)

    def test_press(self):
        sent = self.drive()
        self.assertEqual(self.target.do_ui_press("Tab").splitlines()[0], "pressed Tab")
        self.assertEqual(sent[:2], ["key down 65289 23", "key up 65289 23"])
        with self.assertRaisesRegex(CmdError, "^usage: tools/dine dbg ui press <key>: 0, 1, .*, tab, .*, z$"):
            self.target.do_ui_press("f13")

    def test_preflight(self):
        with self.assertRaisesRegex(DineError, "no APK"):
            gtk.GtkTarget.preflight(str(self.tmp / "app.apk"))
        (self.tmp / "app.apk").write_bytes(b"")
        with self.assertRaisesRegex(DineError, "no gtk ATL build"):
            gtk.GtkTarget.preflight(str(self.tmp / "app.apk"))
        (self.build / "meson-info").mkdir()
        (self.build / "meson-info/intro-buildoptions.json").write_text(
            json.dumps([{"name": "test_hooks", "value": False}]))
        with self.assertRaisesRegex(DineError, "test_hooks off"):
            gtk.GtkTarget.preflight(str(self.tmp / "app.apk"))
        (self.build / "meson-info/intro-buildoptions.json").write_text(
            json.dumps([{"name": "test_hooks", "value": True}]))
        with mock.patch.object(linux, "require_fresh", side_effect=DineError("is behind its sources")):
            with self.assertRaisesRegex(DineError, "behind its sources"):
                gtk.GtkTarget.preflight(str(self.tmp / "app.apk"))

    def test_fresh_refuses_a_build_behind_its_sources(self):
        st = {"app": "app.apk", "target": "gtk", "state": {}}
        with mock.patch.object(linux, "require_fresh", side_effect=DineError("is behind its sources")), \
                mock.patch.object(cli.client, "call", return_value={"code": 1, "text": "reached the server"}) as call:
            with self.assertRaisesRegex(DineError, "behind its sources"):
                cli._relaunch(st)
        call.assert_not_called()
