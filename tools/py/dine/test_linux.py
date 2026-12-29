# SPDX-License-Identifier: MIT
import argparse
import itertools
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from dine import cli, linux, paths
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


class SuiteFreshnessTest(unittest.TestCase):
    def test_one_process_checks_its_build_and_what_it_takes_from_headless(self):
        jars = {"api-impl.jar", "gstub.jar", "ghax.jar", "jni_calls.h"}
        for (script, option, taken), stale in itertools.product(
                (("appcode.py", "--one-vm", jars | {"test_runner.jar"}), ("appui.py", "--one-process", jars)),
                (paths.ATL_HEADLESS_BUILD, paths.ATL_HEADLESS_ONE_BUILD)):
            def fresh(build_dir, rebuild, *targets, default=True):
                if build_dir == stale:
                    self.assertTrue(default or taken <= set(targets), targets)
                    raise DineError(f"run {rebuild}")
            with self.subTest(script, stale=stale.name), mock.patch.object(linux, "require_fresh", side_effect=fresh), \
                    mock.patch.object(cli, "_harness") as harness:
                with self.assertRaisesRegex(DineError, "run tools/dine linux build atl-headless-one"):
                    cli._test_harness(script, argparse.Namespace(extra=[option]))
                harness.assert_not_called()

    def test_a_phone_suites_refusal_names_the_command_that_was_run(self):
        for suite in ("app-code", "app-ui"):
            with self.subTest(suite), mock.patch.object(cli, "on_phone") as on_phone, \
                    mock.patch.object(cli, "_harness", return_value=0):
                self.assertEqual(cli.main(["test", suite, "--ios"]), 0)
            on_phone.assert_called_once_with(f"tools/dine test {suite} --ios", atl=True)
