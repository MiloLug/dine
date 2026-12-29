# SPDX-License-Identifier: MIT
import dataclasses
import json
import re
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

import uidrive.client

import appui
import scenario
from dine.dbg.targets.base import CmdError
from dine.paths import DineError
from scenario import (GTK, HEADLESS, HEADLESS_ONE, IOS, Failed, Scenario, Start, Stream, Sweep, Target, absent, activate, answer, apart, appearance,
                      at, away, back, check, close, close_window, declined, drag, dump, ends, expect, fails, faults, field, gdkkey, golden, go_on_waiting, gone, insert,
                      insets, keep, kept, key, logged, minimize, night, on, only, package_fixture, pause, press, replied,
                      restore, seek, settle, shows, source, start, state, strip, tag, tap, text, third_party, touch,
                      tree, unsupported, wait)

SC = Start(source("activities"), "dev/dine/activities/MainActivity")
SC2 = Start(source("text"), "dev/dine/text/TextActivity")


class Fake:
    centre = staticmethod(scenario.tree_centre)

    def __init__(self, stream, sent, replies=lambda cmd: None):
        self.stream, self.sent, self.replies = stream, sent, replies

    def send(self, cmd):
        self.sent.append(" ".join([*([f"@{cmd.app}"] if cmd.app else []), cmd.verb, *map(str, cmd.args)]))
        return self.replies(cmd)

    def ended(self, app):
        return rf"^app {app} ended (\d+)$"


def play(steps, lines, out=("viewtree: end",), sent=None, goldens=Path("/nonexistent"), update=False,
         build=Path("/x/b")):
    sc = Scenario("s", SC, steps, lines=("nav: ",))
    sent = [] if sent is None else sent
    scenario.play(sc, Fake(Stream.of([*lines, *out]), sent), goldens, build, time.monotonic() + 5, update)
    return sent


class MatcherTest(unittest.TestCase):
    def test_strip(self):
        self.assertEqual(strip("I/nav     (14913): nav: A onCreate"), "nav: A onCreate")
        self.assertEqual(strip("I/android-translation-layer(318798): [x]"), "[x]")
        self.assertEqual(strip("host: task back app"), "host: task back app")

    def test_expect_skips_other_lines(self):
        play([expect("nav: A")], ["x", "I/nav     (    1): nav: A", "dialog: show"])

    def test_expect_fails_on_a_line_between(self):
        with self.assertRaisesRegex(Failed, 'got "nav: X", want "nav: B"'):
            play([expect("nav: A", "nav: B")], ["nav: A", "nav: X", "nav: B"])

    def test_apart_keeps_each_groups_order(self):
        steps = [apart(r"nav: \w", "nav: A pause", "nav: A stop", "nav: B create", "nav: B start"), expect("nav: C")]
        for lines in (["nav: A pause", "nav: A stop", "nav: B create", "nav: B start"],
                      ["nav: A pause", "nav: B create", "x", "nav: B start", "nav: A stop"]):
            play(steps, [*lines, "nav: C"])
        for lines in (["nav: A stop", "nav: A pause", "nav: B create", "nav: B start"],
                      ["nav: A pause", "nav: B create", "nav: B create", "nav: A stop"],
                      ["nav: A pause", "nav: D create", "nav: B create", "nav: A stop"]):
            with self.assertRaisesRegex(Failed, "got "):
                play(steps, [*lines, "nav: C"])

    def test_quiet_stream_fails(self):
        with self.assertRaisesRegex(Failed, 'went quiet or exited before "nav: A"'):
            play([expect("nav: A")], [], out=())

    def test_bad_command_fails(self):
        with self.assertRaisesRegex(Failed, 'commands: back, minimize; not "bakc"'):
            play([expect("nav: A")], ['commands: back, minimize; not "bakc"', "nav: A"])

    def test_closing_barrier(self):
        sent = play([], [])
        self.assertEqual(sent, ["dump"])
        with self.assertRaisesRegex(Failed, 'got "nav: late" after the last step, want "viewtree: end"'):
            play([], ["nav: late"])

    def test_wait(self):
        play([wait(r"^nav: A on"), expect("nav: B")], ["nav: x", "host: y", "nav: A onCreate", "nav: B"])
        with self.assertRaisesRegex(Failed, "went quiet or exited before a line matching"):
            play([wait("never")], ["nav: x"], out=())

    def test_logged_build(self):
        steps = [expect("nav: A"), logged(r'loaded "(\./|{build}/)lib\.so"')]
        play(steps, ['I/atl     (    1): loaded "/x/b/lib.so"', "nav: A"])
        with self.assertRaisesRegex(Failed, "no line matching"):
            play(steps, ['loaded "/x/c/lib.so"', "nav: A"])

    def test_wire(self):
        sent = []
        with tempfile.TemporaryDirectory() as d:
            session = appui.HeadlessSession.__new__(appui.HeadlessSession)
            session._lock, session._log = mock.MagicMock(), open(Path(d) / "log", "wb")
            session.atl = mock.Mock(send=sent.append)
            for cmd in (minimize(), restore(), insets(1, 2)):
                session.send(cmd)
            session._log.close()
        self.assertEqual(sent, ["minimize", "restore", "insets 1 2"])

    def test_unsupported_verb(self):
        sc = Scenario("s", SC, [expect("nav: A"), minimize()])
        partial = Target("t", "t-x", frozenset({"back"}))
        self.assertEqual(unsupported(sc, partial), "minimize isn't on target t")
        self.assertIsNone(unsupported(sc, HEADLESS))

    def test_golden(self):
        with tempfile.TemporaryDirectory() as d:
            g = Path(d) / "t.viewtree"
            g.write_text("viewtree: a\nviewtree: end\n")
            dump = ["viewtree: a", "textcolor: #ff000000", "viewtree: end"]
            play([tree(golden="t.viewtree")], dump, goldens=Path(d))
            with self.assertRaisesRegex(Failed, r"(?s)differs from .*t\.viewtree.*-viewtree: a\n\+viewtree: b"):
                play([tree(golden="t.viewtree")], ["viewtree: b", "viewtree: end"], goldens=Path(d))
            play([tree(golden="t.viewtree")], ["viewtree: b", "viewtree: end"], goldens=Path(d), update=True)
            self.assertEqual(g.read_text(), "viewtree: b\nviewtree: end\n")

    def test_deadline_holds_while_lines_keep_coming(self):
        class Busy(Stream):
            def next(self, timeout):
                self.last = "other"
                return "other"
        sc = Scenario("s", SC, [expect("nav: A")], lines=("nav: ",))
        with self.assertRaises(scenario.TimedOut):
            scenario.play(sc, Fake(Busy(), []), Path("/nonexistent"), Path("/x/b"), time.monotonic() + 0.2, False)

    def test_faults(self):
        self.assertEqual(faults(["ok", "\tat x.y(Z.java:1)"]), "\tat x.y(Z.java:1)")
        self.assertIsNone(faults(["ok", "nav: at x"]))
        self.assertEqual(faults(["dump: busy: a Java message stayed due for 1000 ms"]),
                         "dump: busy: a Java message stayed due for 1000 ms")
        for line in ("atl: fail: busy", "dump: timed out", "dump: not posted"):   # the cli reads on while the dump is posted
            self.assertEqual(faults([line]), line)
        self.assertIsNone(faults(["artbridge: dump done"]))

    def test_ios_faults(self):
        line = "atl: no key window to size the app's window from"
        self.assertEqual(faults([line], extra=IOS.faults), line)
        self.assertIsNone(faults([line]))


SUITE_A = """
from scenario import Scenario, Start, expect, source
S = Start(source("activities"), "dev/dine/activities/MainActivity")
SCENARIOS = [Scenario("x", S, [expect("nav: A")]), Scenario("y", S, [])]
"""


class RunnerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def module(self, path: str, text: str) -> None:
        (self.dir / path).parent.mkdir(exist_ok=True)
        (self.dir / path).write_text(text)

    def test_load_names_rows(self):
        self.module("a/one.py", SUITE_A)
        self.module("b/one.py", SUITE_A)
        self.module("goldens/tool.py", "a folder that is no area")
        self.assertEqual(sorted(appui.load(self.dir)), ["a:x", "a:y", "b:x", "b:y"])

    def test_load_rejects_duplicates(self):
        self.module("a/one.py", SUITE_A.replace('"y"', '"x"'))
        with self.assertRaisesRegex(SystemExit, "a second scenario a:x"):
            appui.load(self.dir)

    def test_load_rejects_duplicates_across_an_areas_modules(self):
        self.module("a/one.py", SUITE_A)
        self.module("a/two.py", SUITE_A)
        with self.assertRaisesRegex(SystemExit, r"two\.py: a second scenario a:x"):
            appui.load(self.dir)

    def row(self, script: str):
        sc = Scenario("s", SC, [])
        with mock.patch.object(appui, "command", lambda start, apk: ["sh", "-c", script]):
            return appui.run_row("a:s", sc, HEADLESS, self.dir / "work", Path("x.apk"), self.dir, False)

    def test_run_row_passes(self):
        name, status, problem = self.row('read line; echo "viewtree: end"; sleep 5')
        self.assertEqual((name, status, problem), ("a:s", "pass", None))

    def test_run_row_fails_when_atl_ends_itself(self):
        # the shell is gone before its child answers the barrier
        name, status, problem = self.row('read line; (sleep 0.3; echo "viewtree: end") & exit 0')
        self.assertEqual(status, "fail")
        self.assertIn("ATL ended by itself, exit status 0", problem)

    def test_run_row_fails_on_a_fault_after_the_last_step(self):
        # env: one write; bash's own printf writes line by line, and the runner may kill it in between
        name, status, problem = self.row(r'read line; env printf "viewtree: end\n\tat x.y(Z.java:1)\n"; sleep 5')
        self.assertEqual(status, "fail")
        self.assertIn("in the log: \tat x.y(Z.java:1)", problem)

    def row_of(self, sc, script, work="work"):
        with mock.patch.object(appui, "command", lambda start, apk: ["sh", "-c", script]):
            return appui.run_row("a:s", sc, HEADLESS, self.dir / work, Path("x.apk"), self.dir, False)

    def test_run_row_routes_by_target(self):
        made = []

        class Session(Fake):
            def __init__(self, sc, work, apk_file, build):
                made.append(sc)
                super().__init__(Stream.of(["viewtree: end"]), [])

            def stop(self):
                return None
            lines = []

        sc = Scenario("s", SC, [only("gtk", activate("x")), only("headless", tap("x"))], targets=("headless", "gtk"))
        with mock.patch.dict(appui.SESSIONS, {"gtk": Session}):
            self.assertEqual(appui.run_row("a:s", sc, GTK, self.dir / "w", Path("x.apk"), self.dir, False),
                             ("a:s", "pass", None))
        self.assertEqual(made[0].steps, [activate("x")])

    def test_setup_per_target(self):
        gtk, plain = appui.setup(GTK), appui.setup(HEADLESS)
        self.assertEqual((gtk.target, gtk.build.name, gtk.apks.name, gtk.jobs), (GTK, "dine-atl", "apks-gtk", 1))
        self.assertEqual((plain.target, plain.build.name, plain.apks.name), (HEADLESS, "dine-atl-headless", "apks"))
        self.assertGreaterEqual(plain.jobs, 1)

    def test_run_row_ends_by_itself(self):
        sc = Scenario("s", SC, [ends(10), logged("^bye$")], allow=(r"^\tat ",))
        self.assertEqual(self.row_of(sc, r'printf "bye\n\tat x.y(Z.java:1)\n"; exit 10'), ("a:s", "pass", None))
        name, status, problem = self.row_of(Scenario("s", SC, [ends(10)], forbid=("bye",)), "echo bye; exit 10", "w2")
        self.assertIn("in the log: bye", problem)

    def test_a_rows_own_time(self):
        slow = "while :; do echo other; sleep 0.1; done"
        name, status, problem = self.row_of(Scenario("s", SC, [ends(0)], timeout=0.5), slow)
        self.assertEqual((status, "in 0 s" in problem), ("timeout", True))

    def test_run_row_expects_its_failure(self):
        sc = Scenario("s", SC, [fails("A05", "x")])
        report = f"atl: app failed: A05 {SC.apk.package}: x"
        self.assertEqual(self.row_of(sc, f"echo '{report}'; exit 10"), ("a:s", "pass", None))
        name, status, problem = self.row_of(sc, f"echo '{report}'; printf '\\tat x.y(Z.java:1)\\n'; exit 10", "w2")
        self.assertIn("in the log: \tat x.y", problem)

    def test_run_row_deadline(self):
        with mock.patch.object(scenario, "TIMEOUT", 1):
            name, status, problem = self.row("while :; do echo other; sleep 0.1; done")
        self.assertEqual(status, "timeout")


