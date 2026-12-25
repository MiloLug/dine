# SPDX-License-Identifier: MIT
import unittest

import common  # noqa: F401  (sys.path for dine)
import toolchain

HELLO = ("app", "Dine native: Hello from C++ (libc++ ok, Apple clang 17)")
CHECKS = [("probe", "probe image ProbeGlyph ok 32x32@3 px=[61, 220, 132, 255]"),
          ("probe", "probe color ProbeColor FAIL light=[0, 0, 0, 255] dark=[255, 128, 0, 255]"),
          ("probe", "probe image AppIcon_Assets/sparkles#0 ok 1024x1024@1 px=[255, 255, 255, 255]")]


class HelloTest(unittest.TestCase):
    def test_its_line_passes(self):
        self.assertEqual(toolchain.hello([HELLO]), {"hello": "pass"})

    def test_another_text_fails(self):
        self.assertEqual(toolchain.hello([("app", "Dine native: Hello from C")]), {"hello": "fail"})

    def test_no_line_leaves_it_unrun(self):
        self.assertEqual(toolchain.hello([("output", HELLO[1])]), {})


class ProbeTest(unittest.TestCase):
    def test_a_row_per_check_and_the_done_line(self):
        rows = toolchain.probe(CHECKS + [("probe", "probe done 2 ok 1 fail")])
        self.assertEqual(rows, {"probe:image:ProbeGlyph": "pass", "probe:color:ProbeColor": "fail",
                                "probe:image:AppIcon_Assets/sparkles#0": "pass", "probe:done": "pass"})

    def test_counts_that_disagree_fail_done(self):
        self.assertEqual(toolchain.probe(CHECKS + [("probe", "probe done 3 ok 0 fail")])["probe:done"], "fail")

    def test_no_done_line_leaves_done_unrun(self):
        self.assertNotIn("probe:done", toolchain.probe(CHECKS))

    def test_other_categories_are_not_checks(self):
        self.assertEqual(toolchain.probe([("art", "probe image X ok"), ("probe", "ma probe zones done")]), {})


if __name__ == "__main__":
    unittest.main()
