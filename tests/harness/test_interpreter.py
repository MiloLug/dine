import re
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

import interpreter
import scenario
from scenario import (HEADLESS, Failed, Scenario, Start, Stream, Target, absent, answer, at, back, check, dump, ends,
                      expect, faults, insets, key, logged, minimize, night, pause, restore, seek, source, strip, text,
                      touch, tree, unsupported, wait)

SC = Start(source("nav"), "dev/dine/nav/MainActivity")


class Fake:
    def __init__(self, stream, sent):
        self.stream, self.sent = stream, sent

    def send(self, cmd):
        self.sent.append(" ".join([cmd.verb, *map(str, cmd.args)]))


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
            session = interpreter.HeadlessSession.__new__(interpreter.HeadlessSession)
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
                return "other"
        sc = Scenario("s", SC, [expect("nav: A")], lines=("nav: ",))
        with self.assertRaises(scenario.TimedOut):
            scenario.play(sc, Fake(Busy(), []), Path("/nonexistent"), Path("/x/b"), time.monotonic() + 0.2, False)

    def test_faults(self):
        self.assertEqual(faults(["ok", "\tat x.y(Z.java:1)"]), "\tat x.y(Z.java:1)")
        self.assertIsNone(faults(["ok", "nav: at x"]))
        self.assertEqual(faults(["dump: busy: a Java message stayed due for 1000 ms"]),
                         "dump: busy: a Java message stayed due for 1000 ms")


SUITE_A = """
from scenario import Scenario, Start, expect, source
S = Start(source("nav"), "dev/dine/nav/MainActivity")
SCENARIOS = [Scenario("x", S, [expect("nav: A")]), Scenario("y", S, [])]
"""


class RunnerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_load_names_rows(self):
        (self.dir / "a.py").write_text(SUITE_A)
        self.assertEqual(sorted(interpreter.load(self.dir)), ["a:x", "a:y"])

    def test_load_rejects_duplicates(self):
        (self.dir / "a.py").write_text(SUITE_A.replace('"y"', '"x"'))
        with self.assertRaisesRegex(SystemExit, "two scenarios named x"):
            interpreter.load(self.dir)

    def row(self, script: str):
        sc = Scenario("s", SC, [])
        with mock.patch.object(interpreter, "command", lambda start, apk: ["sh", "-c", script]):
            return interpreter.run_row("a:s", sc, self.dir / "work", Path("x.apk"), self.dir, False)

    def test_run_row_passes(self):
        name, status, problem = self.row('read line; echo "viewtree: end"; sleep 5')
        self.assertEqual((name, status, problem), ("a:s", "pass", None))

    def test_run_row_fails_when_atl_ends_itself(self):
        # the shell is gone before its child answers the barrier
        name, status, problem = self.row('(sleep 0.3; echo "viewtree: end") & exit 0')
        self.assertEqual(status, "fail")
        self.assertIn("ATL ended by itself, exit status 0", problem)

    def test_run_row_fails_on_a_fault_after_the_last_step(self):
        name, status, problem = self.row(r'read line; printf "viewtree: end\n\tat x.y(Z.java:1)\n"; sleep 5')
        self.assertEqual(status, "fail")
        self.assertIn("in the log: \tat x.y(Z.java:1)", problem)

    def row_of(self, sc, script, work="work"):
        with mock.patch.object(interpreter, "command", lambda start, apk: ["sh", "-c", script]):
            return interpreter.run_row("a:s", sc, self.dir / work, Path("x.apk"), self.dir, False)

    def test_run_row_ends_by_itself(self):
        sc = Scenario("s", SC, [ends(10), logged("^bye$")], allow=(r"^\tat ",))
        self.assertEqual(self.row_of(sc, r'printf "bye\n\tat x.y(Z.java:1)\n"; exit 10'), ("a:s", "pass", None))
        name, status, problem = self.row_of(Scenario("s", SC, [ends(10)], forbid=("bye",)), "echo bye; exit 10", "w2")
        self.assertIn("in the log: bye", problem)

    def test_run_row_deadline(self):
        with mock.patch.object(scenario, "TIMEOUT", 1):
            name, status, problem = self.row("while :; do echo other; sleep 0.1; done")
        self.assertEqual(status, "timeout")


def run(steps, lines, out=("viewtree: end",), classes=("nav: ",), status=None, ended=True, **kw):
    """play over a fake whose stream holds `lines` then `out`; `status`: what wait() reports."""
    sc = Scenario("s", SC, steps, lines=classes, **kw)
    sent = []
    fake = Fake(Stream.of([*lines, *out]) if ended else Stream.of([*lines, *out], close=False), sent)
    fake.wait = lambda timeout: status
    scenario.play(sc, fake, Path("/nonexistent"), Path("/x/b"), time.monotonic() + 5, False)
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
        self.assertEqual(run([ends(10), logged("bye")], ["nav: x", "bye"], out=(), status=10), [])
        with self.assertRaisesRegex(Failed, "exit status 0, want 10"):
            run([ends(10)], [], out=(), status=0)
        with self.assertRaisesRegex(Failed, "still runs"):
            run([ends(0)], [], out=(), status=None)

    def test_after_ends_only_checks(self):
        sc = Scenario("s", SC, [ends(0), back()])
        self.assertEqual(unsupported(sc, HEADLESS), "back after ends: only logged, absent and check may follow it")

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

    def test_new_verbs_are_headless(self):
        sc = Scenario("s", SC, [key("down", 61), text("commit", "x"), night(True), answer("OK"), dump()])
        self.assertIsNone(unsupported(sc, HEADLESS))
        self.assertEqual(run([night(True), night(False), key("down", 66, 0, 13), answer("OK")], []),
                         ["night 1", "night 0", "key down 66 0 13", "answer OK", "dump"])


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
        interpreter.run_rows(rows, fake_row, jobs=4)
        self.assertEqual(sorted(order[:2]), ["a", "b"])
        self.assertEqual(sorted(order[2:]), ["s1", "s2"])
        self.assertEqual(peak[0], 1)