def run(steps, lines, out=("viewtree: end",), classes=("nav: ",), status=None, ended=True, replies=lambda cmd: None,
        goldens=Path("/nonexistent"), update=False, **kw):
    """play over a fake whose stream holds `lines` then `out`; `status`: what wait() reports."""
    sc = Scenario("s", SC, steps, lines=classes, **kw)
    sent = []
    fake = Fake(Stream.of([*lines, *out]) if ended else Stream.of([*lines, *out], close=False), sent, replies)
    fake.wait = lambda timeout: status
    scenario.play(sc, fake, goldens, Path("/x/b"), time.monotonic() + 5, update)
    return sent


TREE = ["viewtree: android.widget.FrameLayout 0,0 960x540",
        'viewtree:   android.widget.Button 10,20 100x40 "PUSH"', "viewtree: end"]


class FormatTest(unittest.TestCase):
    def test_computed_point_and_line(self):
        steps = [tree(), touch("down", 0, at("PUSH", dx=1)), text("tap", at("PUSH")),
                 expect(lambda c: f"nav: at {c.tree.find(text='PUSH').x}")]
        self.assertEqual(run(steps, [*TREE, "nav: at 10"]), ["touch down 0 61 40", "text tap 60 40", "dump"])

    def test_named_trees(self):
        later = [t.replace("10,20", "10,70") for t in TREE]
        steps = [tree(name="first"), dump(), touch("down", 0, at("PUSH", tree="first")), touch("up", 0, at("PUSH"))]
        self.assertEqual(run(steps, [*TREE, *later]), ["dump", "touch down 0 60 40", "touch up 0 60 90", "dump"])

    def test_a_class_line_inside_a_dump_fails(self):
        with self.assertRaisesRegex(Failed, 'got "nav: late" in a view-tree dump'):
            run([dump()], [TREE[0], "I/nav     (    1): nav: late", *TREE[1:]])
        run([dump()], [TREE[0], "I/x       (    1): other", "textcolor: #ff000000", *TREE[1:]])
        run([tree()], [TREE[0], "I/nav     (    1): nav: early", *TREE[1:]])

    def test_dump_check_and_golden(self):
        with self.assertRaisesRegex(Failed, "no PUSH"):
            run([tree(check=lambda c: None if c.tree.find(text="PUSH").states else "no PUSH state")], TREE)
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "g.viewtree").write_text("".join(t + "\n" for t in TREE))
            sc = Scenario("s", SC, [tree(golden="g.viewtree")])
            scenario.play(sc, Fake(Stream.of([*TREE, "viewtree: end"]), []), Path(d), Path("/x"),
                          time.monotonic() + 5, False)

    def test_a_callable_that_finds_nothing_fails_the_row(self):
        # not the run: run_row grades Failed only
        with self.assertRaisesRegex(Failed, 'no node with text "lamp on"'):
            run([tree(check=lambda c: c.tree.find(text="lamp on"))], TREE)
        def two(c):
            one, other = c.matches("x")
        with self.assertRaisesRegex(Failed, "not enough values"):
            run([wait("^nav: B"), check(two)], ["nav: B"])
        with self.assertRaisesRegex(Failed, "first"):
            run([expect(lambda c: c.trees["first"])], ["nav: B"])

    def test_a_broken_dump_fails_the_row(self):
        with self.assertRaisesRegex(Failed, "under no parent"):
            run([tree()], ["viewtree: a.B 0,0 10x10", "viewtree:     a.C 0,0 1x1"])

    def test_seek(self):
        run([seek(r"^nav: B$")], ["other", "nav: B"])
        with self.assertRaisesRegex(Failed, r'got "nav: A", want a line matching'):
            run([seek(r"^nav: B$")], ["nav: A", "nav: B"])

    def test_regex_classes_and_items(self):
        classes = (re.compile(r"^passes (predraw|round) "),)
        run([expect("passes round 1", re.compile(r"passes predraw \d+ go"))],
            ["passes other", "passes round 1", "passes predraw 4 go"], classes=classes)
        with self.assertRaisesRegex(Failed, 'got "passes predraw 3 cancel", want a line matching'):
            run([expect(re.compile(r"passes predraw \d+ go"))], ["passes predraw 3 cancel"], classes=classes)

    def test_check_and_absent(self):
        with self.assertRaisesRegex(Failed, "too slow: 900"):
            run([wait("^nav: B"), check(lambda c: f"too slow: {c.matches(r'took (\d+)')[-1][1]}")],
                ["took 900", "nav: B"])
        run([wait("^nav: B"), absent("never")], ["nav: A", "nav: B"])
        with self.assertRaisesRegex(Failed, 'nav: A.*matches'):
            run([wait("^nav: B"), absent("^nav: A")], ["nav: A", "nav: B"])

    def test_ends(self):
        self.assertEqual(run([ends(10), logged("bye")], ["x", "bye"], out=(), status=10), [])
        with self.assertRaisesRegex(Failed, "exit status 0, want 10"):
            run([ends(10)], [], out=(), status=0)
        self.assertEqual(run([ends(None)], [], out=(), status=9), [])
        with self.assertRaisesRegex(Failed, "still runs"):
            run([ends(0)], [], out=(), status=None)

    def test_after_ends_only_checks(self):
        sc = Scenario("s", SC, [ends(0), back()])
        self.assertEqual(unsupported(sc, HEADLESS), "back after ends: only logged, absent, check and golden may follow it")

    def test_pause(self):
        class Answering(Fake):
            def send(self, cmd):
                super().send(cmd)
                if cmd.verb == "dump":
                    self.stream.feed("viewtree: end")
        sc = Scenario("s", SC, [pause(0.3)])
        start = time.monotonic()
        scenario.play(sc, Answering(Stream.of(["nav: x"], close=False), []), Path("/x"), Path("/x"),
                      time.monotonic() + 5, False)
        self.assertGreaterEqual(time.monotonic() - start, 0.3)
        with self.assertRaisesRegex(Failed, "ended during"):
            run([pause(5)], [], out=())

    def test_forbid_and_allow(self):
        lines = ["ok", "\tat x.y(Z.java:1)", "boom Exception"]
        self.assertEqual(faults(lines), "\tat x.y(Z.java:1)")
        self.assertIsNone(faults(lines[:2], allow=(r"^\tat ",)))
        self.assertEqual(faults(lines, allow=(r"^\tat ",), forbid=("Exception",)), "boom Exception")

    def test_an_app_that_failed_is_a_fault(self):
        lines = ["ok", "atl: app failed: A01 a.b: java.lang.Error"]
        self.assertEqual(faults(lines), lines[1])
        self.assertIsNone(faults(lines, allow=("^atl: app failed: A01 ",)))
        self.assertEqual(faults(lines, allow=("^atl: app failed: A02 ",)), lines[1])

    def test_a_repeated_failure_of_no_app_is_a_fault(self):
        self.assertEqual(faults(["atl: hung: a.b input"]), "atl: hung: a.b input")
        self.assertIsNone(faults(["atl: hung: a.b input", "atl: answers: a.b"], allow=("^atl: hung: a.b input$",)))
        lines = ["atl: D02 again, 2 times: java.lang.IllegalStateException: boom"]
        self.assertEqual(faults(lines), lines[0])
        self.assertEqual(faults(lines, allow=("^atl: app failed: ",)), lines[0])
        self.assertIsNone(faults(lines, allow=("^atl: D02 again, [248] times: ",)))

    BLOCK = ["FATAL EXCEPTION: main", "java.lang.IllegalStateException: boom", "\tat a.b(C.java:1)",
             "Caused by: java.lang.Error: x", "\tat a.c(C.java:2)", "\t... 3 more"]
    REPORT = "atl: app failed: A01 a.b: java.lang.IllegalStateException: boom"
    A01 = ("a.b", fails("A01", r"java\.lang\.IllegalStateException: boom", "main"))

    def test_a_forbidden_line_is_read_behind_its_log_prefix(self):
        line = "I/ends    (94034): ends hook runs"
        self.assertEqual(faults(["ok", line], ["^ends hook runs$"]), line)
        self.assertIsNone(faults([line], ["^hook runs$"]))

    def test_an_expected_failure_covers_its_own_lines_once(self):
        whole, a01 = [*self.BLOCK, self.REPORT], [self.A01]
        self.assertIsNone(faults(whole, ends=a01))
        self.assertIsNone(faults([*whole[:3], "I/x (1): between", *whole[3:]], ends=a01))
        self.assertEqual(faults(whole), "FATAL EXCEPTION: main")
        for extra in (self.REPORT, "FATAL EXCEPTION: main", "\tat a.b(C.java:1)", "java.lang.UnsatisfiedLinkError: x",
                      "JNI DETECTED ERROR IN APPLICATION: x"):
            self.assertEqual(faults([*whole, extra], ends=a01), extra)
        self.assertEqual(faults(["\tat early(C.java:1)", *whole], ends=a01), "\tat early(C.java:1)")
        for other in (self.REPORT.replace("A01", "A02"), self.REPORT.replace("a.b", "a.c"), f"{self.REPORT} too"):
            self.assertEqual(faults([*self.BLOCK, other], ends=a01), other)
        self.assertEqual(faults([line.replace(": main", ": other") for line in whole], ends=a01), "FATAL EXCEPTION: other")
        self.assertEqual(faults(self.BLOCK, ends=a01), "no report A01 of a.b")
        self.assertEqual(faults([self.REPORT], ends=a01), "no FATAL EXCEPTION: main of a.b")
        self.assertEqual(faults([self.REPORT, *self.BLOCK], ends=a01), "FATAL EXCEPTION: main")

    def test_an_expected_failure_hides_no_other_apps(self):
        other = ["java.lang.Error: the watch app's", "\tat watch.a(W.java:1)"]
        for at in range(3, len(self.BLOCK) + 2):   # amid the expected trace, before and after the report
            lines = [*self.BLOCK, self.REPORT]
            self.assertEqual(faults([*lines[:at], *other, *lines[at:]], ends=[self.A01]), other[1], at)
        lines = [*self.BLOCK, "FATAL EXCEPTION: main", *other, self.REPORT]
        self.assertEqual(faults(lines, ends=[self.A01]), "FATAL EXCEPTION: main")
        lines = [*self.BLOCK, self.REPORT, self.REPORT.replace("a.b", "watch")]
        self.assertEqual(faults(lines, ends=[self.A01]), lines[-1])

    def test_only_missing_native_code_has_a_link_error(self):
        link = "java.lang.UnsatisfiedLinkError: no libx.so"
        lines = ["FATAL EXCEPTION: main", link, "\tat a.b(C.java:1)", f"atl: app failed: A09 a.b: {link}"]
        self.assertIsNone(faults(lines, ends=[("a.b", fails("A09", ".*", "main"))]))
        self.assertEqual(faults([*self.BLOCK, f"Caused by: {link}", self.REPORT], ends=[self.A01]), f"Caused by: {link}")

    def test_an_expected_trace_without_fatal_exception(self):
        ends_ = [("x.apk", fails("A10", "java.io.IOException: no APK", trace="^java.io.IOException: ", status=1))]
        lines = ["java.io.IOException: no APK", "\tat a.b(C.java:1)", "atl: app failed: A10 x.apk: java.io.IOException: no APK"]
        self.assertIsNone(faults(lines, ends=ends_))
        self.assertEqual(faults(["\tat a.b(C.java:1)", *lines], ends=ends_), lines[1])
        self.assertEqual(faults(["FATAL EXCEPTION: main", *lines], ends=ends_), "FATAL EXCEPTION: main")
        self.assertIn("no line", faults(lines[2:], ends=ends_))

    def test_a_jni_error_has_its_own_line(self):
        a04 = [("a.b", fails("A04", "JNI DETECTED ERROR IN APPLICATION: x"))]
        lines = ["E/atl (1): Ends the app: JNI DETECTED ERROR IN APPLICATION: x", "atl: app failed: A04 a.b: JNI DETECTED ERROR IN APPLICATION: x"]
        self.assertIsNone(faults(lines, ends=a04))
        self.assertIsNone(faults(lines[::-1], ends=a04))
        self.assertEqual(faults([lines[0], *lines], ends=a04), lines[0])

    def test_dines_line_of_each_expected_status(self):
        two = [("a", ends(10)), ("b", ends(3))]
        lines = ["atl app main returned 3", "atl app main returned 10"]
        self.assertIsNone(faults(lines, extra=IOS.faults, ends=two))
        self.assertEqual(faults([*lines, lines[1]], extra=IOS.faults, ends=two), lines[1])
        self.assertEqual(faults(lines, extra=IOS.faults, ends=two[:1]), lines[0])
        self.assertIsNone(faults(lines, extra=IOS.faults, ends=[two[0], ("c", ends(None))]))
        self.assertEqual(faults(lines, extra=IOS.faults, ends=[("c", ends(None))]), lines[1])

    def test_the_ends_of_a_row(self):
        name = SC.apk.package
        self.assertEqual(scenario.endings(Scenario("s", SC, [ends(10)])), [(name, ends(10))])
        sc = Scenario("s", (SC, SC2), [on(2, ends(3)), on(1, ends(0)), ends(3)])
        self.assertEqual(scenario.endings(sc), [(SC2.apk.package, on(2, ends(3))), (name, on(1, ends(0)))])

    def test_fails_reads_the_report(self):
        name = SC.apk.package
        step = fails("A01", "x: .*", "main")
        report = f"atl: app failed: A01 {name}: x: y"
        run([step], [report], out=(), status=10)
        with self.assertRaisesRegex(Failed, "no line of the report A01 of"):
            run([step], [], out=(), status=10)
        with self.assertRaisesRegex(Failed, "want A01 with 'x: .*'"):
            run([step], [report.replace("A01", "A02")], out=(), status=10)
        with self.assertRaisesRegex(Failed, "exit status 3, want 10"):
            run([step], [report], out=(), status=3)

    def test_new_verbs_are_headless(self):
        sc = Scenario("s", SC, [key("down", 61), text("commit", "x"), night(True), answer("OK"), dump()])
        self.assertIsNone(unsupported(sc, HEADLESS))
        self.assertEqual(run([night(True), night(False), key("down", 66, 0, 13), answer("OK")], []),
                         ["night 1", "night 0", "key down 66 0 13", "answer OK", "dump"])


