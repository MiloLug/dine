# SPDX-License-Identifier: MIT
import tempfile
import unittest
from pathlib import Path

from grade import expected_file, outputs_match, verdict


class OutputsMatch(unittest.TestCase):
    def test_trailing_cr_ignored(self):
        self.assertTrue(outputs_match("a\nb\n", "a\r\nb\r\n"))

    def test_other_whitespace_matters(self):
        self.assertFalse(outputs_match("a\n", "a \n"))
        self.assertFalse(outputs_match("a\n", "a"))


class Verdict(unittest.TestCase):
    def test_pass_needs_exit_zero_and_match(self):
        self.assertEqual(verdict(0, True), "pass")
        self.assertEqual(verdict(1, True), "fail")
        self.assertEqual(verdict(0, False), "fail")

    def test_signal_is_a_crash_whatever_the_output(self):
        self.assertEqual(verdict(-6, True), "crash")
        self.assertEqual(verdict(-11, False), "crash")



class ExpectedFile(unittest.TestCase):
    def test_a_platforms_own_file_wins_where_it_exists(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "expected.txt").write_text("a\n")
            self.assertEqual(expected_file(d, "ios-arm64").name, "expected.txt")
            (d / "expected-ios-arm64.txt").write_text("a\nlib's own line\n")
            self.assertEqual(expected_file(d, "ios-arm64").name, "expected-ios-arm64.txt")
            self.assertEqual(expected_file(d, "linux-x86_64").name, "expected.txt")
            self.assertEqual(expected_file(d).name, "expected.txt")


if __name__ == "__main__":
    unittest.main()
