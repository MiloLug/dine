# SPDX-License-Identifier: MIT
import json
import socket
import tempfile
import threading
import time
import unittest
from pathlib import Path

from . import gtkdrive, headless


class StubAgent:
    """A socket that answers each request line from `replies(line)` (a dict), after `delay` s."""

    def __init__(self, path: Path, replies, delay: float = 0):
        self.path, self.replies, self.requests = path, replies, []
        self._thread = threading.Thread(target=self._serve, args=(delay,), daemon=True)
        self._thread.start()

    def _serve(self, delay):
        time.sleep(delay)
        server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        server.bind(str(self.path))
        server.listen()
        while True:
            conn, _ = server.accept()
            with conn:
                line = conn.makefile().readline().rstrip("\n")
                self.requests.append(line)
                conn.sendall((json.dumps(self.replies(line)) + "\n").encode())


class GtkDriveTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(dir="/tmp")
        self.sock = Path(self.tmp.name) / "a.sock"

    def tearDown(self):
        self.tmp.cleanup()

    def agent(self, replies, delay=0, gone=lambda: None):
        stub = StubAgent(self.sock, replies, delay)
        return stub, gtkdrive.Agent(self.sock, gone)

    def test_env(self):
        base = {"ANDROID_LOG_TAGS": "*:s", "ATL_DIALOG_ANSWERS": "Yes", "WAYLAND_DISPLAY": "/x/w", "HOME": "/h"}
        e = gtkdrive.env(base, Path("/d"), self.sock, {})
        self.assertNotIn("ANDROID_LOG_TAGS", e)
        self.assertNotIn("ATL_DIALOG_ANSWERS", e)
        self.assertEqual((e["WAYLAND_DISPLAY"], e["DINE_PREFIX"], e["ATL_DBG_AGENT"], e["ANDROID_PRINTF_LOG"],
                          e["RUN_FROM_BUILDDIR"]), ("/x/w", "/d", str(self.sock), "brief", "1"))
        self.assertEqual(gtkdrive.env(base, Path("/d"), self.sock, {"ATL_DIALOG_ANSWERS": "No"})["ATL_DIALOG_ANSWERS"],
                         "No")
        # the keystore's libsecret in a file of the run's own, never the person's keyring
        self.assertEqual((e["SECRET_BACKEND"], e["SECRET_FILE_TEST_PATH"]), ("file", "/keyring"))
        self.assertEqual((e["SPEECHD_ADDRESS"], e["SPEECHD_CMD"]), ("inet_socket:127.0.0.1:1", "/bin/false"))

    def test_command(self):
        self.assertEqual(gtkdrive.command(Path("w.apk"), "a/B", ("-Xcheck:jni",)),
                         ["./android-translation-layer", "w.apk", "-l", "a/B", "-X", "-Xint", "-X", "-Xcheck:jni"])
        self.assertEqual(gtkdrive.command(Path("w.apk"), "a/B", jit=True), ["./android-translation-layer", "w.apk", "-l", "a/B"])

    def test_ask_waits_for_a_late_socket(self):
        # past the connect's own retries: the window comes up long after the process
        stub, a = self.agent(lambda line: {"labels": []}, delay=0.5)
        self.assertEqual(a.ask("ls", timeout=0.2), {"labels": []})

    def test_an_error_reply_raises_with_its_words(self):
        stub, a = self.agent(lambda line: {"error": "the screen changed since the last ls"})
        with self.assertRaisesRegex(gtkdrive.AgentError, "the screen changed since the last ls"):
            a.ask("activate 0 \"x\"")

    def test_no_socket_from_an_atl_that_ended(self):
        a = gtkdrive.Agent(self.sock, lambda: "ATL exited with status 1")
        start = time.monotonic()
        with self.assertRaisesRegex(gtkdrive.AgentError, "ATL exited with status 1"):
            a.ask("ls")
        self.assertLess(time.monotonic() - start, 2)

    def test_activate_takes_the_label_from_a_fresh_ls(self):
        stub, a = self.agent(lambda line: {"labels": [[True, "x"], [True, "tap"]]} if line == "ls" else {"ok": True})
        self.assertEqual(a.activate("tap"), {"ok": True})
        self.assertEqual(stub.requests, ["ls", 'activate 1 "tap"'])

    def test_insert_finds_the_field_by_hint(self):
        stub, a = self.agent(lambda line: {"labels": [[True, "x"], [True, "name: hi"]]} if line == "ls" else {"ok": True})
        a.insert("name", "o", (0xFF0D, 36))
        self.assertEqual(stub.requests[-1], 'insert 1 ["name: hi", "o", 65293, 36]')
        with self.assertRaisesRegex(gtkdrive.AgentError, "no field 'notes'"):
            a.insert("notes", "o")

    def test_back_takes_settles_result(self):
        ran = [True]
        stub, a = self.agent(lambda line: {"ran": ran[0], "result": "menu"} if line.startswith("settle") else {"ok": True})
        self.assertEqual(a.back(), {"result": "menu"})
        self.assertEqual(stub.requests, ["back", "settle 3000"])
        ran[0] = False
        with self.assertRaisesRegex(gtkdrive.AgentError, "back didn't run within 3 s"):
            a.back()

    def test_at_and_touch(self):
        def replies(line):
            return ({"labels": [[True, "go"]]} if line == "ls" else {"x": 480.0, "y": 293.5} if line.startswith("at ")
                    else {"ok": True, "claimed": True})
        stub, a = self.agent(replies)
        self.assertEqual(a.at("go"), (480.0, 293.5))
        self.assertEqual(a.touch("down", 7, 1, 2.5), {"ok": True, "claimed": True})
        self.assertEqual(stub.requests[-2:], ['at 0 "go"', "touch down 7 1.00 2.50"])

    def test_keys_are_gdk_values_of_headless_names(self):
        self.assertEqual(set(gtkdrive.KEYS), set(headless.KEYS))
        self.assertEqual([gtkdrive.KEYS[k] for k in ("tab", "return", "t", "1", "space")],
                         [(0xFF09, 23), (0xFF0D, 36), (0x74, 28), (0x31, 10), (0x20, 65)])