class TargetsTest(unittest.TestCase):
    def test_only_resolves_per_target(self):
        sc = Scenario("s", SC, [only("gtk", back()), expect("nav: a", only("headless", "nav: h")),
                                only("headless", minimize())],
                      lines=("nav: ", only("headless", "dialog: ")), targets=("headless", "gtk"))
        h, g = sc.for_target(HEADLESS), sc.for_target(GTK)
        self.assertEqual(h.steps, [expect("nav: a", "nav: h"), minimize()])
        self.assertEqual(g.steps, [back(), expect("nav: a")])
        self.assertEqual((h.lines, g.lines), (("nav: ", "dialog: "), ("nav: ",)))

    def test_only_for_a_target_not_listed_fails_load(self):
        sc = Scenario("s", SC, [expect(only("gtk", "nav: a"))])
        self.assertEqual(unsupported(sc, HEADLESS), "only() names target gtk, which the scenario doesn't list")

    def test_each_target_checks_its_own_steps(self):
        both = ("headless", "gtk")
        self.assertIsNone(unsupported(Scenario("s", SC, [only("headless", minimize())], targets=both), GTK))
        self.assertEqual(unsupported(Scenario("s", SC, [minimize()], targets=both), GTK),
                         "minimize isn't on target gtk")
        self.assertEqual(unsupported(Scenario("s", SC, [only("gtk", minimize())], targets=both), GTK),
                         "minimize isn't on target gtk")
        self.assertEqual(unsupported(Scenario("s", SC, [shows("x")], targets=both), HEADLESS),
                         "ls isn't on target headless")
        bare = Target("bare", "x", frozenset({"back"}))
        self.assertEqual(unsupported(Scenario("s", SC, [back()]), bare), "the closing dump isn't on target bare")
        self.assertIsNone(unsupported(Scenario("s", SC, [back(), ends(0)]), bare))

    def test_a_start_option_its_target_lacks_fails_load(self):
        both = ("headless", "gtk")
        for start, option in ((Start(SC.apk, SC.activity, dpi=480), "dpi"), (Start(SC.apk, SC.activity, back=True), "back")):
            self.assertEqual(unsupported(Scenario("s", start, [back()], targets=both), GTK),
                             f"Start({option}=…) isn't on target gtk")
            self.assertIsNone(unsupported(Scenario("s", start, [back()], targets=both), HEADLESS))

    def test_tag_classes(self):
        sc = Scenario("s", SC, [], lines=(tag("dialog"),))
        self.assertTrue(sc.of_class("I/dialog  (   12): keep no kept"))
        self.assertFalse(sc.of_class("I/dialogs (   12): keep no kept"))
        self.assertFalse(sc.of_class("dialog: show"))
        run([expect("keep no kept")], ["I/other   (    1): keep", "I/dialog  (    1): keep no kept"],
            classes=(tag("dialog"),))
        with self.assertRaisesRegex(Failed, 'got "other", want "keep no kept"'):
            run([expect("keep no kept")], ["I/dialog  (    1): other"], classes=(tag("dialog"),))

    def test_replied(self):
        menu = lambda cmd: {"result": "menu"} if cmd.verb == "back" else None
        run([back(), replied(result="menu")], [], replies=menu)
        with self.assertRaisesRegex(Failed, r"the reply is \{'result': 'menu'\}, want \{'result': 'dialog'\}"):
            run([back(), replied(result="dialog")], [], replies=menu)

    def test_poll(self):
        n = [0]

        def ls(cmd):
            if cmd.verb == "ls":
                n[0] += 1
                return {"labels": [[True, "Done" if n[0] >= 3 else "x"], [True, "name: hi"], [True, "notes"]]}
        self.assertEqual(run([shows("Done", timeout=2)], [], replies=ls).count("ls"), 3)
        run([field("name", "hi"), field("notes", "")], [], replies=ls)
        with self.assertRaisesRegex(Failed, "no 'Gone' shown within 0.5 s"):
            run([shows("Gone", timeout=0.5)], [], replies=ls)
        with self.assertRaisesRegex(Failed, "the field 'name' doesn't read 'ho' within 0.3 s"):
            run([field("name", "ho", timeout=0.3)], [], replies=ls)

    def test_at_asks_the_session(self):
        sc = Scenario("s", SC, [touch("down", 0, at("PUSH", dx=1))])
        fake = Fake(Stream.of(["viewtree: end"]), [])
        fake.centre = lambda at, ctx: (100, 200)
        scenario.play(sc, fake, Path("/x"), Path("/x"), time.monotonic() + 5, False)
        self.assertEqual(fake.sent, ["touch down 0 101 200", "dump"])

    def test_keep_takes_a_point_once(self):
        asked = []
        sc = Scenario("s", SC, [keep("go", at("go")), activate("go"), touch("down", 0, kept("go", dx=-3)),
                                touch("up", 0, kept("go"))])
        fake = Fake(Stream.of(["viewtree: end"]), [])
        fake.centre = lambda at, ctx: asked.append(at.text) or (100, 200)
        scenario.play(sc, fake, Path("/x"), Path("/x"), time.monotonic() + 5, False)
        self.assertEqual(asked, ["go"])
        self.assertEqual(fake.sent, ["activate go", "touch down 0 97 200", "touch up 0 100 200", "dump"])
        with self.assertRaisesRegex(Failed, "'gone'"):
            run([touch("down", 0, kept("gone"))], [])

    def test_golden_of_selected_lines(self):
        pattern = r"^displaylist:.*|graphics draw .*"
        log = ["displaylist: a", "I/graphics (    1): graphics draw 1", "I/graphics (    1): graphics other"]
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "d.list"
            path.write_text("displaylist: a\ngraphics draw 1\n")
            run([ends(0), golden("d.list", pattern)], log, out=(), status=0, goldens=Path(d))
            path.write_text("displaylist: b\ngraphics draw 1\n")
            with self.assertRaisesRegex(Failed, r"d\.list differs from the run's lines"):
                run([ends(0), golden("d.list", pattern)], log, out=(), status=0, goldens=Path(d))
            run([ends(0), golden("d.list", pattern)], log, out=(), status=0, goldens=Path(d), update=True)
            self.assertEqual(path.read_text(), "displaylist: a\ngraphics draw 1\n")

    def test_ends_fails_a_class_line_after_the_steps(self):
        with self.assertRaisesRegex(Failed, 'got "nav: b" after the last step'):
            run([expect("nav: a"), ends(0)], ["nav: a", "nav: b"], out=(), status=0)
        run([expect("nav: a"), ends(0)], ["nav: a", "other", "viewtree: end"], out=(), status=0)

    def test_gtk_verbs(self):
        steps = [activate("tap"), insert("name", "hi", (0xFF0D, 36)), insert("name", "x"), gdkkey("down", 0xFF09, 23),
                 state("name"), settle(3000)]
        self.assertIsNone(unsupported(Scenario("s", SC, steps, targets=("gtk",)), GTK))
        self.assertEqual(unsupported(Scenario("s", SC, steps), HEADLESS), "activate isn't on target headless")
        self.assertEqual(run(steps, []), ["activate tap", "insert name hi 65293 36", "insert name x",
                                          "gdkkey down 65289 23 0", "state name", "settle 3000", "dump"])

    def test_wrap(self):
        start = Start(source("keyboard"), "dev/dine/keyboard/KeyboardDialogActivity", wrap=("dbus-run-session", "--"))
        self.assertEqual(appui.command((start,), Path("apks"))[:3],
                         ["dbus-run-session", "--", "./android-translation-layer"])


