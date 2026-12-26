# SPDX-License-Identifier: MIT
import json
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

import uidrive.client

from dine import iosdrive
from dine.dbg import logstore
from dine.dbg.targets.base import CmdError
from dine.paths import DineError


class MessageTest(unittest.TestCase):
    def test_only_the_subsystems_lines_with_their_category(self):
        self.assertEqual(iosdrive.parse("Notice dev.dine.Dine/output: I/nav (12): nav: A onStop", "dev.dine.Dine"),
                         ("output", "I/nav (12): nav: A onStop"))
        self.assertEqual(iosdrive.parse("Default dev.dine.Dine/control: control: listening", "dev.dine.Dine"),
                         ("control", "control: listening"))
        self.assertIsNone(iosdrive.parse("Notice com.apple.UIKit/x: dev.dine.Dine/art: no", "dev.dine.Dine"))
        self.assertIsNone(iosdrive.parse("Notice: plain", "dev.dine.Dine"))

    def test_start_line(self):
        line = iosdrive.start_line("dev/w.apk", None, "w", {"A": "1"})
        self.assertEqual(json.loads(line.removeprefix("start ")),
                         {"apk": "dev/w.apk", "activity": None, "title": "w", "env": {"A": "1"}})


class ControlTest(unittest.TestCase):
    def ask(self, raised):
        with mock.patch.object(uidrive.client, "request", side_effect=raised):
            return iosdrive.control("ping", connect=lambda t: None)

    def test_reports(self):
        found = [{"name": "1-A01-a.txt", "text": "code: A01\n"}, {"name": "2-A02-b.txt", "text": "code: A02\n"}]
        self.assertEqual(iosdrive.reports(lambda line: {"ok": True, "reports": found} if line == "reports" else {}),
                         "== 1-A01-a.txt\ncode: A01\n\n== 2-A02-b.txt\ncode: A02\n")
        self.assertEqual(iosdrive.reports(lambda line: {"ok": True, "reports": []}), "no reports")

    def test_reports_without_a_running_dine(self):
        def down(line):
            raise iosdrive.Down("no answer")
        with self.assertRaisesRegex(iosdrive.DineError, "tools/dine ios launch"):
            iosdrive.reports(down)

    def test_an_error_reply_is_a_command_error(self):
        with self.assertRaisesRegex(CmdError, "no app runs"):
            self.ask(uidrive.client.AgentError("no app runs"))

    def test_no_answer_is_down(self):
        for e in (uidrive.client.AgentDown(), uidrive.client.AgentClosed(), uidrive.client.AgentTimeout()):
            with self.assertRaisesRegex(iosdrive.Down, "`ping`"):
                self.ask(e)


class LaunchTest(unittest.TestCase):
    def phone(self):
        p = iosdrive.Phone.__new__(iosdrive.Phone)
        return p

    def test_a_failed_process_list_aborts_the_run(self):
        with mock.patch.object(iosdrive.ios, "processes", side_effect=DineError("tunneld has no device")):
            for call in (lambda: self.phone().alive(42), lambda: self.phone().end()):
                with self.assertRaisesRegex(iosdrive.Abort, "process list failed: tunneld has no device"):
                    call()

    def test_a_launch_whose_control_answers(self):
        with mock.patch.object(iosdrive.client, "call", return_value={"cursor": 7}), \
                mock.patch.object(iosdrive.client, "launch", return_value=42):
            self.assertEqual(self.phone().launch(lambda line, timeout: {"ok": True}), (42, 7))

    def test_one_more_launch_then_abort(self):
        launches = []

        def launch(app):
            launches.append(app)
            raise DineError("launching Dine failed")
        with mock.patch.object(iosdrive.client, "call", return_value={"cursor": 7}), \
                mock.patch.object(iosdrive.client, "launch", launch):
            with self.assertRaisesRegex(iosdrive.Abort, "two launches failed; the last: launching Dine failed"):
                self.phone().launch(lambda line, timeout: {"ok": True})
        self.assertEqual(len(launches), 2)

    def test_a_control_that_never_answers_relaunches(self):
        pings = []

        def down(line, timeout):
            pings.append(line)
            raise iosdrive.Down("nothing")
        with mock.patch.object(iosdrive.client, "call", return_value={"cursor": 7}), \
                mock.patch.object(iosdrive.client, "launch", side_effect=[41, 42]) as launch, \
                mock.patch.object(iosdrive, "READY_S", 0.3):
            with self.assertRaisesRegex(iosdrive.Abort, "Dine pid 42 launched, but its control didn't answer"):
                self.phone().launch(down)
        self.assertEqual(launch.call_count, 2)


