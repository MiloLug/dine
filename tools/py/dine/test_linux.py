# SPDX-License-Identifier: MIT
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from dine import linux
from dine.paths import DineError


class BuildsLockTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        patch = mock.patch.object(linux.paths, "OUT", Path(tmp.name))
        patch.start()
        self.addCleanup(patch.stop)

    def test_a_build_excludes_runs_and_other_builds(self):
        with linux.builds(exclusive=True):
            for exclusive in (False, True):
                with self.assertRaisesRegex(DineError, "Linux builds are"):
                    with linux.builds(exclusive=exclusive):
                        pass

    def test_runs_share_and_keep_a_build_out(self):
        with linux.builds(exclusive=False), linux.builds(exclusive=False):
            with self.assertRaisesRegex(DineError, "in use"):
                with linux.builds(exclusive=True):
                    pass
        with linux.builds(exclusive=True):
            pass


class FreshTest(unittest.TestCase):
    def test_no_build_names_the_command(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(DineError, "run tools/dine linux build atl"):
                linux.require_fresh(Path(tmp), "tools/dine linux build atl")

    def test_pending_work_is_stale(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "build.ninja").write_text("rule cp\n  command = cp $in $out\nbuild out: cp in\ndefault out\n")
            Path(tmp, "in").write_text("1")
            with self.assertRaisesRegex(DineError, "behind its sources"):
                linux.require_fresh(Path(tmp), "the build")
            subprocess.run(["ninja", "-C", tmp], check=True, capture_output=True)
            linux.require_fresh(Path(tmp), "the build")