class SeveralAppsTest(unittest.TestCase):
    def go(self, steps, lines, status=None, start=(SC, SC2), classes=("nav: ",)):
        sent = []
        fake = Fake(Stream.of(lines), sent)
        fake.wait = lambda timeout: status
        sc = Scenario("s", start, steps, lines=classes, targets=("headless-one",))
        self.assertIsNone(unsupported(sc, HEADLESS_ONE))
        scenario.play(sc.for_target(HEADLESS_ONE), fake, Path("/x"), Path("/x"), time.monotonic() + 5, False)
        return sent

    def test_steps_go_to_their_app_and_every_app_closes(self):
        end = "viewtree: end"
        self.assertEqual(self.go([back(), on(2, tap("x")), on(2, dump(name="d")), on(1, minimize())], [end, end, end]),
                         ["@1 back", "@2 tap x", "@2 dump", "@1 minimize", "@1 dump", "@2 dump"])

    def test_a_close_ends_its_app(self):
        self.assertEqual(self.go([on(1, close()), on(1, ends(0))], ["app 1 ended 0", "viewtree: end"]), ["@1 close", "@2 dump"])

    def test_an_end_leaves_the_others(self):
        lines = ["app 2 ended 0", "nav: a", "viewtree: end"]
        self.assertEqual(self.go([on(2, ends(0)), expect("nav: a")], lines), ["@1 dump"])
        self.assertEqual(self.go([expect("nav: a"), on(2, ends(0))], lines), ["@1 dump"])   # read already
        with self.assertRaisesRegex(Failed, "app 2 ended with status 0, want 1"):
            self.go([on(2, ends(1))], lines)
        with self.assertRaisesRegex(Failed, 'got "nav: a", want the end of app 1'):
            self.go([on(1, ends(0))], lines)
        with self.assertRaisesRegex(Failed, "before the end of app 1"):
            self.go([on(1, ends(0))], ["app 2 ended 0"])

    def test_a_failure_waits_for_its_report(self):
        report, end = f"atl: app failed: A05 {SC2.apk.package}: too many", "viewtree: end"
        step = on(2, fails("A05", "too many"))
        for lines in (["app 2 ended 10", report], [report, "app 2 ended 10"]):   # on ios Dine's own line may come first
            self.assertEqual(self.go([step], [*lines, end]), ["@1 dump"])
            # the first layout's dump of the app that ends, before or between the two
            for i in range(len(lines)):
                with self.subTest(dump_at=i):
                    self.assertEqual(self.go([step], [*lines[:i], "viewtree: a.b 0,0 1x1", end, *lines[i:], end]), ["@1 dump"])
        with self.assertRaisesRegex(Failed, "before the report A05 of"):
            self.go([step], ["app 2 ended 10", report.replace(SC2.apk.package, SC.apk.package)])
        with self.assertRaisesRegex(Failed, "want A05 with 'too many'"):
            self.go([step], [f"{report} of them", "app 2 ended 10"])

    def test_an_app_starts_amid_the_steps(self):
        steps = [wait("up"), start(SC2.apk, SC2.activity), on(2, back())]
        self.assertEqual(self.go(steps, ["up", "viewtree: end", "viewtree: end"], start=SC)[1:], ["@2 back", "@1 dump", "@2 dump"])
        sent = []
        with tempfile.TemporaryDirectory() as d:
            session = appui.HeadlessSession.__new__(appui.HeadlessSession)
            session._lock, session._log, session._apks = mock.MagicMock(), open(Path(d) / "log", "wb"), Path("apks")
            session.atl = mock.Mock(send=sent.append)
            session.send(steps[1])
            with self.assertRaisesRegex(Failed, "names no activity"):
                session.send(start(SC2.apk))
            session._log.close()
        self.assertEqual(sent, [f"start {SC2.activity} apks/text.apk"])

    def ios_session(self, *apks):
        session = appui.IosSession.__new__(appui.IosSession)
        session._started, session._control, session._dine = [], mock.Mock(return_value={}), appui.Dine(None)
        for apk in apks:
            session._start(apk, SC.activity, None)
        return session

    def test_each_run_on_the_phone_has_its_own_title(self):
        session = self.ios_session(SC.apk, SC2.apk, SC.apk, SC.apk)
        self.assertEqual([title for _, title in session._started], ["activities", "text", "activities 2", "activities 3"])
        self.assertEqual([session._app(n)[0] for n in (1, 3)], [SC.apk.bundled] * 2)
        first, second = session.ended(1), session.ended(3)
        self.assertTrue(re.match(first, "nav: app ended activities 3"))
        self.assertFalse(re.match(first, "nav: app ended activities 2 3"))
        self.assertTrue(re.match(second, "nav: app ended activities 2 3"))
        with self.assertRaisesRegex(Failed, "app 5 hasn't started"):
            session.ended(5)

    def test_a_runs_end_is_no_other_runs(self):
        """Both runs of an APK are to end alike, and only the first does."""
        ended = self.ios_session(SC.apk, SC.apk).ended
        steps = [on(1, ends(3)), on(2, ends(3)), ends(3)]
        lines = ["nav: app ended activities 3", "nav: app ended activities 2 3"]

        def go(lines):
            fake = Fake(Stream.of(lines), [])
            fake.ended, fake.wait = ended, lambda timeout: 3
            scenario.play(Scenario("s", (SC, SC), steps, targets=("headless-one",)).for_target(HEADLESS_ONE), fake, Path("/x"), Path("/x"),
                          time.monotonic() + 5, False)
        go(lines)
        with self.assertRaisesRegex(Failed, "before the end of app 2"):
            go(lines[:1])

    def test_an_apk_by_version(self):
        newer = scenario.update(SC.apk, 2)
        self.assertEqual((newer.name, newer.version, newer.bundled, newer.package), ("activities-v2", 2, None, SC.apk.package))
        self.assertNotEqual(appui.apk_file(newer, Path("apks")), appui.apk_file(SC.apk, Path("apks")))

    def test_a_start_that_found_no_package_is_reported_by_its_file(self):
        for step, name in ((fails("A11", "x"), SC.apk.file_name), (fails("A10", "x"), SC.apk.file_name),
                           (fails("A01", "x"), SC.apk.package), (ends(0), SC.apk.package)):
            self.assertEqual(SC.apk.reported_for(step.failure), name)

    def test_apps_of_a_tuple_start_together(self):
        self.assertEqual(Scenario("s", (SC, SC2), [back()]).for_target(HEADLESS_ONE).steps, [back()])
        self.assertIn(start(SC2.apk, SC2.activity), Scenario("s", (SC, SC2), [back()]).for_target(IOS).steps)

    def test_every_app_ends(self):
        steps = [on(2, ends(0)), on(1, ends(3)), ends(3)]
        self.assertEqual(self.go(steps, ["app 1 ended 3", "app 2 ended 0"], status=3), [])
        with self.assertRaisesRegex(Failed, "exit status 0, want 3"):
            self.go(steps, ["app 1 ended 3", "app 2 ended 0"], status=0)
        any_status = [on(2, ends(None)), on(1, ends(3)), ends(None)]
        self.assertEqual(self.go(any_status, ["app 1 ended 3", "app 2 ended 9"], status=3), [])

    def test_what_a_target_refuses(self):
        def problem(steps, target=HEADLESS_ONE, start=(SC, SC2), targets=("headless-one", "gtk", "headless", "ios")):
            return unsupported(Scenario("s", start, steps, targets=targets), target)
        self.assertEqual(problem([], HEADLESS), "several apps aren't on target headless")
        again = [on(1, back()), on(1, ends(0)), start(SC.apk, SC.activity), on(2, back())]
        self.assertIsNone(problem(again, IOS, start=SC))
        self.assertEqual(problem([start(SC.apk, SC.activity), on(1, back())], IOS, start=SC),
                         "back for app 1, whose APK has started again: target ios takes an app by its APK")
        self.assertIsNone(problem([], start=(SC, SC)))
        self.assertEqual(problem([], GTK), "several apps aren't on target gtk")
        self.assertEqual(problem([on(1, back())], GTK, start=SC), "on() isn't on target gtk")
        self.assertEqual(problem([on(3, back())]), "on(3, …): the scenario starts 2 apps")
        self.assertEqual(problem([on(1, back())], start=SC), None)
        self.assertEqual(problem([on(2, back())], start=SC), "on(2, …): the scenario starts 1 app")
        self.assertEqual(problem([on(2, away(1))], IOS), "away is no one app's: without on()")
        self.assertEqual(problem([on(2, ends(0)), on(2, back())]), "back for app 2, which has ended")
        self.assertEqual(problem([on(1, ends(0)), back()]), "back for app 1, which has ended")
        self.assertEqual(problem([on(1, ends(0)), on(1, ends(0))]), "ends for app 1, which has ended")
        self.assertEqual(problem([on(1, ends(0)), on(2, ends(0))]),
                         "every app ends: ends(status) has to say how the process does")
        self.assertEqual(problem([], start=(SC, dataclasses.replace(SC2, env={"A": "1"}))),
                         "Start(env=…) is the process's: only the first Start takes it")
        with self.assertRaisesRegex(TypeError, "on\\(\\) takes"):
            on(1, wait("x"))
        self.assertEqual(on(2, only("ios", shows("x"))).item.cmd.app, 2)

    def test_headless_rows_run_on_the_one_process_build_too(self):
        sc = Scenario("s", SC, [only("headless", back()), only("headless-one", minimize())], lines=(only("headless", "a"),))
        self.assertTrue(sc.runs_on(HEADLESS_ONE))
        self.assertIsNone(unsupported(sc, HEADLESS_ONE))
        self.assertEqual(sc.for_target(HEADLESS_ONE).steps, [back(), minimize()])
        self.assertEqual(sc.for_target(HEADLESS_ONE).lines, ("a",))
        self.assertEqual(sc.for_target(HEADLESS).steps, [back()])
        self.assertFalse(dataclasses.replace(sc, one_process=False).runs_on(HEADLESS_ONE))
        self.assertFalse(Scenario("s", SC, [], targets=("gtk", "ios")).runs_on(HEADLESS_ONE))
        self.assertFalse(Scenario("s", SC, [], targets=("headless-one",)).runs_on(HEADLESS))

    def test_command_line(self):
        self.assertEqual(appui.command((dataclasses.replace(SC, back=True), SC2), Path("apks")),
                         ["./android-translation-layer", "-c", "-b", "apks/activities.apk", "-l", SC.activity,
                          "-l", SC2.activity, "apks/text.apk", "-X", "-Xint"])

    def test_the_one_process_run_compiles_against_the_headless_jars(self):
        s = appui.setup(HEADLESS_ONE)
        self.assertEqual((s.build.name, s.java.name), ("dine-atl-headless-one", "dine-atl-headless"))
        self.assertNotEqual(s.apks, appui.setup(HEADLESS).apks)
        rows = {"a:s": Scenario("s", (SC, SC2), [], targets=("headless-one",))}
        with mock.patch.object(appui.apk, "build") as build:
            appui.build_apks(rows, s)
        self.assertEqual({(c.args[0].name, c.kwargs["atl"]) for c in build.call_args_list},
                         {("activities", s.java), ("text", s.java)})

    def test_an_update_is_built_with_its_version_code(self):
        s = appui.setup(HEADLESS_ONE)
        new = scenario.update(SC.apk, 2)
        self.assertEqual((new.name, new.package, new.bundled), ("activities-v2", SC.apk.package, None))
        rows = {"a:s": Scenario("s", SC, [start(new, SC.activity)], targets=("headless-one",))}
        with mock.patch.object(appui.apk, "build") as build:
            appui.build_apks(rows, s)
        self.assertEqual({c.args[1].name: c.kwargs["link_args"] for c in build.call_args_list},
                         {"activities.apk": (), "activities-v2.apk": ("--version-code", "2")})


