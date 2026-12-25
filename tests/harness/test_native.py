# SPDX-License-Identifier: MIT
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import native

LIST = """WARNING: some note on stderr's twin
android_translation_layer:loop
android_translation_layer:pointers
"""


def testlog(*rows):
    return "".join(json.dumps({"name": f"android_translation_layer:{n}", "result": r, "stdout": ""}) + "\n"
                   for n, r in rows)


class ParseTest(unittest.TestCase):
    def test_listed(self):
        self.assertEqual(native.listed(LIST), ["loop", "pointers"])

    def test_results(self):
        log = testlog(("loop", "OK"), ("pointers", "FAIL"), ("a", "TIMEOUT"), ("b", "ERROR"))
        self.assertEqual(native.results(log), {"loop": "pass", "pointers": "fail", "a": "timeout", "b": "fail"})


class TargetTest(unittest.TestCase):
    def test_pick(self):
        name, build, exp = native.target(gtk=False)
        self.assertEqual((name, build), ("headless", native.BUILDS["headless"]))
        self.assertEqual(exp, native.SUITE / "expectations/linux-x86_64-headless.json")
        name, build, exp = native.target(gtk=True)
        self.assertEqual((name, build), ("gtk", native.BUILDS["gtk"]))
        self.assertEqual(exp, native.SUITE / "expectations/linux-x86_64-gtk.json")


class RunTest(unittest.TestCase):
    """native.run against a fake meson that records its argv and writes the testlog it was asked for."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.build = self.tmp / "build"
        (self.build / "meson-logs").mkdir(parents=True)
        (self.build / "meson-logs/testlog.json").write_text("another run's\n")
        bin_ = self.tmp / "bin"
        bin_.mkdir()
        meson = bin_ / "meson"
        meson.write_text(f"""#!/usr/bin/env python3
import json, sys
open({str(self.tmp / 'argv')!r}, "w").write(json.dumps(sys.argv[1:]))
args = sys.argv[1:]
if "--list" in args:
    print("android_translation_layer:loop")
    print("android_translation_layer:pointers")
    sys.exit(0)
base = args[args.index("--logbase") + 1]
logs = {str(self.build / 'meson-logs')!r}
for ext in ("json", "txt", "junit.xml"):
    open(f"{{logs}}/{{base}}.{{ext}}", "w").write(
        {testlog(('pointers', 'FAIL'))!r} if ext == "json" else "")
sys.exit(1)
""")
        meson.chmod(0o755)
        patch = mock.patch.dict(os.environ, {"PATH": f"{bin_}:{os.environ['PATH']}"})
        patch.start()
        self.addCleanup(patch.stop)

    def test_names(self):
        self.assertEqual(native.names(self.build), ["loop", "pointers"])

    def test_run_reads_its_own_log_and_removes_it(self):
        self.assertEqual(native.run(self.build, ["pointers"]), {"pointers": "fail"})
        argv = json.loads((self.tmp / "argv").read_text())
        self.assertEqual(argv[:4], ["test", "-C", str(self.build), "--no-rebuild"])
        self.assertIn("--print-errorlogs", argv)
        self.assertEqual(argv[-1], "android_translation_layer:pointers")
        self.assertEqual(argv[argv.index("--logbase") + 1], f"native-{os.getpid()}")
        self.assertEqual(sorted(p.name for p in (self.build / "meson-logs").iterdir()), ["testlog.json"])

    def test_no_testlog(self):
        (self.tmp / "bin/meson").write_text("#!/bin/sh\nexit 3\n")
        self.assertEqual(native.run(self.build, ["loop"]), {})


if __name__ == "__main__":
    unittest.main()
