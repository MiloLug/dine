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
    def test_only_the_subsystems_lines_and_without_the_head(self):
        self.assertEqual(iosdrive.message("Notice dev.dine.Dine/art: I/nav (12): nav: A onStop", "dev.dine.Dine"),
                         "I/nav (12): nav: A onStop")
        self.assertEqual(iosdrive.message("Default dev.dine.Dine/control: control: listening", "dev.dine.Dine"),
                         "control: listening")
        self.assertIsNone(iosdrive.message("Notice com.apple.UIKit/x: dev.dine.Dine/art: no", "dev.dine.Dine"))
        self.assertIsNone(iosdrive.message("Notice: plain", "dev.dine.Dine"))

    def test_start_line(self):
        line = iosdrive.start_line("dev/w.apk", None, "w", {"A": "1"})
        self.assertEqual(json.loads(line.removeprefix("start ")),
                         {"apk": "dev/w.apk", "activity": None, "title": "w", "env": {"A": "1"}})


class ControlTest(unittest.TestCase):
    def ask(self, raised):
        with mock.patch.object(uidrive.client, "request", side_effect=raised):
            return iosdrive.control("ping", connect=lambda t: None)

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


if __name__ == "__main__":
    unittest.main()