class IosFormatTest(unittest.TestCase):
    def test_ios_verbs(self):
        steps = [start(source("text"), "dev/dine/text/TextActivity", "text"), on(1, restore()), restore(),
                 declined("Yes"), tap("enter"), drag((195, 650), (195, 250), 300), press("return"), appearance("dark"),
                 activate("PUSH"), insert("name", "hi"), shows("PUSH"), gone("move"), back(), minimize()]
        self.assertIsNone(unsupported(Scenario("s", SC, steps, targets=("ios",)), IOS))
        self.assertEqual(unsupported(Scenario("s", SC, steps[:1]), HEADLESS), "start isn't on target headless")
        sent = []

        class Rec(Fake):
            def send(self, cmd):
                sent.append(cmd)
                return {"labels": [[True, "PUSH"]], "values": [None]} if cmd.verb == "ls" else None
        sc = Scenario("s", SC, steps[:8] + steps[11:12], targets=("ios",))
        scenario.play(sc, Rec(Stream.of(["viewtree: end"] * 2), []), Path("/x"), Path("/x"), time.monotonic() + 5, False)
        self.assertEqual([(c.verb, c.args) for c in sent], [
            ("start", (source("text"), "dev/dine/text/TextActivity", "text")), ("restore", ()),
            ("restore", ()), ("declined", ("Yes",)), ("tap", ("enter",)), ("drag", (195, 650, 195, 250, 300)),
            ("press", ("return",)), ("appearance", ("dark",)), ("ls", ()), ("dump", ()), ("dump", ())])

    def test_a_start_option_ios_lacks_fails_load(self):
        for start_, option in ((Start(SC.apk, SC.activity, dpi=480), "dpi"), (Start(SC.apk, SC.activity, back=True), "back"),
                               (Start(SC.apk, SC.activity, vm_args=("-Xint",)), "vm_args"),
                               (Start(SC.apk, SC.activity, jit=True), "jit"),
                               (Start(SC.apk, SC.activity, wrap=("x", "--")), "wrap")):
            self.assertEqual(unsupported(Scenario("s", start_, [back()], targets=("ios",)), IOS),
                             f"Start({option}=…) isn't on target ios")
        self.assertIsNone(unsupported(Scenario("s", Start(SC.apk, SC.activity, env={"A": "1"}), [back()], targets=("ios",)), IOS))
        self.assertIsNone(unsupported(Scenario("s", Start(SC.apk, SC.activity, vm_args=("-Xint",), wrap=("x", "--")), [back()],
                                               targets=("gtk",)), GTK))

    def test_wait_takes_its_patterns_in_any_order(self):
        run([wait("^b$", "^a$")], ["a", "x", "b"])
        run([wait("^a$", "^a")], ["a"])
        with self.assertRaisesRegex(Failed, "'\\^c\\$'"):
            run([wait("^a$", "^c$")], ["a", "b"])

    def test_gone(self):
        n = [0]

        def ls(cmd):
            if cmd.verb == "ls":
                n[0] += 1
                return {"labels": [[True, "a"]] + ([[True, "move"]] if n[0] < 3 else [])}
        run([gone("move", timeout=2)], [], replies=ls)
        self.assertEqual(n[0], 3)
        with self.assertRaisesRegex(Failed, "'a' still shown within 0.3 s"):
            run([gone("a", timeout=0.3)], [], replies=ls)

    def test_field_reads_the_ios_shape(self):
        ls = lambda cmd: {"labels": [[True, "name"], [True, "notes"]], "values": ["hi", None]} if cmd.verb == "ls" else None
        run([field("name", "hi"), field("notes", "")], [], replies=ls)
        with self.assertRaisesRegex(Failed, "the field 'name' doesn't read 'ho'"):
            run([field("name", "ho", timeout=0.3)], [], replies=ls)

    def test_bundled_paths(self):
        self.assertEqual([a.bundled for a in (source("text"), third_party("demo_app.apk"), package_fixture("driver"))],
                         ["dev/text.apk", "dev/demo_app.apk", "dev/package/driver.apk"])

    def test_target_faults_are_allowable(self):
        lines = ["atl: no VM: why"]
        self.assertEqual(faults(lines, extra=("atl: no VM",)), lines[0])
        self.assertIsNone(faults(lines, allow=("no VM",), extra=("atl: no VM",)))
        self.assertIsNone(faults(lines))

    def test_line_timeout(self):
        sc = Scenario("s", SC, [expect("nav: a")], lines=("nav: ",))
        t = time.monotonic()
        with self.assertRaisesRegex(Failed, "went quiet"):
            scenario.play(sc, Fake(Stream.of([], close=False), []), Path("/x"), Path("/x"), time.monotonic() + 5, False,
                          line_timeout=0.3)
        self.assertLess(time.monotonic() - t, 2)

    def test_run_row_takes_the_targets_timeout(self):
        class Session(Fake):
            def __init__(self, sc, work, apk_file, build):
                super().__init__(Stream(), [])
                self.on = True
                threading.Thread(target=self.chatter, daemon=True).start()
            lines = []

            def chatter(self):
                while self.on:
                    self.stream.feed("other")
                    time.sleep(0.05)

            def stop(self):
                self.on = False

        slow = Target("slow", "x", frozenset({"dump"}), timeout=0.5)
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(appui.SESSIONS, {"slow": Session}):
            t = time.monotonic()
            name, status, problem = appui.run_row("a:s", Scenario("s", SC, [wait("never")], targets=("slow",)), slow,
                                                       Path(d) / "w", Path("x.apk"), Path(d), False)
        self.assertEqual((status, time.monotonic() - t < 3), ("timeout", True))

    def test_run_row_applies_the_targets_faults(self):
        class Session(Fake):
            lines = ["atl: no VM", "viewtree: end"]

            def __init__(self, sc, work, apk_file, build):
                super().__init__(Stream.of(self.lines), [])

            def stop(self):
                return None

        phone = Target("phone", "x", frozenset({"dump"}), faults=("atl: no VM",))
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(appui.SESSIONS, {"phone": Session}):
            name, status, problem = appui.run_row("a:s", Scenario("s", SC, [], targets=("phone",)), phone,
                                                       Path(d) / "w", Path("x.apk"), Path(d), False)
        self.assertEqual(status, "fail")
        self.assertIn("in the log: atl: no VM", problem)


class FakePhone(appui.iosdrive.Phone):
    """A phone whose debug-server events file the test writes."""
    subsystem = "dev.dine.Dine"
    out = staticmethod(lambda text: None)

    def __init__(self, d: Path):
        self.events = d / "events.jsonl"
        self.events.write_text("")
        self.trips = []
        self.seq, self.is_dead = 0, False

    def write(self, text: str, pid: int = 42, src: str = "syslog", kind: str = "line") -> None:
        self.seq += 1
        ev = {"seq": self.seq, "src": src, "kind": kind, "text": text, **({"data": {"pid": pid}} if pid else {})}
        with open(self.events, "a") as f:
            f.write(json.dumps(ev) + "\n")

    def app(self, line: str, pid: int = 42) -> None:
        self.write(f"Notice dev.dine.Dine/art: {line}", pid)

    def launch(self, control, env, note):
        return 42, self.seq

    def alive(self, pid):
        return not self.is_dead

    def stacks(self, path):
        path.write_text("thread #1\n")

    def away(self, seconds):
        self.trips.append(seconds)
        if seconds < 0:
            raise DineError("no launch")


QUICK_IOS = dataclasses.replace(IOS, timeout=10, line_timeout=0.5)


class PhoneTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.phone = FakePhone(self.dir)
        self.sent, self.asked = [], []
        self.ls = {"labels": [[False, "PUSH"], [True, "PUSH"], [True, "name"]], "values": [None, None, "hi"],
                   "frames": [[0, 0, 10, 10], [10, 20, 100, 40], [0, 100, 50, 20]]}
        self.result = True
        self.settles, self.settled_at = iter(()), []
        self.front, self.windows = "dev/activities.apk", []

        def control(line, timeout=10):
            self.sent.append(line)
            if line == "settled":
                self.settled_at.append(len(self.asked))
                return {"ok": True, "settled": next(self.settles, True)}
            if line == "windows":
                return {"ok": True, "windows": self.windows}
            if line == "apps":
                return {"ok": True, "apps": [{"apk": a, "name": a, "front": a == self.front}
                                             for a in ("dev/activities.apk", "dev/text.apk")]}
            if line.startswith("dump"):
                self.phone.app("viewtree: end")
                self.phone.app("artbridge: dump done")
            return {"ok": True}

        def request(line, timeout=10):
            self.asked.append(line)
            if line == "ls":
                return self.ls
            if line == "windows":
                return {"windows": [{"frame": [0, 0, 390, 844]}]}
            if line.startswith("settle"):
                return {**self.ls, "ran": True, "settled": True, "result": self.result}
            return {"ok": True}
        for patch in (mock.patch.object(appui, "END_GRACE", 0.3),
                      mock.patch.object(appui.IosSession, "phone", self.phone),
                      mock.patch.object(appui.IosSession, "control", staticmethod(control)),
                      mock.patch.object(appui.IosSession, "request", staticmethod(request))):
            patch.start()
            self.addCleanup(patch.stop)

    def tearDown(self):
        self.tmp.cleanup()

    def row(self, steps, classes=(tag("nav"),), start=None, work="w", target=QUICK_IOS, **kw):
        sc = Scenario("s", start or Start(source("activities"), "dev/dine/activities/MainActivity", env={"A": "1"}), steps,
                      lines=classes, targets=("ios",), **kw)
        return appui.run_row("a:s", sc, target, self.dir / work, Path("x.apk"), self.dir, False)


