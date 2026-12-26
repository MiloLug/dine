# SPDX-License-Identifier: MIT
import queue
import unittest
from pathlib import Path

from dine import headless


class GrammarTest(unittest.TestCase):
    def test_command(self):
        self.assertEqual(headless.command(Path("/a.apk"), "x/Y", dpi=480, back=True, vm_args=("-verbose:jni",)),
                         ["./android-translation-layer", "-c", "-d", "480", "-b", "/a.apk", "-l", "x/Y", "-X", "-Xint",
                          "-X", "-verbose:jni"])
        self.assertEqual(headless.command(Path("/a.apk"), None), ["./android-translation-layer", "-c", "/a.apk",
                                                                  "-X", "-Xint"])

    def test_several_apps(self):
        self.assertEqual(headless.command(Path("/a.apk"), "x/Y", more=[(Path("/b.apk"), "z/W")]),
                         ["./android-translation-layer", "-c", "/a.apk", "-l", "x/Y", "-l", "z/W", "/b.apk", "-X", "-Xint"])
        self.assertEqual(headless.wire("tap", ("a b",), 2), "@2 tap a b")

    def test_wire(self):
        self.assertEqual(headless.wire("minimize", ()), "minimize")
        self.assertEqual(headless.wire("touch", ("down", 0, 12, 34)), "touch down 0 12 34")
        self.assertEqual(headless.wire("text", ("commit", "a\\b\nc")), "text commit a\\\\b\\nc")
        self.assertEqual(headless.wire("text", ("compose", "x\ny")), "text compose x\\ny")
        self.assertEqual(headless.wire("tap", ("a b",)), "tap a b")

    def test_env(self):
        e = headless.env({"DISPLAY": ":0", "ANDROID_LOG_TAGS": "*:s", "HOME": "/h"}, Path("/d"), {"X": "1"})
        self.assertEqual(e, {"HOME": "/h", "ANDROID_PRINTF_LOG": "brief", "RUN_FROM_BUILDDIR": "1",
                             "DINE_PREFIX": "/d", "X": "1"})

    def test_decode(self):
        self.assertNotEqual(headless.decode(b"Odd \xff\n"), "Odd �")
        self.assertEqual(headless.decode("Odd �\n".encode()), "Odd �")


class AtlTest(unittest.TestCase):
    def run_sh(self, script: str):
        lines = queue.SimpleQueue()
        atl = headless.Atl(["sh", "-c", script], Path("/"), None, lambda text, t: lines.put(text))
        return atl, lines

    def test_lines_and_eof(self):
        atl, lines = self.run_sh('read a; echo "got $a"; echo err >&2')
        atl.send("hi")
        self.assertEqual([lines.get(timeout=5) for _ in range(3)], ["got hi", "err", None])
        self.assertEqual(atl.wait(5), 0)
        atl.stop()

    def test_a_write_to_a_gone_process(self):
        atl, lines = self.run_sh("exit 0")
        self.assertIsNone(lines.get(timeout=5))
        atl.wait(5)
        with self.assertRaises(headless.Gone):
            for _ in range(100):   # the pipe's buffer may take the first writes
                atl.send("x" * 4096)
        atl.stop()

    def test_its_own_status_after_eof(self):
        # stdout closes before the exit: a kill at EOF would report -9
        atl, lines = self.run_sh("exec >&- 2>&-; sleep 0.3; exit 10")
        self.assertIsNone(lines.get(timeout=5))
        self.assertEqual(atl.wait(5), 10)
        self.assertEqual(atl.stop(), 10)

    def test_stop_uses_the_injected_end(self):
        ended = []
        atl = headless.Atl(["sh", "-c", "sleep 30"], Path("/"), None, lambda text, t: None,
                           end=lambda proc: (ended.append(proc.pid), proc.kill(), proc.wait()))
        atl.stop()
        self.assertEqual(ended, [atl.pid])


if __name__ == "__main__":
    unittest.main()
