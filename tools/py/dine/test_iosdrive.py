# SPDX-License-Identifier: MIT
import json
import socket
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

import uidrive.client

from dine import iosdrive
from dine.dbg import logstore
from dine.dbg.server import Server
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
        line = iosdrive.start_line("dev/w.apk", None, "w")
        self.assertEqual(json.loads(line.removeprefix("start ")),
                         {"apk": "dev/w.apk", "activity": None, "title": "w"})


class ControlTest(unittest.TestCase):
    def ask(self, raised):
        with mock.patch.object(uidrive.client, "request", side_effect=raised):
            return iosdrive.control("ping", connect=lambda t: None)

    def test_a_slow_connection_leaves_the_reply_its_time(self):
        here, there = socket.socketpair()
        self.addCleanup(there.close)

        def connect(timeout):
            time.sleep(0.25)
            threading.Timer(0.2, there.sendall, (b'{"ok": true}\n',)).start()
            return here
        self.assertEqual(iosdrive.control("ping", 0.3, connect), {"ok": True})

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

    def test_a_reply_that_never_comes(self):
        with self.assertRaisesRegex(iosdrive.NoReply, "didn't answer `ping` within 10 s"):
            self.ask(uidrive.client.AgentTimeout("no reply to `ping` within 10s"))

    def test_a_connection_that_never_opens_is_unsent(self):
        import uidrive.ios
        with mock.patch.object(uidrive.ios, "connect", side_effect=uidrive.client.AgentTimeout("no usbmux connection")):
            with self.assertRaisesRegex(iosdrive.Unsent, "no usbmux connection to Dine's control within 2 s"):
                iosdrive.control("ping", 2)


class StacksTest(unittest.TestCase):
    def stacks(self, replies: dict):
        calls = []

        def call(cmd, args=None, timeout=30, max_lines=60):
            calls.append(cmd)
            if isinstance(replies.get(cmd), Exception):
                raise replies[cmd]
            reply = replies.get(cmd, {"code": 0, "text": cmd})
            return reply.pop(0) if isinstance(reply, list) else reply
        with tempfile.TemporaryDirectory() as d, mock.patch.object(iosdrive.client, "call", call):
            path = Path(d) / "stacks"
            iosdrive.Phone.__new__(iosdrive.Phone).stacks(path)
            return calls, path.read_text()

    def test_attach_write_detach(self):
        self.assertEqual(self.stacks({"cmd": {"code": 0, "text": "thread #1\nthread #2"}}),
                         (["attach", "cmd", "detach"], "thread #1\nthread #2\n"))

    def test_a_failed_attach_is_written(self):
        nothing = {"detach": {"code": 1, "text": "nothing attached"}, "status": {"busy": False, "state": {"attached": False}}}
        self.assertEqual(self.stacks({"attach": {"code": 1, "text": "Dine isn't running"}, **nothing}),
                         (["attach", "detach", "status"], "Dine isn't running\n"))

    def test_an_attach_that_ends_late_is_let_go(self):
        late, refused, done = {"code": 1, "text": "attach timed out"}, {"code": 1, "text": "failed"}, {"code": 0, "text": "detached"}
        for status in ({"busy": True, "state": {"attached": False}}, {"busy": False, "state": {"attached": True}}):
            self.assertEqual(self.stacks({"attach": late, "detach": [refused, done], "status": status}),
                             (["attach", "detach", "status", "detach"], "attach timed out\n"))

    def test_a_dine_that_stays_attached_ends_the_run(self):
        with mock.patch.object(iosdrive, "LET_GO_S", 0), self.assertRaisesRegex(iosdrive.Abort, "doesn't let go of Dine: failed"):
            self.stacks({"detach": {"code": 1, "text": "failed"}, "status": {"busy": False, "state": {"attached": True}}})

    def test_a_failed_backtrace_still_detaches(self):
        self.assertEqual(self.stacks({"cmd": {"code": 1, "text": "no answer"}}), (["attach", "cmd", "detach"], "no answer\n"))

    def test_no_debug_server(self):
        self.assertEqual(self.stacks({"attach": iosdrive.client.NotRunning()}), (["attach", "detach"], "the debug server is gone\n"))

    def test_a_server_that_goes_away_leaves_the_stacks(self):
        self.assertEqual(self.stacks({"cmd": {"code": 0, "text": "thread #1"}, "detach": iosdrive.client.NotRunning()})[1], "thread #1\n")

    def test_the_servers_status_says_that_it_is_busy(self):
        with tempfile.TemporaryDirectory() as d:
            server = Server("fake", "Dine", Path(d))
            status = lambda: server.handle({"cmd": "status"})["busy"]
            slow = threading.Thread(target=server.handle, args=({"cmd": "slow", "args": {"seconds": 30}, "timeout": 40},))
            self.assertFalse(status())
            slow.start()
            while not server.busy:
                time.sleep(0.01)
            self.assertTrue(status())
            server.handle({"cmd": "interrupt"})
            slow.join()
            self.assertFalse(status())