class IosSessionTest(PhoneTest):
    def test_starts_its_apk_through_the_control(self):
        self.assertEqual(self.row([]), ("a:s", "pass", None))
        self.assertEqual(json.loads(self.sent[0].removeprefix("start ")),
                         {"apk": "dev/activities.apk", "activity": "dev/dine/activities/MainActivity", "title": "activities"})
        self.assertEqual(self.sent[1:], ["dump"])

    def test_reads_the_launched_pids_lines_of_its_subsystem(self):
        self.phone.app("I/nav     (1): nav: old")   # before the launch's seq
        phone, after = self.phone, self.phone.seq
        phone.launch = lambda control, env, note: (42, after)
        phone.app("I/nav     (1): nav: other pid", pid=41)
        phone.write("Notice com.apple.UIKit/x: I/nav     (1): nav: uikit")
        phone.app("I/nav     (1): nav: A onCreate")
        self.assertEqual(self.row([expect("nav: A onCreate")]), ("a:s", "pass", None))
        for line in ("nav: old", "nav: other pid", "nav: uikit"):
            name, status, problem = self.row([expect(line)], work=f"w-{line}")
            self.assertEqual(status, "fail", line)

    def test_system_verbs_and_restore(self):
        self.row([back(), minimize(), restore(), go_on_waiting(), close()])
        self.assertEqual(self.sent[1:], ["back", "minimize", "restore", "wait", "close", "dump"])

    def test_verbs_name_their_app(self):
        self.assertEqual(self.row([minimize(), start(source("text"), "a/B", "t"), on(2, minimize()), on(1, restore()),
                                   on(2, dump())])[1], "pass")
        self.assertEqual(self.sent[1], "minimize dev/activities.apk")
        self.assertEqual(self.sent[2], "settled")   # the start waits for the first app's container to go
        self.assertEqual(json.loads(self.sent[3].removeprefix("start ")),
                         {"apk": "dev/text.apk", "activity": "a/B", "title": "t"})
        self.assertEqual(self.sent[4:], ["minimize dev/text.apk", "restore dev/activities.apk", "dump dev/text.apk",
                                         "dump dev/activities.apk", "dump dev/text.apk"])

    def test_input_for_an_app_that_isnt_in_front_fails_the_row(self):
        self.front = "dev/text.apk"
        steps = [minimize(), start(source("text"))]
        self.assertEqual(self.row([*steps, on(2, activate("PUSH"))])[1], "pass")
        self.asked.clear()
        name, status, problem = self.row([*steps, on(1, activate("PUSH"))], work="w2")
        self.assertIn("activate for app 1, dev/activities.apk, but dev/text.apk is in front", problem)
        self.assertEqual(self.asked, [])
        name, status, problem = self.row([on(2, minimize()), start(source("text"))], work="w3")
        self.assertIn("app 2 hasn't started", problem)

    def test_dines_own_window_takes_a_tap_with_no_app_in_front(self):
        self.front = None
        self.ls = {"labels": [[True, "Cerrar"], [True, "Esperar"]], "frames": [[10, 20, 100, 40], [200, 20, 100, 40]]}
        self.windows = [{"code": "A07", "buttons": ["Cerrar", "Esperar"]}]
        ask = appui.IosSession.request

        def request(line, timeout=10):
            if line.startswith("gesture"):
                self.phone.app("window: none open")
            return ask(line, timeout)
        steps = [minimize(), start(source("text"))]
        with mock.patch.object(appui.IosSession, "request", staticmethod(request)):
            self.assertEqual(self.row([*steps, *close_window()]), ("a:s", "pass", None))
        self.assertEqual([a for a in self.asked if a.startswith("gesture")], [uidrive.client.gesture_line([[(60, 40, 0), (60, 40, 60)]])])
        self.assertIn("no app is in front", self.row([*steps, on(2, tap("Cerrar"))], work="w2")[2])
        self.windows = []
        self.assertIn("no window of Dine's is open", self.row([*steps, *close_window()], work="w3")[2])

    def test_several_starts_go_home_one_after_another(self):
        def control(line, timeout=10):
            self.sent.append(line)
            if line.startswith("start"):
                self.phone.app("I/Activity(1): - onResume - yay!")
            if line.startswith("minimize"):
                self.phone.app("nav: container dismissed home")
                self.phone.app("I/Activity(1): - onStop - yay!")
            if line.startswith("dump"):
                self.phone.app("viewtree: end")
                self.phone.app("artbridge: dump done")
            return {"ok": True, "settled": True}
        with mock.patch.object(appui.IosSession, "control", staticmethod(control)):
            self.assertEqual(self.row([], start=(SC, SC2)), ("a:s", "pass", None))
        self.assertEqual([l.split(" {")[0] for l in self.sent],
                         ["start", "minimize dev/activities.apk", "settled", "start", "dump dev/activities.apk", "dump dev/text.apk"])

    def test_an_apps_end_is_read_by_its_name(self):
        steps = [minimize(), start(source("text"), None, "t"), on(1, ends(0))]
        for line, problem in (("nav: app ended activities 0", None), ("nav: app ended activities 10", "app 1 ended with status 10, want 0"),
                              ("nav: app ended t 0", "before the end of app 1")):
            starts = []
            def control(sent, timeout=10):
                if sent.startswith("start"):
                    starts.append(sent)
                    if len(starts) == 2:
                        self.phone.app(line)
                if sent.startswith("dump"):
                    self.phone.app("viewtree: end")
                    self.phone.app("artbridge: dump done")
                return {"ok": True, "settled": True}
            with self.subTest(line), mock.patch.object(appui.IosSession, "control", staticmethod(control)):
                got = self.row(steps, work=f"w-{line}")
                self.assertEqual(got[1], "fail" if problem else "pass", got)
                self.assertIn(problem or "", got[2] or "")

    def test_away(self):
        self.assertEqual(self.row([away(12)]), ("a:s", "pass", None))
        self.assertEqual(self.phone.trips, [12])
        name, status, problem = self.row([away(-1)], work="w2")
        self.assertEqual((status, problem.split(" (log")[0]), ("fail", "away: no launch"))

    def test_activate_picks_the_exact_element(self):
        self.row([activate("PUSH"), insert("name", "x"), tap("PUSH")])
        self.assertIn('activate 1 "PUSH"', self.asked)
        self.assertIn('insert 2 ["name", "x"]', self.asked)
        self.assertIn(uidrive.client.gesture_line([[(60, 40, 0), (60, 40, 60)]]), self.asked)
        name, status, problem = self.row([activate("PUS")], work="w2")
        self.assertIn("no 'PUS' on screen", problem)

    def test_real_input_waits_for_a_settled_screen(self):
        for step, sent in ((tap("PUSH"), uidrive.client.gesture_line([[(60, 40, 0), (60, 40, 60)]])),
                           (drag((1, 2), (3, 4), 50), uidrive.client.gesture_line([[(1, 2, 0), (3, 4, 50)]])),
                           (press("return"), f"key down {uidrive.client.KEYS['return']}")):
            self.sent, self.asked, self.settled_at = [], [], []
            self.settles = iter([False, False])
            self.assertEqual(self.row([step], work=f"w-{step.verb}")[1], "pass", step.verb)
            self.assertEqual(self.sent.count("settled"), 3, step.verb)
            self.assertGreaterEqual(self.asked.index(sent), self.settled_at[-1], step.verb)
        self.settles = iter(lambda: False, True)
        with mock.patch.object(appui.iosdrive, "SETTLES", 0.2):
            name, status, problem = self.row([tap("PUSH")], work="w-never")
        self.assertIn("a present or dismiss still ran", problem)

    def test_an_unsent_agent_request_is_sent_again_once(self):
        request = appui.IosSession.request
        fails = {"n": 1}

        def flaky(line, timeout=10):
            if line == "ls" and fails["n"]:
                fails["n"] -= 1
                raise appui.agent.AgentUnreachable("no usbmux connection to the app within 10s")
            return request(line, timeout)
        with mock.patch.object(appui.IosSession, "request", staticmethod(flaky)):
            self.assertEqual(self.row([activate("PUSH")])[1], "pass")
            self.assertEqual(self.asked.count("ls"), 1)
            fails["n"] = 2
            with self.assertRaisesRegex(appui.iosdrive.Abort, "twice"):
                self.row([activate("PUSH")], work="w2")

    def failing(self, verb, *errors):
        """The control, whose first replies to `verb` are these errors."""
        control, left = appui.IosSession.control, list(errors)

        def fails(line, timeout=10):
            if line.split(" ", 1)[0] == verb and left:
                raise left.pop(0)
            return control(line, timeout)
        return mock.patch.object(appui.IosSession, "control", staticmethod(fails))

    def test_an_unsent_control_request_is_sent_again_once(self):
        unsent = appui.iosdrive.Unsent("no usbmux connection to Dine's control within 10 s")
        for verb, step in (("back", back()), ("settled", tap("PUSH"))):
            with self.subTest(verb), self.failing(verb, unsent):
                self.sent = []
                self.assertEqual(self.row([step], work=f"w-{verb}")[1], "pass")
                self.assertEqual(self.sent.count(verb), 1)
                self.assertIn(f"\n# {unsent}: `{verb}` once more\n", (self.dir / f"w-{verb}/log").read_text())
            with self.subTest(verb, twice=True), self.failing(verb, unsent, unsent):
                with self.assertRaisesRegex(appui.iosdrive.Abort, f"`{verb}`: no usbmux .*, twice"):
                    self.row([step], work=f"w2-{verb}")

    def test_an_unsent_start_goes_to_the_same_dine(self):
        self.phone.launch = mock.Mock(return_value=(42, 0))
        unsent = appui.iosdrive.Unsent("no usbmux connection")
        with self.failing("start", unsent):
            self.assertEqual(self.row([])[1], "pass")
        self.assertEqual(self.phone.launch.call_count, 1)
        with self.failing("start", unsent, unsent):
            self.assertEqual(self.row([], work="w2")[1], "pass")
        self.assertEqual(self.phone.launch.call_count, 3)

    def test_a_control_request_without_a_reply_fails_the_row_and_leaves_the_stacks(self):
        with self.failing("back", appui.iosdrive.NoReply("Dine's control didn't answer `back` within 10 s")):
            name, status, problem = self.row([back()])
        self.assertEqual(status, "fail")
        self.assertIn("didn't answer `back` within 10 s", problem)
        self.assertEqual((self.dir / "w/stacks-42").read_text(), "thread #1\n")
        self.assertIn(f"every thread's stack goes to {self.dir / 'w/stacks-42'}", (self.dir / "w/log").read_text())
        self.assertNotIn("back", self.sent)

    def test_declined(self):
        self.result = False
        self.assertEqual(self.row([declined("PUSH")])[1], "pass")
        self.assertIn("'PUSH' declined the activation", self.row([activate("PUSH")], work="w2")[2])
        self.result = True
        self.assertIn("took the activation, want it declined", self.row([declined("PUSH")], work="w3")[2])

    def test_ends_after_the_last_app(self):
        def control(line, timeout=10):
            self.sent.append(line)
            if line.startswith("start") and len(self.sent) == 3:
                self.phone.app("nav: app ending activities")   # the first app ends, the second runs
                self.phone.app("nav: app ended activities 0")
                self.phone.app("nav: container dismissed exit")
                time.sleep(0.2)
                self.phone.app("I/nav     (1): nav: second")
                self.phone.app("nav: app ending text")
                self.phone.app("nav: app ended text 3")
                self.phone.app("nav: container dismissed exit")
            return {"ok": True, "settled": True}
        with mock.patch.object(appui.IosSession, "control", staticmethod(control)):
            t = time.monotonic()
            self.assertEqual(self.row([start(source("text")), expect("nav: second"), ends(3)]),
                             ("a:s", "pass", None))
            self.assertLess(time.monotonic() - t, 1.5)

    def test_ends_two_seconds_after_the_end_without_a_container(self):
        def control(line, timeout=10):
            self.sent.append(line)
            self.phone.app("nav: app ending activities")
            self.phone.app("nav: app ended activities 0")
            return {"ok": True}
        with mock.patch.object(appui.IosSession, "control", staticmethod(control)):
            t = time.monotonic()
            self.assertEqual(self.row([ends(0)], target=dataclasses.replace(QUICK_IOS, line_timeout=3)), ("a:s", "pass", None))
            self.assertGreater(time.monotonic() - t, 1.5)

    def test_ends_with_a_container_that_went_before(self):
        def control(line, timeout=10):
            self.sent.append(line)
            for text in ("nav: app ending activities", "nav: container dismissed exit", "nav: app ended activities 0"):
                self.phone.app(text)
            return {"ok": True}
        with mock.patch.object(appui.IosSession, "control", staticmethod(control)):
            t = time.monotonic()
            self.assertEqual(self.row([ends(0)]), ("a:s", "pass", None))
            self.assertLess(time.monotonic() - t, 1.9)   # END_GRACE, not the 2 s for a container

    def test_a_dine_that_died_ended_the_row(self):
        self.phone.is_dead = True
        name, status, problem = self.row([])
        self.assertIn("Dine's process is gone", problem)

    def test_uikit_lines_reach_the_faults(self):
        def control(line, timeout=10):
            self.sent.append(line)
            if line.startswith("start"):
                self.phone.write("Fault com.apple.SwiftUI/x: Update NavigationRequestObserver tried to update multiple "
                                 "times per frame: the navigation stack will not be updated")
            if line == "dump":
                self.phone.app("viewtree: end")
                self.phone.app("artbridge: dump done")
            return {"ok": True}
        with mock.patch.object(appui.IosSession, "control", staticmethod(control)):
            name, status, problem = self.row([])
        self.assertEqual(status, "fail")
        self.assertIn("the navigation stack will not be updated", problem)

    def test_a_dine_that_died_after_its_app_ended_fails_the_row(self):
        def control(line, timeout=10):
            self.sent.append(line)
            self.phone.app("nav: app ending activities")
            self.phone.app("nav: app ended activities 0")
            self.phone.app("nav: container dismissed exit")
            self.phone.is_dead = True
            return {"ok": True}
        with mock.patch.object(appui.IosSession, "control", staticmethod(control)):
            name, status, problem = self.row([ends(0)])
        self.assertEqual(status, "fail")
        self.assertIn("Dine's process is gone", problem)

    def test_lines_after_the_end_reach_the_faults(self):
        def control(line, timeout=10):
            self.sent.append(line)
            self.phone.app("nav: app ending activities")
            self.phone.app("nav: app ended activities 0")
            self.phone.app("nav: container dismissed exit")
            threading.Timer(0.1, self.phone.app, ("Runtime aborting...",)).start()
            return {"ok": True}
        with mock.patch.object(appui.IosSession, "control", staticmethod(control)):
            name, status, problem = self.row([ends(0)])
        self.assertEqual(status, "fail")
        self.assertIn("Runtime aborting", problem)

    def test_the_closing_dump_reads_to_its_own_end(self):
        # a first layout's dump ends alike: the lines before the sent dump's still reach the faults
        def control(line, timeout=10):
            self.sent.append(line)
            if line.startswith("start"):
                self.phone.app("I/nav     (1): nav: A onResume")
                self.phone.app("viewtree: end")
            if line == "dump":
                def later():
                    for text in ("I/nav     (1): nav: bad", "viewtree: end", "artbridge: dump done"):
                        self.phone.app(text)
                threading.Timer(0.3, later).start()
            return {"ok": True}
        with mock.patch.object(appui.IosSession, "control", staticmethod(control)):
            name, status, problem = self.row([wait("nav: A onResume")], forbid=("nav: bad",))
        self.assertEqual(status, "fail")
        self.assertIn("nav: bad", problem)

    def test_a_dump_whose_end_never_comes_fails_the_row(self):
        def control(line, timeout=10):
            self.sent.append(line)
            return {"ok": True}
        with (mock.patch.object(appui.IosSession, "control", staticmethod(control)),
              mock.patch.object(appui, "DUMP_ARRIVES", 0.3)):
            name, status, problem = self.row([])
        self.assertIn("didn't reach the syslog", problem)

    def test_a_refused_first_start_fails_the_row(self):
        def control(line, timeout=10):
            raise CmdError("usage: start {…}")
        with mock.patch.object(appui.IosSession, "control", staticmethod(control)):
            name, status, problem = self.row([])
        self.assertEqual(status, "fail")
        self.assertIn("usage: start", problem)

    def first_start(self, raised, work):
        launches, said = [], []
        self.phone.launch = lambda control, env, note: launches.append(1) or (42, self.phone.seq)
        self.phone.out = said.append

        def control(line, timeout=10):
            self.phone.app("dies")
            raise raised
        with (mock.patch.object(appui.IosSession, "control", staticmethod(control)),
              mock.patch.object(appui.iosdrive.Run, "GONE_GRACE", 0.3)):
            try:
                return self.row([], work=work), len(launches), said
            except appui.iosdrive.Abort as e:
                return e, len(launches), said

    def test_an_unsent_first_start_relaunches_once_then_aborts(self):
        ended, launches, said = self.first_start(appui.iosdrive.Unsent("no usbmux connection"), "w")
        self.assertRegex(str(ended), "no usbmux connection, twice")
        self.assertEqual(launches, 2)
        self.assertRegex("".join(said), "launched once more: Dine pid 42 never got its first request: no usbmux connection")
        self.assertIn("launched once more", (self.dir / "w/log").read_text())

    def test_an_unanswered_first_start_fails_the_row_with_what_dine_logged(self):
        for name, raised in (("down", appui.iosdrive.Down("no answer to `start`")),
                             ("silent", appui.iosdrive.NoReply("no answer to `start`"))):
            with self.subTest(name):
                (_, status, problem), launches, said = self.first_start(raised, name)
                self.assertEqual((status, launches, said), ("fail", 1, []))
                self.assertIn("no answer to `start`", problem)
                self.assertIn("dies", (self.dir / name / "log").read_text())

    def test_a_run_whose_phone_went_away_stops_ungraded(self):
        def gone(*_):
            raise appui.iosdrive.Abort("the phone's process list failed: tunneld has no device")
        self.phone.alive = self.phone.end = gone   # main's cleanup fails as the row did
        sc = Scenario("s", SC, [], targets=("ios",))
        with (mock.patch.object(appui, "load", lambda suite: {"a:s": sc}),
              mock.patch.object(appui, "OUT", self.dir),
              mock.patch.object(appui, "stop_on_signals", lambda: None),
              mock.patch.object(appui.iosdrive, "Phone", lambda: self.phone),
              mock.patch("sys.argv", ["appui.py", "--ios"])):
            self.assertEqual(appui.main(), 2)

    def test_the_captures_end_ends_the_row(self):
        def control(line, timeout=10):
            self.sent.append(line)
            self.phone.write("syslog capture ended (exit 1)", pid=0, src="event", kind="syslog-ended")
            return {"ok": True}
        made = []

        class Kept(appui.IosSession):   # held here, the session's log can't close by collection
            def __init__(self, *args):
                made.append(self)
                super().__init__(*args)
        with (mock.patch.object(appui.IosSession, "control", staticmethod(control)),
              mock.patch.dict(appui.SESSIONS, {"ios": Kept})):
            with self.assertRaisesRegex(appui.iosdrive.Abort, r"syslog capture ended \(exit 1\)"):
                self.row([expect("nav: never")])
        self.assertTrue(made[0]._log.closed)


