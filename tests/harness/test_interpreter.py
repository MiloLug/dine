import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import interpreter
import scenario
from scenario import (HEADLESS, Failed, Scenario, Start, Stream, Target, decode, expect, faults, golden, insets,
                      logged, minimize, restore, source, strip, unsupported, wait)

SC = Start(source("nav"), "dev/dine/nav/MainActivity")


def play(steps, lines, out=("viewtree: end",), sent=None, goldens=Path("/nonexistent"), update=False,
         build=Path("/x/b")):
    sc = Scenario("s", SC, steps, lines=("nav: ",))
    sent = [] if sent is None else sent
    scenario.play(sc, HEADLESS, Stream.of([*lines, *out]), sent.append, goldens, build, time.monotonic() + 5, update)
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
        with self.assertRaisesRegex(Failed, 'commands: back, home; not "bakc"'):
            play([expect("nav: A")], ['commands: back, home; not "bakc"', "nav: A"])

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
        self.assertEqual(HEADLESS.wire(minimize()), "home")
        self.assertEqual(HEADLESS.wire(restore()), "front")
        self.assertEqual(HEADLESS.wire(insets(1, 2)), "insets 1 2")

    def test_unsupported_verb(self):
        sc = Scenario("s", SC, [expect("nav: A"), minimize()])
        partial = Target("t", "t-x", frozenset({"back"}), HEADLESS.wire)
        self.assertEqual(unsupported(sc, partial), "minimize isn't on target t")
        self.assertIsNone(unsupported(sc, HEADLESS))

    def test_invalid_byte_is_not_fffd(self):
        self.assertNotEqual(decode(b"Odd \xff\n"), "Odd �")
        self.assertEqual(decode("Odd �\n".encode()), "Odd �")

    def test_golden(self):
        with tempfile.TemporaryDirectory() as d:
            g = Path(d) / "t.viewtree"
            g.write_text("viewtree: a\nviewtree: end\n")
            dump = ["viewtree: a", "textcolor: #ff000000", "viewtree: end"]
            play([golden("t.viewtree")], dump, goldens=Path(d))
            with self.assertRaisesRegex(Failed, r"(?s)differs from .*t\.viewtree.*-viewtree: a\n\+viewtree: b"):
                play([golden("t.viewtree")], ["viewtree: b", "viewtree: end"], goldens=Path(d))
            play([golden("t.viewtree")], ["viewtree: b", "viewtree: end"], goldens=Path(d), update=True)
            self.assertEqual(g.read_text(), "viewtree: b\nviewtree: end\n")

    def test_deadline_holds_while_lines_keep_coming(self):
        class Busy(Stream):
            def next(self, timeout):
                return "other"
        sc = Scenario("s", SC, [expect("nav: A")], lines=("nav: ",))
        with self.assertRaises(scenario.TimedOut):
            scenario.play(sc, HEADLESS, Busy(), [].append, Path("/nonexistent"), Path("/x/b"), time.monotonic() + 0.2,
                          False)

    def test_faults(self):
        self.assertEqual(faults(["ok", "\tat x.y(Z.java:1)"]), "\tat x.y(Z.java:1)")
        self.assertIsNone(faults(["ok", "nav: at x"]))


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

    def test_run_row_deadline(self):
        with mock.patch.object(scenario, "TIMEOUT", 1):
            name, status, problem = self.row("while :; do echo other; sleep 0.1; done")
        self.assertEqual(status, "timeout")
