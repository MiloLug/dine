# SPDX-License-Identifier: MIT
"""tests/launcher's check of which windows Dine shows and in what order, built for this machine with swift-bin's
swiftc."""

import subprocess
import tempfile
import unittest
from pathlib import Path

from dine import paths

SOURCE = paths.APPS / "Dine/Sources/Dine/WindowQueue.swift"
TESTS = paths.ROOT / "tests/launcher"


class WindowQueueTest(unittest.TestCase):
    def test_policy_and_queue(self):
        with tempfile.TemporaryDirectory() as tmp:
            binary = Path(tmp) / "window-queue"
            built = subprocess.run(["swiftc", "-swift-version", "6", "-parse-as-library", "-I", str(TESTS / "CArtBridge"),
                                    "-o", str(binary), str(SOURCE), str(TESTS / "window_queue_test.swift")],
                                   capture_output=True, text=True)
            self.assertEqual(built.returncode, 0, built.stderr)
            ran = subprocess.run([str(binary)], capture_output=True, text=True)
            self.assertEqual((ran.returncode, ran.stdout.strip()), (0, "windows ok"), ran.stdout + ran.stderr)


if __name__ == "__main__":
    unittest.main()
