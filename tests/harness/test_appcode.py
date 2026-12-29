# SPDX-License-Identifier: MIT
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import appcode
import instrument
from dine import iosdrive
from appcode import parse

BLOCK = """INSTRUMENTATION_STATUS: class=a.B
INSTRUMENTATION_STATUS: current={n}
INSTRUMENTATION_STATUS: numtests={total}
INSTRUMENTATION_STATUS: stream=
a.B:
INSTRUMENTATION_STATUS: test={test}
INSTRUMENTATION_STATUS_CODE: {code}
"""


def prefixed(text, package="a"):
    """Instrumentation's lines: each with its app's package."""
    return "".join(f"[{package}] {line}\n" for line in text.splitlines())


def block(test, code, n=1, total=2, package="a"):
    return prefixed(BLOCK.format(test=test, code=code, n=n, total=total), package)


END = prefixed("INSTRUMENTATION_RESULT: stream=\nOK (2 tests)\n\nINSTRUMENTATION_CODE: -1\n")


class ParseTest(unittest.TestCase):
    def test_pass_and_failure(self):
        run = parse(block("t1", 1) + block("t1", 0) + block("t2", 1, 2) + block("t2", -2, 2) + END)
        self.assertEqual({"a.B#t1": "pass", "a.B#t2": "fail"}, run.tests)
        self.assertEqual([], run.problems)

    def test_crash_mid_test(self):
        run = parse(block("t1", 1) + block("t1", 0) + block("t2", 1, 2))
        self.assertEqual("fail", run.tests["a.B#t2"])
        self.assertIn("no INSTRUMENTATION_CODE: -1", run.problems)

    def test_no_tests(self):
        run = parse(prefixed("INSTRUMENTATION_RESULT: stream=\nOK (0 tests)\nINSTRUMENTATION_CODE: -1\n"))
        self.assertEqual(["no tests found"], run.problems)

    def test_missing_reports(self):
        run = parse(block("t1", 1) + block("t1", 0) + END)
        self.assertEqual(["1 of 2 tests reported"], run.problems)

    def test_uncaught_exception(self):
        # Instrumentation.ExceptionHandler: the stack goes to stderr, then exit 1
        run = parse(block("t1", 1) + prefixed("INSTRUMENTATION_RESULT: shortMsg=java.lang.Error: x\n"
                                                "INSTRUMENTATION_STATUS_CODE: -1\n"))
        self.assertIn("aborted by an uncaught exception: java.lang.Error: x (stack in stderr)", run.problems)
        self.assertIn("no INSTRUMENTATION_CODE: -1", run.problems)

    def test_runner_abort(self):
        run = parse(block("t1", 1) + prefixed("INSTRUMENTATION_STATUS: shortMsg=ugly hack: Test run aborted\n"
                                              "INSTRUMENTATION_STATUS_CODE: -1\n") + END)
        self.assertIn("aborted: ugly hack: Test run aborted", run.problems)

    def test_failure_stack(self):
        failed = block("t1", -2).replace("[a] INSTRUMENTATION_STATUS: stream=\n",
                                         "[a] INSTRUMENTATION_STATUS: stack=junit.framework.AssertionFailedError\n"
                                         "[a] \tat a.B.t1(B.java:3)\n[a] INSTRUMENTATION_STATUS: stream=\n")
        run = parse(block("t1", 1) + failed + block("t2", 1, 2) + block("t2", 0, 2) + END)
        self.assertEqual({"a.B#t1": "fail", "a.B#t2": "pass"}, run.tests)

    def test_stray_stdout_line(self):
        # ATL prints lines like this from the main thread while a block is open
        stray = block("t1", 0).replace("[a] INSTRUMENTATION_STATUS_CODE", "window: frame #ff1a1b20\n[a] INSTRUMENTATION_STATUS_CODE")
        run = parse(block("t1", 1) + stray + block("t2", 1, 2) + block("t2", 0, 2) + END)
        self.assertEqual({"a.B#t1": "pass", "a.B#t2": "pass"}, run.tests)
        self.assertEqual([], run.problems)