class SendTest(unittest.TestCase):
    def send(self, *answers):
        """What send() did when the control answers so, one after another: its result, the calls, the log's lines."""
        control = mock.Mock(side_effect=answers)
        notes, stacks = [], mock.Mock()
        try:
            got = iosdrive.send("back dev/x.apk", 3, control, notes.append, stacks)
        except Exception as e:
            got = e
        self.assertEqual(control.call_args_list, [mock.call("back dev/x.apk", 3)] * control.call_count)
        return got, control.call_count, notes, stacks.call_count

    def test_an_answer(self):
        self.assertEqual(self.send({"ok": True}), ({"ok": True}, 1, [], 0))

    def test_an_unsent_request_goes_out_once_more(self):
        late = iosdrive.Unsent("no usbmux connection")
        self.assertEqual(self.send(late, {"ok": True}), ({"ok": True}, 2, ["# no usbmux connection: `back` once more"], 0))
        again = iosdrive.Unsent("again")
        self.assertEqual(self.send(late, again), (again, 2, ["# no usbmux connection: `back` once more"], 0))

    def test_a_sent_request_never_goes_out_again(self):
        for e, stacks in ((iosdrive.NoReply("no reply"), 1), (iosdrive.Down("closed"), 0), (CmdError("usage"), 0)):
            with self.subTest(type(e).__name__):
                self.assertEqual(self.send(e, {"ok": True}), (e, 1, [], stacks))

    def test_an_abort_of_the_stacks_names_the_request(self):
        def held():
            raise iosdrive.Abort("the debug server doesn't let go")
        with self.assertRaisesRegex(iosdrive.Abort, "no reply to `back`; the debug server doesn't let go"):
            iosdrive.send("back", 3, mock.Mock(side_effect=iosdrive.NoReply("no reply to `back`")), print, held)

    def test_no_reply_to_the_second_try_leaves_the_stacks(self):
        e = iosdrive.NoReply("no reply")
        self.assertEqual(self.send(iosdrive.Unsent("late"), e)[::3], (e, 1))


class LaunchTest(unittest.TestCase):
    def phone(self, alive: bool = True):
        p = iosdrive.Phone.__new__(iosdrive.Phone)
        self.said = []
        p.out = self.said.append
        p.alive = lambda pid: alive
        return p

    def test_a_failed_process_list_aborts_the_run(self):
        with mock.patch.object(iosdrive.ios, "processes", side_effect=DineError("tunneld has no device")):
            phone = iosdrive.Phone.__new__(iosdrive.Phone)
            for call in (lambda: phone.alive(42), phone.end):
                with self.assertRaisesRegex(iosdrive.Abort, "process list failed: tunneld has no device"):
                    call()

    def test_a_launch_whose_control_answers(self):
        with mock.patch.object(iosdrive.client, "call", return_value={"cursor": 7}), \
                mock.patch.object(iosdrive.client, "launch", return_value=42):
            self.assertEqual(self.phone().launch(lambda line, timeout: {"ok": True}), (42, 7))

    def test_a_launch_has_the_suites_prefix_and_its_own_variables(self):
        with mock.patch.object(iosdrive.client, "call", return_value={"cursor": 7}), \
                mock.patch.object(iosdrive.client, "launch", return_value=42) as launch:
            self.phone().launch(lambda line, timeout: {"ok": True}, {"A": "1"})
        launch.assert_called_once_with("Dine", env={"DINE_TEST_PREFIX": "1", "A": "1"})

    def test_one_more_launch_then_abort(self):
        launches = []

        def launch(app, env):
            launches.append(app)
            raise DineError("launching Dine failed")
        with mock.patch.object(iosdrive.client, "call", return_value={"cursor": 7}), \
                mock.patch.object(iosdrive.client, "launch", launch):
            with self.assertRaisesRegex(iosdrive.Abort, "two launches failed; the last: launching Dine failed"):
                self.phone().launch(lambda line, timeout: {"ok": True})
        self.assertEqual(len(launches), 2)

    def launched(self, raised, alive=True):
        """What a launch comes to whose control always raises that, or one after another and then the last, how many Dines it took, and the row's log."""
        notes = []

        replies = iter(raised if isinstance(raised, list) else [])

        def control(line, timeout):
            raise next(replies, None) or (raised[-1] if isinstance(raised, list) else raised)
        with mock.patch.object(iosdrive.client, "call", return_value={"cursor": 7}), \
                mock.patch.object(iosdrive.client, "launch", side_effect=[41, 42]) as launch, \
                mock.patch.object(iosdrive, "READY_S", 0.5), mock.patch.object(iosdrive, "ALIVE_EVERY", 0.1):
            with self.assertRaises(DineError) as ended:
                self.phone(alive).launch(control, None, notes.append)
        return ended.exception, launch.call_count, notes

    def test_a_dine_that_dies_as_it_opens_isnt_launched_again(self):
        ended, launches, _ = self.launched(iosdrive.Down("nothing"), alive=False)
        self.assertIsInstance(ended, iosdrive.Dead)
        self.assertEqual((str(ended), ended.pid, ended.after, ended.silent), ("Dine pid 41 died before its control answered", 41, 7, False))
        self.assertEqual((launches, self.said), (1, []))

    def test_nor_a_silent_one(self):
        for raised in (iosdrive.Down("nothing"), iosdrive.NoReply("no reply"),
                       [iosdrive.NoReply("no reply"), iosdrive.Unsent("then no connection")],
                       [iosdrive.Down("refused")] * 3 + [iosdrive.Unsent("then no connection")]):
            with self.subTest(str(raised)):
                ended, launches, _ = self.launched(raised)
                self.assertIsInstance(ended, iosdrive.Dead)
                self.assertTrue(ended.silent)
                self.assertIn("Dine pid 41 launched, but its control didn't answer", str(ended))
                self.assertEqual(launches, 1)

    def test_a_process_list_that_fails_says_nothing(self):
        phone = self.phone()

        def alive(pid):
            raise iosdrive.Abort("process list failed")
        self.assertEqual(phone.unsure(41), "")
        phone.alive = alive
        self.assertFalse(phone.dead(41))
        self.assertEqual(phone.unsure(41), "; the phone doesn't say whether it still runs")

    def test_a_link_without_a_connection_launches_once_more_and_says_so(self):
        ended, launches, notes = self.launched(iosdrive.Unsent("no usbmux connection"))
        self.assertIsInstance(ended, iosdrive.Abort)
        self.assertRegex(str(ended), "two launches failed; the last: Dine pid 42 launched, .*no usbmux connection")
        self.assertEqual(launches, 2)
        self.assertRegex(" ".join(self.said), "launched once more: Dine pid 41 launched")
        self.assertRegex(" ".join(notes), "Dine pid 41 launched.*launched once more")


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


