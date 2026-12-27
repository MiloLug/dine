# SPDX-License-Identifier: MIT
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

import common


class RunDirTest(unittest.TestCase):
    def test_old_runs_go_but_those_of_a_living_process(self):
        gone = subprocess.Popen(["true"])
        gone.wait()
        with tempfile.TemporaryDirectory() as d:
            runs = Path(d)
            names = [f"20260101-00000{i}-{gone.pid}" for i in range(4)] + ["20260101-000004-notes"]
            mine, others = f"20260101-000000-{os.getpid()}", "20260101-000001-1"   # pid 1 is another user's
            for name in (*names, mine, others):
                (runs / name).mkdir()
            new = common.new_run_dir(runs, keep=2)
            self.assertEqual({p.name for p in runs.iterdir()}, {mine, others, names[3], names[4]})
            self.assertEqual(new.name.rpartition("-")[2], str(os.getpid()))
            self.assertFalse(new.exists())
            self.assertEqual({p.name for p in runs.iterdir() if common._in_use(p)}, {mine, others})


if __name__ == "__main__":
    unittest.main()