class OneVmTest(unittest.TestCase):
    def test_interleaved_apps(self):
        # two apps' blocks, each printed whole, in any order; a stack of b's lands between a's blocks
        a = [block("t1", 1), block("t1", 0), block("t2", 1, 2), block("t2", -2, 2), END]
        b_end = prefixed("INSTRUMENTATION_RESULT: stream=\nOK (2 tests)\n\nINSTRUMENTATION_CODE: -1\n", "b")
        b = [block("t1", 1, package="b"), block("t1", -1, package="b").replace("[b] INSTRUMENTATION_STATUS: stream=\n",
             "[b] INSTRUMENTATION_STATUS: stack=java.lang.Error\n[b] \tat x\n[b] INSTRUMENTATION_STATUS: stream=\n"),
             block("t2", 1, 2, package="b"), block("t2", 0, 2, package="b"), b_end]
        stdout = "".join(x + y for x, y in zip(a, b))
        run_a, run_b = parse(stdout, "a"), parse(stdout, "b")
        self.assertEqual({"a.B#t1": "pass", "a.B#t2": "fail"}, run_a.tests)
        self.assertEqual({"a.B#t1": "fail", "a.B#t2": "pass"}, run_b.tests)
        self.assertEqual([], run_a.problems)
        self.assertEqual([], run_b.problems)

    def test_cleared_exceptions(self):
        self.assertEqual([], appcode.stderr_problems("java.lang.Error: x\n\tat a.b(c.java:1)\n"))
        self.assertEqual(["2 app exceptions printed and cleared by an upcall (stack in stderr)"],
                         appcode.stderr_problems(f"{appcode.CLEARED}\njava.lang.Error: x\n{appcode.CLEARED}\n"))

    def test_a_failure_nobody_waited_for(self):
        for line in ("atl: app failed: D02 -: java.lang.Error: x", "atl: D02 again, 2 times: java.lang.Error: x",
                     "E/x(1): Ends the app: JNI DETECTED ERROR IN APPLICATION: x"):
            self.assertEqual([f"in stderr: {line}"], appcode.stderr_problems(f"ok\n{line}\n"))

    def test_missing_app(self):
        run = parse(block("t1", 1) + END, "b")
        self.assertIn("no INSTRUMENTATION_CODE: -1", run.problems)


class MainTest(unittest.TestCase):
    def setUp(self):
        d = Path(self.enterContext(tempfile.TemporaryDirectory()))
        for name in ("one", "one/two"):
            (d / "suites" / name).mkdir(parents=True)
            (d / "suites" / name / "AndroidManifest.xml").write_text(f'<manifest package="p.{name.replace("/", ".")}"/>')
        (d / "gtk").mkdir()
        (d / "gtk/test_runner.jar").write_text("")
        self.out = d / "out"
        self.built = []
        for target, value in (("SUITES", d / "suites"), ("OUT", self.out),
                              ("GTK", appcode.Build("gtk", d / "gtk", d / "gtk.json", 1))):
            self.enterContext(mock.patch.object(appcode, target, value))
        self.enterContext(mock.patch.object(appcode.apk, "build", self.build_apk))

    def build_apk(self, suite, out, classpath, atl):
        self.built.append((appcode.suite_id(suite), out, atl.name))

    def main(self, *args):
        with mock.patch.object(sys, "argv", ["appcode.py", *args]):
            return appcode.main()

    def test_build_makes_the_phones_apks_and_runs_nothing(self):
        stale = self.out / "apks-ios/gone.apk"
        stale.parent.mkdir(parents=True)
        stale.write_text("")
        with mock.patch.object(appcode, "run_suite", side_effect=AssertionError):
            self.assertEqual(0, self.main("--build"))
        self.assertEqual([("one", self.out / "apks-ios/one.apk", "gtk"), ("one/two", self.out / "apks-ios/one/two.apk", "gtk")],
                         sorted(self.built))
        self.assertFalse(stale.exists())

    def test_ios_runs_on_the_phone(self):
        for other in ("--gtk", "--one-vm"):
            with self.subTest(other=other), self.assertRaisesRegex(SystemExit, "--ios"):
                self.main("--ios", other)

    def test_ios_grades_the_phones_runs_against_its_expectations(self):
        done = [("one", appcode.Run({"a.B#t": "pass"}), "pass"), ("one/two", appcode.Run({"a.C#t": "fail"}, ["x"]), "fail")]
        with mock.patch.object(instrument, "run_suites", return_value=done) as run_suites, \
                mock.patch.object(iosdrive, "Phone") as phone, \
                mock.patch.object(appcode.expect, "settle", return_value=(appcode.expect.Comparison(), 1)) as settle:
            self.assertEqual(1, self.main("--ios", "-f", "o"))
        self.assertEqual(["one", "one/two"], [appcode.suite_id(s) for s in run_suites.call_args.args[0]])
        results, path = settle.call_args.args
        self.assertEqual({"suite:one": "pass", "suite:one/two": "fail", "a.B#t": "pass", "a.C#t": "fail"}, results)
        self.assertEqual("ios-arm64-uikit.json", path.name)
        phone.return_value.end.assert_called_once()
        self.assertEqual([], self.built)

    def test_a_suite_runs_on_its_targets_only(self):
        (appcode.SUITES / "one/two/targets").write_text("headless\ngtk\n")
        self.assertEqual(0, self.main("--build"))
        self.assertEqual(["one"], [name for name, _, _ in self.built])
        self.assertTrue(appcode.runs_on(appcode.SUITES / "one/two", "gtk"))
        with self.assertRaisesRegex(SystemExit, "for ios matches"):
            self.main("--build", "-f", "two")

    def test_an_unknown_target_stops_the_run(self):
        for text in ("phone\n", ""):
            (appcode.SUITES / "one/targets").write_text(text)
            with self.subTest(text=text), self.assertRaisesRegex(SystemExit, "one/targets"):
                self.main("--build")

    def test_ios_abort_grades_nothing(self):
        with mock.patch.object(instrument, "run_suites", side_effect=iosdrive.Abort("no phone")), \
                mock.patch.object(iosdrive, "Phone"), mock.patch.object(appcode.expect, "settle") as settle:
            self.assertEqual(2, self.main("--ios"))
        settle.assert_not_called()


if __name__ == "__main__":
    unittest.main()