class FakePhone(iosdrive.Phone):
    """Launches pid 7 at seq 0; its capture is `events`."""
    subsystem = "dev.dine.Dine"

    def __init__(self, events: Path, alive: bool = True):
        self.events, self.is_alive, self.launches = events, alive, 0

    def launch(self, control, env, note):
        self.launches += 1
        return 7, 0

    def stacks(self, path):
        path.write_text("thread #1\n")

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
        self.assertEqual(run.error, "the control refused it: dev/x.jar isn't in the bundle")
        self.assertEqual(phone.launches, 1)

    def test_an_unsent_request_relaunches_once_then_aborts(self):
        def unsent(line, timeout=10):
            raise iosdrive.Unsent("no usbmux connection")
        with tempfile.TemporaryDirectory() as d:
            events = Path(d) / "events.jsonl"
            events.write_text("")
            phone = FakePhone(events)
            phone.out = lambda text: None
            with mock.patch.object(iosdrive.Run, "control", staticmethod(unsent)), \
                    self.assertRaisesRegex(iosdrive.Abort, "never got its first request: .*, twice"):
                iosdrive.Run(phone, "art {}", Path(d) / "log")
        self.assertEqual(phone.launches, 2)

    def test_a_dine_that_died_before_its_unsent_request_isnt_launched_again(self):
        def unsent(line, timeout=10):
            raise iosdrive.Unsent("no usbmux connection")
        with mock.patch.object(iosdrive.Run, "GONE_GRACE", 0):
            run, phone = self.run_with("", control=unsent, alive=False)
        self.assertEqual((run.error, phone.launches), ("Dine pid 7 died before its first request", 1))

    def test_a_dine_that_doesnt_answer_the_request_fails_with_its_lines(self):
        def down(line, timeout=10):
            raise iosdrive.Down("nothing")
        with mock.patch.object(iosdrive.Run, "GONE_GRACE", 0.3):
            run, phone = self.run_with(syslog(1, 7, "Notice dev.dine.Dine/art: last words"), control=down)
        self.assertEqual((run.error, phone.launches), ("nothing", 1))
        self.assertEqual(run.snapshot(), [("art", "last words")])

    def test_a_request_without_a_reply_leaves_the_stacks_beside_the_log(self):
        def control(line, timeout=10):
            if line == "probe":
                raise iosdrive.NoReply("no reply")
            return {"ok": True}
        run, _ = self.run_with("", control=control)
        with self.assertRaises(iosdrive.NoReply):
            run.request("probe")
        run.close()
        stacks = run._path.with_name("stacks-7")
        self.assertEqual(stacks.read_text(), "thread #1\n")
        self.assertIn(f"> control probe\n# no reply: every thread's stack goes to {stacks}\n", run._path.read_text())

    def test_a_failed_launch_closes_the_log(self):
        class NoLaunch(FakePhone):
            def launch(self, control, env, note):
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
