# SPDX-License-Identifier: MIT
"""The headless target against a stub ATL: a shell script answering the cli host's `-c` lines."""

import json
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from dine import cli, linux
from dine.dbg.logstore import LogStore
from dine.dbg.targets import headless
from dine.dbg.targets.base import CmdError
from dine.paths import DineError

DUMP = ('viewtree: android.widget.FrameLayout 0,0 480x800\\n'
        'I/app (1): amid the dump\\n'
        'viewtree:   android.widget.TextView 10,20 100x40 \\"Label\\"\\n'
        'viewtree:   android.widget.EditText 10,80 100x40 \\"\\"\\n'
        'viewtree:   android.widget.TextView 10,140 100x40 \\"Twice\\"\\n'
        'viewtree:   android.widget.TextView 10,200 100x40 \\"Twice\\" disabled\\n'
        'viewtree:   android.widget.TextView 10,260 100x40 \\"two\\nlines\\"\\n'
        'viewtree: end\\n')


class HeadlessTargetTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.build = self.tmp / "build"
        self.build.mkdir()
        (self.tmp / "session").mkdir()
        self.store = LogStore(self.tmp / "session")
        self.addCleanup(self.store.close)
        patcher = mock.patch.object(headless.paths, "ATL_HEADLESS_BUILD", self.build)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.target = headless.HeadlessTarget(self.store, str(self.tmp / "app.apk"))
        self.target.setup()
        self.addCleanup(self.target.do_kill)

    def stub(self, arms: str = "", start: str = ""):
        """An ATL that logs each line it reads to `got` and answers the fence and `dump`; `arms` are
        more `case` arms, tried first."""
        atl = self.build / "android-translation-layer"
        atl.write_text("#!/bin/sh\n" + start + "\n"
                       "while IFS= read -r l; do\n"
                       "  printf '%s\\n' \"$l\" >> got\n"
                       "  case $l in\n"
                       f"{arms}\n"
                       "    'tap dbg-fence-'*) echo \"tap: no ${l#tap }\" ;;\n"
                       f"    dump) printf \"{DUMP}\" ;;\n"
                       "  esac\n"
                       "done\n")
        atl.chmod(0o755)

    def got(self) -> list[str]:
        f = self.build / "got"
        return [l for l in f.read_text().splitlines() if not l.startswith("tap dbg-fence-")] if f.exists() else []

    def syslog(self) -> list[str]:
        return [e["text"] for e in self.store.select(0) if e["src"] == "syslog"]

    def wait_for(self, kind: str) -> dict:
        deadline = time.monotonic() + 5
        while not (evs := [e for e in self.store.select(0) if e["kind"] == kind]):
            self.assertLess(time.monotonic(), deadline, f"no {kind} event")
            time.sleep(0.02)
        return evs[0]

    def launch(self, arms: str = "", start: str = "") -> None:
        self.stub(arms, start)
        self.target.do_launch()

    def test_output_is_the_log_and_the_exit_an_event(self):
        self.stub(start='echo "I/x (1): hello $*"; echo "$ATL_DBG_ATTACH $ANDROID_PRINTF_LOG" >&2; exit 3')
        self.assertRegex(self.target.do_launch(activity="a/B"), r"^launched app.apk -l a/B pid \d+$")
        exited = self.wait_for("exited")
        self.assertEqual(exited["data"]["status"], 3)
        self.assertRegex(exited["text"], r"^pid \d+ exited with status 3$")
        self.assertEqual(self.syslog(), [f"I/x (1): hello -c {self.tmp / 'app.apk'} -l a/B -X -Xint", "1 brief"])
        self.assertEqual(self.target.state()["state"], "exited")

    def test_kill_logs_the_exit_before_returning(self):
        self.launch(start="echo up")
        self.wait_for("line")
        self.assertTrue(self.target.watching_exit())
        self.assertRegex(self.target.do_kill(), r"^killed pid \d+$")
        self.assertRegex(self.wait_for("exited")["text"], r"killed by SIGTERM$")
        self.assertEqual(self.target.do_kill(), "ATL isn't running")

    def test_ls_lists_every_text_view_and_keeps_the_dump_out_of_the_log(self):
        self.launch()
        self.assertEqual(self.target.do_ui_ls(),
                         "#0 Label\n#1 (empty EditText)\n#2 Twice\n#3 Twice (disabled)\n#4 two\\nlines")
        self.assertEqual(self.syslog(), ["I/app (1): amid the dump"])

    def test_ls_before_the_first_layout_has_no_elements(self):
        self.launch("    dump) echo 'viewtree: end' ;;")
        self.assertEqual(self.target.do_ui_ls(), "(no accessibility elements)")

    def test_a_broken_dump_is_an_error(self):
        self.launch("    dump) printf 'viewtree: a.B 0,0 4x4\\nviewtree:     a.C 0,0 1x1\\nviewtree: end\\n' ;;")
        with self.assertRaisesRegex(CmdError, "dump is broken: a node at depth 2"):
            self.target.do_ui_ls()

    def test_ls_of_views_with_no_text(self):
        # `dbg fresh` waits only while there is no view at all
        self.launch("    dump) printf 'viewtree: android.view.View 0,0 4x4\\nviewtree: end\\n' ;;")
        self.assertEqual(self.target.do_ui_ls(), "(no text views)")

    def test_tap_sends_the_exact_text_and_relays_off_screen(self):
        self.launch("    'tap Label') echo 'tap: off screen Label' ;;")
        with self.assertRaisesRegex(CmdError, "'Label' is off screen"):
            self.target.do_ui_tap("label")
        self.assertEqual(self.got(), ["dump", "tap Label"])

    def test_tap_says_where_it_tapped_and_the_screen_after(self):
        self.launch("    'tap Label') echo 'tap: Label 60,40' ;;")
        self.target.do_ui_ls()
        out = self.target.do_ui_activate("#0")
        self.assertEqual(out, "activated 'Label' at 60,40\nscreen: Label | (empty EditText) | Twice | two\\nlines")
        self.assertIn("tap: Label 60,40", self.syslog())

    def test_a_shared_or_empty_text_is_tapped_by_its_point(self):
        self.launch()
        self.target.do_ui_ls()
        for arg, point in (("#1", "@60,100"), ("#3", "@60,220"), ("#4", "@60,280")):
            with self.assertRaisesRegex(CmdError, point):
                self.target.do_ui_tap(arg)
        self.assertEqual(self.got(), ["dump"])

    def test_a_point_is_a_touch(self):
        self.launch()
        self.assertTrue(self.target.do_ui_tap("@5,6.5").startswith("tapped @5,6.5\nscreen: "))
        self.assertEqual(self.got()[:2], ["touch down 0 5 6.5", "touch up 0 5 6.5"])

    def test_drag_moves_every_16_ms(self):
        self.launch()
        self.target.do_ui_drag("@0,0", "@100,0", ms=64)
        self.assertEqual(self.got()[:6], ["touch down 0 0 0", "touch move 0 25 0", "touch move 0 50 0",
                                          "touch move 0 75 0", "touch move 0 100 0", "touch up 0 100 0"])

    def test_press_sends_the_code_and_its_character(self):
        self.launch()
        self.target.do_ui_press("Return")
        self.assertEqual(self.got()[:2], ["key down 66 0 10", "key up 66 0 10"])
        with self.assertRaisesRegex(CmdError, "usage: .*backspace"):
            self.target.do_ui_press("hyper")

    def test_insert_taps_the_field_and_commits(self):
        self.launch("    'text commit a\\nb') printf '%s\\n' 'edit: \"a\\nb\" 3,3' ;;\n"
                    "    'text commit x') echo 'text: no field' ;;")
        self.target.do_ui_ls()
        self.assertTrue(self.target.do_ui_insert("#1", "a\nb").startswith("inserted 'a\\nb' into '(empty EditText)'\nscreen: "))
        self.assertEqual([l for l in self.got() if l != "dump"], ["text tap 60 100", "text commit a\\nb"])
        with self.assertRaisesRegex(CmdError, "takes no text"):
            self.target.do_ui_insert("@1,2", "x")

    def test_back_says_what_the_host_did(self):
        self.launch("    back) echo 'host: task back app' ;;")
        self.assertTrue(self.target.do_ui_back().startswith("went back; host: task back app\nscreen: "))

    def test_a_late_reply_never_reaches_the_next_request(self):
        self.launch("    slow) sleep 1; echo late ;;\n    fast) echo quick ;;")
        with self.assertRaisesRegex(CmdError, "didn't answer within 0.3s"):
            self.target._send(["slow"], 0.3)
        self.assertEqual(self.target._send(["fast"]).host, ["quick"])
        self.assertEqual(self.syslog(), ["late", "quick"])

    def test_two_threads_get_their_own_replies(self):
        self.launch("    a) sleep 0.3; echo ra ;;\n    b) echo rb ;;")
        got = {}
        threads = [threading.Thread(target=lambda w=w: got.setdefault(w, self.target._send([w]).host)) for w in "ab"]
        for t in threads:
            t.start()
        for t in threads:
            t.join(5)
        self.assertEqual(got, {"a": ["ra"], "b": ["rb"]})

    def test_a_relaunch_while_waiting_gets_none_of_the_request(self):
        self.launch("    slow) sleep 0.5 ;;")
        out = {}

        def send():
            try:
                self.target._send(["slow", 1, "late"], 5)
            except CmdError as e:
                out["e"] = e
        t = threading.Thread(target=send)
        t.start()
        time.sleep(0.2)
        self.target.do_kill()
        self.target.do_launch()
        t.join(10)
        self.assertIn("relaunched", str(out.get("e")))
        self.target._send(["next"])
        self.assertNotIn("late", self.got())

    def test_the_lock_wait_counts_against_the_timeout(self):
        self.launch("    slow) sleep 0.6 ;;\n    slower) sleep 1.5 ;;")
        t = threading.Thread(target=lambda: self.target._send(["slow"], 5))
        t.start()
        time.sleep(0.2)
        start = time.monotonic()
        with self.assertRaisesRegex(CmdError, "didn't answer"):
            self.target._send(["slower"], 1)
        # 0.4 s for the lock, then the rest of the 1 s
        self.assertLess(time.monotonic() - start, 1.2)
        t.join(5)

    def test_a_refusal_of_its_own_line_is_the_requests_error(self):
        self.launch("    bogus) echo 'commands: back, …; not \"bogus\"' >&2 ;;\n"
                    "    other) echo 'commands: back, …; not \"else\"' >&2 ;;")
        with self.assertRaisesRegex(CmdError, 'ATL refused it: commands: back, …; not "bogus"'):
            self.target._send(["bogus"])
        self.assertEqual(self.target._send(["other"]).host, [])

    def test_an_exit_while_waiting_is_an_error_with_the_status(self):
        self.launch("    quit) exit 7 ;;")
        with self.assertRaisesRegex(CmdError, r"ATL exited \(status 7\)"):
            self.target._send(["quit"])
        with self.assertRaisesRegex(CmdError, r"ATL exited \(status 7\): tools/dine dbg fresh"):
            self.target.do_ui_ls()

    def test_a_stop_while_waiting_ends_the_wait(self):
        self.launch("    hang) sleep 30 ;;")
        stops = iter([None])
        with mock.patch.object(self.target, "_stopped_at", side_effect=lambda: next(stops, "main.c:1")):
            self.assertEqual(self.target._send(["hang"], 5).stopped, "main.c:1")
            with self.assertRaisesRegex(CmdError, "stopped at main.c:1"):
                self.target.do_ui_ls()

    def test_ui_find(self):
        self.assertIsNone(self.target.ui_find("Label", 1))
        self.launch()
        self.assertEqual(self.target.ui_find("label", 1), "Label")
        self.assertIsNone(self.target.ui_find("Absent", 1))

    def test_preflight(self):
        with self.assertRaisesRegex(DineError, "no APK"):
            headless.HeadlessTarget.preflight(str(self.tmp / "app.apk"))
        (self.tmp / "app.apk").write_bytes(b"")
        with self.assertRaisesRegex(DineError, "no headless ATL build"):
            headless.HeadlessTarget.preflight(str(self.tmp / "app.apk"))
        (self.build / "meson-info").mkdir()
        (self.build / "meson-info/intro-buildoptions.json").write_text(
            json.dumps([{"name": "test_hooks", "value": False}]))
        with self.assertRaisesRegex(DineError, "test_hooks off, so ATL has no view-tree dump"):
            headless.HeadlessTarget.preflight(str(self.tmp / "app.apk"))
        (self.build / "meson-info/intro-buildoptions.json").write_text(
            json.dumps([{"name": "test_hooks", "value": True}]))
        with mock.patch.object(linux, "require_fresh", side_effect=DineError("is behind its sources")) as fresh:
            with self.assertRaisesRegex(DineError, "behind its sources"):
                headless.HeadlessTarget.preflight(str(self.tmp / "app.apk"))
        fresh.assert_called_once_with(self.build, "tools/dine linux build atl-headless")


class CliTest(unittest.TestCase):
    def test_fresh_refuses_a_build_behind_its_sources(self):
        st = {"app": "app.apk", "target": "headless", "state": {}}
        with mock.patch.object(linux, "require_fresh", side_effect=DineError("is behind its sources")) as fresh, \
                mock.patch.object(cli.client, "call", return_value={"code": 1, "text": "reached the server"}) as call:
            with self.assertRaisesRegex(DineError, "behind its sources"):
                cli._relaunch(st)
        call.assert_not_called()
        self.assertEqual(fresh.call_args.args[1], "tools/dine linux build atl-headless")

    def test_dineui_refuses_a_linux_server(self):
        with mock.patch.object(cli, "on_phone"), \
                mock.patch.object(cli.iosdrive.client, "call", return_value={"target": "headless", "app": "x.apk", "text": ""}), \
                mock.patch.object(cli.dineui, "run") as run:
            with self.assertRaisesRegex(DineError, "runs target headless"):
                cli._test_dineui(mock.Mock(list=False, names=[]))
        run.assert_not_called()