class FollowTest(unittest.TestCase):
    def test_the_events_after_a_seq_as_they_come(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "events.jsonl"
            path.write_text("".join(json.dumps({"seq": i, "text": f"t{i}"}) + "\n" for i in (1, 2)))
            got, done = [], threading.Event()

            def read():
                for ev in logstore.follow(path, 1, done.is_set, every=0.01):
                    got.append(ev["text"])
            t = threading.Thread(target=read)
            t.start()
            with open(path, "a") as f:
                f.write(json.dumps({"seq": 3, "text": "t3"})[:5])   # a line the writer hasn't finished
                f.flush()
                time.sleep(0.1)
                f.write(json.dumps({"seq": 3, "text": "t3"})[5:] + "\n")
            time.sleep(0.1)
            done.set()
            t.join(2)
            self.assertEqual(got, ["t2", "t3"])


def syslog(seq: int, pid: int, text: str) -> str:
    return json.dumps({"seq": seq, "src": "syslog", "text": text, "data": {"pid": pid}}) + "\n"


class FakePhone:
    """Launches pid 7 at seq 0; its capture is `events`."""
    subsystem = "dev.dine.Dine"

    def __init__(self, events: Path, alive: bool = True):
        self.events, self.is_alive, self.launches = events, alive, 0

    def launch(self, control):
        self.launches += 1
        return 7, 0

    def alive(self, pid):
        return self.is_alive


class ReadTest(unittest.TestCase):
    def test_the_pids_lines_with_their_category_until_the_capture_ends(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "events.jsonl"
            path.write_text(syslog(1, 7, "Notice dev.dine.Dine/output: a\nb") + syslog(2, 8, "Notice dev.dine.Dine/art: other pid")
                            + syslog(3, 7, "Notice com.apple.UIKit/x: kit") + syslog(4, 7, "Notice dev.dine.Dine/art: c")
                            + json.dumps({"seq": 5, "src": "event", "kind": "syslog-ended", "text": "syslog ended"}) + "\n")
            got = []
            end = iosdrive.read(path, "dev.dine.Dine", 7, 0, lambda: False, lambda c, t: got.append((c, t)))
        self.assertEqual(got, [("output", "a"), ("output", "b"), (None, "Notice com.apple.UIKit/x: kit"), ("art", "c")])
        self.assertEqual(end, "the debug server's syslog ended")


class RunTest(unittest.TestCase):
    def run_with(self, lines: str, control=lambda line, timeout=10: {"ok": True}, alive=True):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        events = Path(d.name) / "events.jsonl"
        events.write_text(lines)
        phone = FakePhone(events, alive)
        self.enterContext(mock.patch.object(iosdrive.Run, "control", staticmethod(control)))
        run = iosdrive.Run(phone, "art {}", Path(d.name) / "log")
        self.addCleanup(run.close)
        return run, phone

    def test_a_wait_finds_a_line_that_came(self):
        run, _ = self.run_with(syslog(1, 7, "Notice dev.dine.Dine/art: art vm created")
                               + syslog(2, 7, "Notice dev.dine.Dine/output: art main returned"))
        self.assertEqual(run.wait(lambda ls: next((i for i, (c, t) in enumerate(ls) if c == "output"), None), 5), 1)
        self.assertIsNone(run.error)

    def test_an_error_reply_is_kept(self):
        def refuse(line, timeout=10):
            raise CmdError("dev/x.jar isn't in the bundle")
        run, phone = self.run_with("", control=refuse)
        self.assertEqual(run.error, "dev/x.jar isn't in the bundle")
        self.assertEqual(phone.launches, 1)

    def test_no_answer_relaunches_once_then_aborts(self):
        def down(line, timeout=10):
            raise iosdrive.Down("nothing")
        with tempfile.TemporaryDirectory() as d:
            events = Path(d) / "events.jsonl"
            events.write_text("")
            phone = FakePhone(events)
            with mock.patch.object(iosdrive.Run, "control", staticmethod(down)), \
                    self.assertRaisesRegex(iosdrive.Abort, "took no `art` twice"):
                iosdrive.Run(phone, "art {}", Path(d) / "log")
        self.assertEqual(phone.launches, 2)

    def test_a_failed_launch_closes_the_log(self):
        class NoLaunch(FakePhone):
            def launch(self, control):
                raise iosdrive.Abort("two launches failed")
        made = []

        class Kept(iosdrive.Run):   # held here, the log can't close by collection
            def __init__(self, *args):
                made.append(self)
                super().__init__(*args)
        with tempfile.TemporaryDirectory() as d, self.assertRaisesRegex(iosdrive.Abort, "two launches failed"):
            Kept(NoLaunch(Path(d) / "events.jsonl"), "art {}", Path(d) / "log")
        self.assertTrue(made[0]._log.closed)

    def test_a_dead_dine_ends_the_wait(self):
        with mock.patch.object(iosdrive.Run, "ALIVE_EVERY", 0.05):
            run, _ = self.run_with("", alive=False)
            start = time.monotonic()
            self.assertIsNone(run.wait(lambda ls: None, 30))
        self.assertLess(time.monotonic() - start, 5)

    def test_a_dead_dines_last_lines_still_count(self):
        with mock.patch.object(iosdrive.Run, "ALIVE_EVERY", 0.05):
            run, phone = self.run_with("", alive=False)
            late = threading.Timer(0.3, lambda: open(phone.events, "a").write(
                syslog(1, 7, "Notice dev.dine.Dine/output: its last line")))
            late.start()
            self.addCleanup(late.cancel)
            self.assertEqual(run.wait(lambda ls: next((i for i, (c, t) in enumerate(ls) if t == "its last line"), None), 30), 0)

    def test_a_wait_times_out(self):
        run, _ = self.run_with("")
        self.assertIsNone(run.wait(lambda ls: None, 0.2))

    def test_the_captures_end_is_lost(self):
        run, _ = self.run_with(json.dumps({"seq": 1, "src": "event", "kind": "syslog-ended", "text": "syslog ended"}) + "\n")
        self.assertIsNone(run.wait(lambda ls: None, 5))
        self.assertEqual(run.lost, "the debug server's syslog ended")


if __name__ == "__main__":
    unittest.main()