class SharedDineTest(PhoneTest):
    def setUp(self):
        super().setUp()
        self.launches = 0
        launch = self.phone.launch

        def counted(control, env, note):
            self.launches += 1
            return launch(control, env, note)
        self.phone.launch = counted
        self.resets = iter(())
        self.lost_marks = 0
        self.say = lambda text: None
        for patch in (mock.patch.object(appui, "MARK_ARRIVES", 0.4), mock.patch.object(appui.iosdrive.Run, "GONE_GRACE", 0.1)):
            patch.start()
            self.addCleanup(patch.stop)

    def leaves(self, line):
        """The control's answer to a row's end, None for another line."""
        if line == "reset":
            self.sent.append(line)
            for text in next(self.resets, ()):
                if isinstance(text, Exception):
                    raise text
                self.phone.app(text)
            return {"ok": True, "footprint": 7 << 20}
        if line.startswith("mark "):
            self.sent.append(line)
            if self.lost_marks:
                self.lost_marks -= 1
            else:
                self.phone.app(f"artbridge: mark {json.loads(line[5:])['id']}")
            return {"ok": True}

    def shared(self, rows, fresh=False, known=()):
        control = appui.IosSession.control
        with mock.patch.object(appui.IosSession, "control", staticmethod(lambda line, timeout=10: self.leaves(line) or control(line, timeout))):
            return self.run_shared(rows, fresh, known)

    def run_shared(self, rows, fresh=False, known=()):
        (self.dir / "runs").mkdir(exist_ok=True)
        def play(name, sc, work, dine):
            return appui.run_row(name, sc, QUICK_IOS, work, Path("x.apk"), self.dir, False, dine)
        done = appui.run_phone(rows, play, self.dir / "runs", fresh, known, self.say)
        return {name: (status, problem) for name, status, problem in done}

    def sc(self, steps=(), **kw):
        return Scenario("s", Start(source("activities"), "a/B", env=kw.pop("env", {})), list(steps), lines=(tag("nav"),),
                        targets=("ios",), **kw)

    def test_rows_share_a_launch_and_leave_it_clean(self):
        self.assertEqual(self.shared({"a:1": self.sc(), "a:2": self.sc()}), {"a:1": ("pass", None), "a:2": ("pass", None)})
        self.assertEqual(self.launches, 1)
        self.assertEqual([l.split(" ")[0] for l in self.sent], ["start", "dump", "reset", "mark"] * 2)
        self.assertRegex((self.dir / "runs/rows.tsv").read_text(), r"(?m)^a:2\tpass\t[\d.]+\t1\t2\t7\t$")

    def test_variables_own_processes_and_timed_areas_part_them(self):
        rows = {"a:1": self.sc(), "a:2": self.sc(), "a:3": self.sc(env={"A": "1"}), "a:4": self.sc(own_process=True),
                "media:1": self.sc(), "graphics:1": self.sc()}
        self.assertEqual(appui.dine_groups(rows, False), [["a:1", "a:2"], ["a:3"], ["a:4"], ["graphics:1", "media:1"]])
        self.assertEqual(len(appui.dine_groups(rows, True)), 6)
        self.assertEqual(self.shared({"a:1": self.sc(), "a:2": self.sc()}, fresh=True)["a:2"], ("pass", None))
        self.assertEqual((self.launches, self.sent.count("reset")), (2, 0))

    def test_what_the_reset_logs_is_the_row_befores(self):
        self.resets = iter([["\tat a.B.c(B.java:1)"]])
        done = self.shared({"a:1": self.sc(), "a:2": self.sc()})
        self.assertIn("in the log: \tat a.B.c", done["a:1"][1])
        self.assertIn("fails shared, passes alone", done["a:1"][1])
        self.assertEqual(done["a:2"], ("pass", None))

    def test_a_row_that_fails_alone_too_says_so(self):
        done = self.shared({"a:1": self.sc([expect("nav: never")]), "a:2": self.sc()})
        self.assertRegex(done["a:1"][1], r"fails alone too: .*/alone/a-1/log")
        self.assertEqual((done["a:1"][0], done["a:2"], self.launches), ("fail", ("pass", None), 2))

    def test_a_row_known_to_fail_runs_once(self):
        done = self.shared({"a:1": self.sc([expect("nav: never")]), "a:2": self.sc()}, known={"a:1"})
        self.assertNotIn("alone", done["a:1"][1])
        self.assertEqual((done["a:1"][0], done["a:2"], self.launches), ("fail", ("pass", None), 1))

    def test_a_dine_that_wont_do_is_left(self):
        left = 'atl: the thread "x" of dev.dine.a is left over'
        for name, resets in (("refused", [[CmdError("after 10 s: a")]]), ("left over", [[left]])):
            with self.subTest(name):
                self.launches, self.resets = 0, iter(resets)
                (self.dir / "runs").rename(self.dir / f"runs-{name}") if (self.dir / "runs").exists() else None
                self.assertEqual({s for s, _ in self.shared({"a:1": self.sc(), "a:2": self.sc()}).values()}, {"pass"})
                self.assertEqual(self.launches, 2)

    def test_a_lost_mark_is_asked_for_again(self):
        self.lost_marks = appui.MARK_ASKS - 1
        self.shared({"a:1": self.sc(), "a:2": self.sc()})
        self.assertEqual((self.launches, self.sent.count("mark " + json.dumps({"id": 1}))), (1, 1))

    def test_marks_that_never_come_leave_the_dine(self):
        self.lost_marks = appui.MARK_ASKS
        self.assertEqual({s for s, _ in self.shared({"a:1": self.sc(), "a:2": self.sc()}).values()}, {"pass"})
        self.assertEqual(self.launches, 2)

    def test_a_dine_is_renewed_after_so_many_starts(self):
        with mock.patch.object(appui, "RENEW", 2):
            self.shared({f"a:{n}": self.sc() for n in range(3)})
        self.assertEqual(self.launches, 2)

    def dying(self, after):
        """The phone, whose first Dine dies right after that row was graded."""
        launch = self.phone.launch

        def relaunched(*args):
            self.phone.is_dead = False
            return launch(*args)

        def say(text):
            if f" {after}: pass" in text and self.launches == 1:
                self.phone.app("Runtime aborting...")
                self.phone.is_dead = True
        self.say, self.phone.launch = say, relaunched

    def test_a_death_between_rows_is_the_row_befores(self):
        self.dying("a:1")
        done = self.shared({"a:1": self.sc(), "a:2": self.sc()})
        self.assertRegex(done["a:1"][1], r"^Dine died after the row; it logged: Runtime aborting...\n  fails shared, passes alone$")
        self.assertRegex((self.dir / "runs/rows.tsv").read_text(), r"(?m)^a:1\tfail\t")
        self.assertEqual((done["a:1"][0], done["a:2"]), ("fail", ("pass", None)))

    def test_a_death_after_the_last_row_is_its(self):
        self.dying("a:2")
        done = self.shared({"a:1": self.sc(), "a:2": self.sc()})
        self.assertEqual((done["a:1"], done["a:2"][0]), (("pass", None), "fail"))

    def test_a_dine_that_dies_in_a_reset_fails_that_row(self):
        def dies(line, leaves=self.leaves):
            if line == "reset" and self.launches == 1:
                self.phone.is_dead = True
                raise appui.iosdrive.Down("Dine's control didn't answer `reset`")
            return leaves(line)
        self.leaves = dies
        launch = self.phone.launch
        self.phone.launch = lambda *args: (setattr(self.phone, "is_dead", False), launch(*args))[1]
        done = self.shared({"a:1": self.sc(), "a:2": self.sc()})
        self.assertRegex(done["a:1"][1], r"^Dine's process is gone \(log: \S+\)\n  fails shared, passes alone$")
        self.assertEqual(done["a:2"], ("pass", None))

    def test_a_death_that_a_stalled_link_hides_is_the_row_befores(self):
        control, starts, launch = appui.IosSession.control, [], self.phone.launch

        def stalls(line, timeout=10):
            if line.startswith("start"):
                starts.append(line)
                if len(starts) in (2, 3):
                    if not self.phone.is_dead:
                        self.phone.app("Runtime aborting...")
                    self.phone.is_dead = True
                    raise appui.iosdrive.Unsent("no usbmux connection")
            return control(line, timeout)
        self.phone.launch = lambda *args: (setattr(self.phone, "is_dead", False), launch(*args))[1]
        with mock.patch.object(appui.IosSession, "control", staticmethod(stalls)):
            done = self.shared({"a:1": self.sc(), "a:2": self.sc()})
        self.assertRegex(done["a:1"][1], r"^Dine died after the row; it logged: Runtime aborting...\n  fails shared, passes alone$")
        self.assertEqual((done["a:1"][0], done["a:2"]), ("fail", ("pass", None)))

    def test_lines_after_the_last_mark_was_given_up_count(self):
        self.lost_marks = appui.MARK_ASKS
        self.say = lambda text: self.phone.app("Runtime aborting...") if " a:1: pass" in text else None
        done = self.shared({"a:1": self.sc(), "a:2": self.sc()})
        self.assertIn("in the log after the row: Runtime aborting", done["a:1"][1])
        self.assertEqual(done["a:2"], ("pass", None))

    def test_a_refused_start_leaves_the_dine(self):
        control, starts = appui.IosSession.control, []

        def refuses(line, timeout=10):
            if line.startswith("start"):
                starts.append(line)
                if len(starts) == 2:
                    self.phone.app("atl: no such app")
                    time.sleep(0.3)   # the reader takes it in
                    raise CmdError("dev/x.apk is in front: minimize it first")
            return control(line, timeout)
        with mock.patch.object(appui.IosSession, "control", staticmethod(refuses)):
            done = self.shared({f"a:{n}": self.sc() for n in (1, 2, 3)})
        self.assertEqual([s for s, _ in done.values()], ["pass", "fail", "pass"])
        self.assertEqual(self.launches, 3)   # one for the third row, one for the second alone
        self.assertIn("atl: no such app", (self.dir / "runs/a-2/log").read_text())

    def test_an_unsent_start_is_no_death(self):
        unsent = appui.iosdrive.Unsent("no usbmux connection")
        control, starts = appui.IosSession.control, []

        def stalls(line, timeout=10):
            if line.startswith("start"):
                starts.append(line)
                if len(starts) in (2, 3):
                    raise unsent
            return control(line, timeout)
        with mock.patch.object(appui.IosSession, "control", staticmethod(stalls)):
            done = self.shared({"a:1": self.sc(), "a:2": self.sc()})
        self.assertEqual((done, self.launches), ({"a:1": ("pass", None), "a:2": ("pass", None)}, 2))


