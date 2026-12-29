# SPDX-License-Identifier: MIT
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import common  # noqa: F401  (sys.path for dine)
import runios
from dine import iosdrive
from dine.dbg.targets.base import CmdError

CORPUS = {"run": {"log_tags": "*:f", "timeout": 120}}
BUNDLE = {"status": "ok", "jar": "t.jar", "main": "Main", "expected": "expected.txt", "check": False,
          "secondary": False, "ex_jar": None}


def syslog(seq: int, category: str, text: str, pid: int = 7) -> str:
    return json.dumps({"seq": seq, "src": "syslog", "text": f"Notice dev.dine.Dine/{category}: {text}",
                       "data": {"pid": pid}}) + "\n"


class Phone(iosdrive.Phone):
    subsystem = "dev.dine.Dine"

    def __init__(self, events: Path, alive: bool):
        self.events, self.is_alive = events, alive

    def launch(self, control, env, note):
        return 7, 0

    def alive(self, pid):
        return self.is_alive


class RunOneTest(unittest.TestCase):
    def run_one(self, lines: list[tuple[str, str]], expected: str = "a\nb\n", bundle: dict | None = None,
                alive: bool = True, reply=None, timeout: int = 5, network: bool = False):
        d = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (d / "build/t").mkdir(parents=True)
        (d / "build/t/expected.txt").write_text(expected)
        events = d / "events.jsonl"
        events.write_text("".join(syslog(i + 1, c, t) for i, (c, t) in enumerate(lines)))
        self.sent = []

        def control(line, timeout=10):
            self.sent.append(line)
            if reply:
                raise reply
            return {"ok": True}
        self.enterContext(mock.patch.object(runios, "BUILD", d / "build"))
        self.enterContext(mock.patch.object(iosdrive.Run, "control", staticmethod(control)))
        self.enterContext(mock.patch.object(iosdrive.Run, "ALIVE_EVERY", 0.05))
        self.wd = d / "run/t"
        return runios.run_one("t", bundle or BUNDLE, CORPUS, self.wd, Phone(events, alive), timeout, network)

    def test_the_vms_output_up_to_its_end_line_passes(self):
        r = self.run_one([("art", "art vm created"), ("output", "a"), ("art", "nav: other"), ("output", "b"),
                          ("output", "art main returned"), ("output", "after the end")])
        self.assertEqual(r["status"], "pass", r)
        self.assertEqual((self.wd / "output.txt").read_text(), "a\nb\n")
        self.assertEqual(json.loads(self.sent[0].split(" ", 1)[1]), {"jar": "dev/t.jar", "main": "Main", "log_tags": "*:f"})

    def test_other_output_fails_with_a_diff(self):
        r = self.run_one([("output", "a"), ("output", "c"), ("output", "art main returned")])
        self.assertEqual(r["status"], "fail")
        self.assertIn("+c", (self.wd / "diff").read_text())

    def test_a_throw_fails_however_the_output_reads(self):
        r = self.run_one([("output", "a"), ("output", "b"), ("output", "art main threw")])
        self.assertEqual((r["status"], r["exit"]), ("fail", 1))

    def test_artbridges_refusal_fails_at_once(self):
        r = self.run_one([("art", "art: VM creation failed earlier in this process: relaunch Dine")])
        self.assertEqual(r["status"], "fail")
        self.assertIn("VM creation failed", r["reason"])

    def test_the_end_line_counts_only_on_the_vms_output(self):
        r = self.run_one([("output", "a"), ("output", "b"), ("art", "art main returned")], timeout=1)
        self.assertEqual(r["status"], "timeout")

    def test_a_dead_dine_is_a_crash(self):
        r = self.run_one([("output", "a")], alive=False)
        self.assertEqual(r["status"], "crash")

    def test_no_end_line_times_out(self):
        r = self.run_one([("output", "a")], timeout=1)
        self.assertEqual(r["status"], "timeout")

    def test_a_refused_request_fails(self):
        r = self.run_one([], reply=CmdError("dev/t.jar isn't in the bundle"))
        self.assertEqual(r["status"], "fail")
        self.assertIn("isn't in the bundle", r["reason"])

    def test_a_network_test_skips_without_network(self):
        r = self.run_one([], bundle=BUNDLE | {"network": True})
        self.assertEqual(r["status"], "skip")
        self.assertEqual(self.sent, [])

    def test_a_check_script_cant_run_on_the_phone(self):
        r = self.run_one([], bundle=BUNDLE | {"check": True})
        self.assertEqual(r["status"], "fail")
        self.assertEqual(self.sent, [])


if __name__ == "__main__":
    unittest.main()
