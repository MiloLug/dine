# SPDX-License-Identifier: MIT
import contextlib
import io
import signal
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from dine import phone
from dine.paths import DineError

SUITES = {"app-code": {"crashes", "text"}, "app-ui": {"crashes", "hangs"}, "dine-ui": {"crashes", "windows"}}


class PhoneTest(unittest.TestCase):
    def test_all_suites_whole(self):
        self.assertEqual(phone.commands([], False, SUITES), [
            ("app-code", ["--ios"]), ("app-ui", ["--ios"]), ("dine-ui", []), ("runtime", ["--ios"]), ("toolchain", []), ("apps", ["--ios"])])

    def test_fresh_is_app_uis(self):
        self.assertEqual([suite for suite, args in phone.commands([], True, SUITES) if "--fresh" in args], ["app-ui"])

    def test_areas_choose_the_suites_that_have_them(self):
        self.assertEqual(phone.commands(["hangs", "crashes"], False, SUITES), [
            ("app-code", ["--ios", "-f", "^(crashes)(/|$)"]), ("app-ui", ["--ios", "-f", "^(crashes|hangs):"]), ("dine-ui", ["crashes"])])
        self.assertEqual(phone.commands(["windows", "runtime"], False, SUITES), [("dine-ui", ["windows"]), ("runtime", ["--ios"])])
        with self.assertRaisesRegex(DineError, "no area or suite crash; there are: apps, crashes,"):
            phone.commands(["crashes", "crash"], False, SUITES)

    def test_the_repos_areas(self):
        areas = phone.areas()
        self.assertTrue(all("crashes" in its for its in areas.values()), areas)
        self.assertFalse(set().union(*areas.values()) & set(phone.WHOLE))

    def run_phone(self, *codes: int) -> tuple[int, int, str]:
        """Three suites with these exit statuses, --blank: the result, how often the phone was blanked, the output."""
        call = mock.Mock(side_effect=codes)
        with mock.patch.object(phone, "areas", return_value={}), mock.patch.object(phone, "blank") as blank, \
                contextlib.redirect_stdout(io.StringIO()) as out:
            rc = phone.run([], False, True, call)
        self.assertEqual(call.call_count, len(codes))
        return rc, blank.call_count, out.getvalue()

    def test_a_failure_stops_no_other_suite(self):
        self.assertEqual(self.run_phone(0, 0, 0)[:2], (0, 1))
        rc, blanked, out = self.run_phone(3, 0, 0)
        self.assertEqual((rc, blanked), (1, 1))
        self.assertIn("runtime: FAILED (exit 3)", out)
        self.assertIn("phone: 2/3 suites", out)

    def test_a_wrong_name_blanks_nothing(self):
        with mock.patch.object(phone, "blank") as blank, self.assertRaises(DineError):
            phone.run(["crash"], False, True, mock.Mock())
        blank.assert_not_called()

    def test_a_stop_signal_waits_for_the_suites_own_end(self):
        """The child signals us once it can take the signal back, then takes a while to clean up, and counts what it gets meanwhile."""
        child = """
import os, signal, sys, time
got = []
signal.signal(signal.SIGINT, lambda *_: got.append(1))
os.kill(os.getppid(), int(sys.argv[2]))
while not got: time.sleep(0.01)
os.kill(os.getppid(), int(sys.argv[2]))
time.sleep(0.3)
open(sys.argv[1], "w").write(str(len(got)))
"""
        for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
            with self.subTest(sig), tempfile.TemporaryDirectory() as tmp:
                file, runs, ended = Path(tmp) / "ended", [], []

                def suite(cmd):
                    runs.append(cmd)
                    return phone.call([sys.executable, "-c", child, str(file), str(int(sig))])
                with mock.patch.object(phone, "areas", return_value={}), contextlib.redirect_stdout(io.StringIO()), \
                        mock.patch.object(phone, "blank", lambda: ended.append(file.read_text())), self.assertRaises(SystemExit) as stop:
                    phone.run([], False, True, suite)
                self.assertEqual((stop.exception.code, len(runs), ended), (128 + sig, 1, ["1"]))
        self.assertIs(signal.getsignal(signal.SIGINT), signal.default_int_handler)


if __name__ == "__main__":
    unittest.main()