class SpawnFailTest(unittest.TestCase):
    def test_a_failed_spawn_leaves_no_open_log_and_no_socket_dir(self):
        made = []

        class Kept(appui.GtkSession):   # held here, the log can't close by collection
            def __init__(self, *args):
                made.append(self)
                super().__init__(*args)
        with (tempfile.TemporaryDirectory() as d,
              mock.patch.object(appui.common, "spawn", side_effect=OSError("no binary")),
              self.assertRaisesRegex(OSError, "no binary")):
            Kept(Scenario("s", SC, [], targets=("gtk",)), Path(d), Path(d) / "x.apk", Path(d))
        self.assertTrue(made[0]._log.closed)
        self.assertFalse(made[0].dir.exists())


class SuiteTest(unittest.TestCase):
    def test_every_row_loads_on_each_of_its_targets(self):
        rows = appui.load(appui.SUITE)
        for name, sc in rows.items():
            for t in filter(sc.runs_on, scenario.TARGETS.values()):
                with self.subTest(name, target=t.name):
                    self.assertIsNone(unsupported(sc.run(1) if isinstance(sc, Sweep) else sc, t))
        self.assertTrue(any("ios" in sc.targets for sc in rows.values()))

    def test_rows_catch_the_lines_they_forbid(self):
        rows = appui.load(appui.SUITE)
        for line, names in (("I/ends    (3031982): ends ready", r"exits:(closed-(prepare|bound|join|looper|application|activity)"
                                                                r"|(crash|exit)-(attach|provider|application|constructor|create|resume))"),
                            ("I/ends    (3031982): ends went on after its exit", "exits:(exit|status|both|garbage-exited|hooks-ios)"),
                            ("I/ends    (3031982): ends hook runs", "exits:(halt|kill)-ios"),
                            ("I/crash   (3031982): crash hook ran", "crashes:(beside-)?(create|builtin-hook)|crashes:twenty")):
            found = [name for name in rows if re.fullmatch(names, name)]
            self.assertTrue(found, names)
            for name in found:
                with self.subTest(name):
                    self.assertEqual(faults([line], rows[name].forbid), line)

    def test_each_ios_system_verb_waits_for_what_it_did(self):
        # Dine's control replies once it asked: the row's next wait is the verb's check
        without_effect = {("dialogs:back-home-ios", "back")}   # nothing prints; the dialog that stays is its check
        for name, sc in appui.load(appui.SUITE).items():
            if "ios" not in sc.targets:
                continue
            steps = list(sc.for_target(IOS).steps)
            for i, st in enumerate(steps):
                if isinstance(st, scenario.Command) and st.verb in ("back", "minimize", "restore", "start", "away") \
                        and (name, st.verb) not in without_effect:
                    until = next((j for j in range(i + 1, len(steps)) if isinstance(steps[j], scenario.Command)), len(steps))
                    with self.subTest(name, step=i):
                        self.assertTrue(any(isinstance(s, scenario.Wait) or isinstance(s, scenario.Ends) and s.app
                                            for s in steps[i + 1:until]), st)


class SweepTest(unittest.TestCase):
    CALLS = ("a/A.one", "a/A.two", "b/B.<init>")

    def sweep(self, kind="throw", at_least=3, runs=None, problems=None):
        """run_sweeps over a path of CALLS. runs: {n: the lines of its tries, the last one again}; the others go well."""
        played: list[str] = []

        def play(name, sc):
            n = int(name.split("/")[1])
            tries = (runs or {}).get(n)
            lines = tries[min(played.count(name), len(tries) - 1)] if tries else self.lines(kind, n)
            played.append(name)
            work = self.dir / name.replace(":", "-")
            work.mkdir(parents=True)
            (work / "log").write_text("\n".join(lines))
            return name, "pass", (problems or {}).get(n)

        with tempfile.TemporaryDirectory() as d, mock.patch("builtins.print") as printed:
            self.dir = Path(d)
            sweep = Sweep("s", SC, kind, (), [back()], at_least)
            [row] = appui.run_sweeps({"m:s": sweep}, play, self.dir, 2)
            self.left = sorted(p.name for p in (self.dir / "m-s").iterdir())
        self.tally = printed.call_args.args[0]
        return row, played

    def lines(self, kind, n, hit=None):
        if not n:
            return [*(f"atl: fail: call {i} {c}" for i, c in enumerate(self.CALLS, 1)), "atl: fail: 3 calls, not hit"]
        end = {"stop": [], "throw": ["atl: app exception cleared:"] if n == 1 else ["atl: app failed: A01 p: x"]}[kind]
        stopping = ", stopping" if kind == "stop" or n > 1 else ""
        return [*end, f"atl: fail: {n} calls, hit {hit or self.CALLS[n - 1]}{stopping}"]

    def test_each_call_fails_once_and_the_runs_are_one_row(self):
        row, played = self.sweep()
        self.assertEqual(row, ("m:s", "pass", None))
        self.assertEqual(sorted(played), ["m:s/0", "m:s/1", "m:s/2", "m:s/3"])
        self.assertEqual(self.tally, "m:s: 3 calls: 1 cleared, 2 reported")
        self.assertEqual(self.left, ["0"])   # what passed leaves no directory

    def test_a_failed_run_is_named_by_its_number_and_call(self):
        row, _ = self.sweep(problems={2: "exit 134"})
        self.assertEqual(row, ("m:s", "fail", "2 (a/A.two): exit 134"))
        self.assertEqual(self.left, ["0", "2"])

    def test_too_few_calls_fail_the_row_unplayed(self):
        row, played = self.sweep(at_least=4)
        self.assertEqual(row, ("m:s", "fail", "0: 3 calls, want at least 4"))
        self.assertEqual(played, ["m:s/0"])

    def test_another_call_is_tried_again(self):
        moved = self.lines("throw", 2, "b/B.<init>")
        row, played = self.sweep(runs={2: [moved, moved, self.lines("throw", 2)]})
        self.assertEqual((row[1], played.count("m:s/2")), ("pass", 3))
        self.assertEqual(self.tally, "m:s: 3 calls: 1 cleared, 2 reported; 1 tried again")
        row, played = self.sweep(runs={2: [moved]})
        self.assertEqual(row[2], "2 (a/A.two): b/B.<init> failed, not a/A.two")
        self.assertEqual(played.count("m:s/2"), appui.SWEEP_TRIES)

    def test_a_call_that_never_came(self):
        row, _ = self.sweep(runs={3: [["atl: fail: 2 calls, not hit"]]})
        self.assertEqual(row[2], "3 (b/B.<init>): no call failed, not b/B.<init>")

    def test_a_run_without_its_count(self):
        row, _ = self.sweep(runs={3: [["Fatal signal 6"]]})
        self.assertEqual(row[2], "3 (b/B.<init>): no count: ATL ended early")

    def test_a_stop_has_to_stop_the_thread(self):
        self.assertEqual(self.sweep("stop")[0], ("m:s", "pass", None))
        self.assertEqual(self.tally, "m:s: 3 calls: 3 stopped")
        row, _ = self.sweep("stop", runs={2: [["atl: fail: 2 calls, hit a/A.two"]]})
        self.assertEqual(row[2], "2 (a/A.two): the thread didn't stop")
        row, _ = self.sweep("stop", runs={2: [["atl: app failed: A01 p: x", "atl: fail: 2 calls, hit a/A.two, stopping"]]})
        self.assertEqual(row[2], "2 (a/A.two): 1 reports of an app that had ended")

    def test_a_throw_stops_the_thread_with_one_report_or_not_at_all(self):
        report, count = "atl: app failed: A01 p: x", "atl: fail: 2 calls, hit a/A.two"
        for lines, problem in (([count + ", stopping"], "0 reports, the thread stopped"),
                               ([report, count], "1 reports, the thread goes on"),
                               ([report, report, count + ", stopping"], "2 reports, the thread stopped")):
            row, _ = self.sweep(runs={2: [lines]})
            self.assertEqual(row[2], f"2 (a/A.two): {problem}")

    def test_a_throw_has_to_end_the_app_somewhere(self):
        cleared = {n: [["atl: app exception cleared:", f"atl: fail: {n} calls, hit {self.CALLS[n - 1]}"]] for n in (1, 2, 3)}
        row, _ = self.sweep(runs=cleared)
        self.assertEqual(row, ("m:s", "fail", "no failure ended the app"))

    def test_a_run_arms_the_path_after_its_start(self):
        before = Sweep("s", SC, "stop", [wait("^ready$")], [back(), tap("x")], 1).run(4)
        self.assertEqual([(s.verb, *s.args) for s in before.steps if isinstance(s, scenario.Command)],
                         [("fail", "settle"), ("fail", 4, "stop"), ("back",), ("fail", "settle"), ("tap", "x"), ("fail", "end")])
        at_start = Sweep("s", SC, "throw", None, [], 1).run(4)
        self.assertEqual(at_start.starts[0].env["ATL_FAIL"], "4 throw")

    def test_the_status_says_whether_a_run_was_reported(self):
        end = [st for st in Sweep("s", SC, "throw", (), [back()], 1).run(4).steps if isinstance(st, scenario.Ends)]
        self.assertEqual(run(end, ["bye"], out=(), status=0), [])
        self.assertEqual(run(end, ["atl: app failed: A01 p: x"], out=(), status=10), [])
        for lines, status in ((["bye"], 10), (["atl: app failed: A01 p: x"], 0)):
            with self.subTest(status=status), self.assertRaises(Failed):
                run(end, lines, out=(), status=status)


class SerialTest(unittest.TestCase):
    def test_serial_rows_run_alone_after_the_rest(self):
        order, live, peak = [], [0], [0]
        lock = threading.Lock()

        def fake_row(name):
            with lock:
                live[0] += 1
                peak[0] = max(peak[0], live[0]) if name.startswith("s") else peak[0]
            time.sleep(0.05)
            with lock:
                live[0] -= 1
                order.append(name)
            return name, "pass", None

        rows = {"a": Scenario("a", SC, []), "s1": Scenario("s1", SC, [], serial=True),
                "b": Scenario("b", SC, []), "s2": Scenario("s2", SC, [], serial=True)}
        appui.run_rows(rows, fake_row, jobs=4)
        self.assertEqual(sorted(order[:2]), ["a", "b"])
        self.assertEqual(sorted(order[2:]), ["s1", "s2"])
        self.assertEqual(peak[0], 1)
