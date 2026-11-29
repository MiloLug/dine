import re
import unittest
from unittest import mock

from dine.dbg import smoke
from dine.dbg.targets.ios import parked_in_kernel

class SmokeTableTest(unittest.TestCase):
    def test_table_shape(self):
        scenarios = smoke.table("Dine")
        names = [sc.name for sc in scenarios]
        self.assertEqual(len(names), len(set(names)))
        for sc in scenarios:
            self.assertTrue(sc.steps, sc.name)
            last = sc.steps[-1]
            self.assertTrue(last.back or last.action == "Home" or "Add App" in last.ui,
                            f"{sc.name} must end back on the launcher")
            for st in sc.steps:
                if st.action == "Home":
                    self.assertIn("Add App", st.ui, f"{sc.name}: {st.title}: a log line alone isn't the launcher")
            for st in sc.steps:
                for rx in st.ok + st.fail:
                    re.compile(rx)

    def test_fail_hit_reads_the_matched_condition(self):
        fail = ("art main threw", r"atl main returned (?!0\b)")
        self.assertEqual(smoke.fail_hit("matched --log-re 'art main threw':\n  #5 …", fail), "art main threw")
        self.assertIsNone(smoke.fail_hit("matched --log-re 'jni args ok':\n  #5 …", fail))
        stale = "warning: the server runs older dbg code: …\nmatched --log-re 'art main threw':\n  #5 …"
        self.assertEqual(smoke.fail_hit(stale, fail), "art main threw")
        self.assertIsNone(re.search(fail[1], "atl main returned 0"))
        self.assertIsNotNone(re.search(fail[1], "atl main returned -1"))



class FakeServer:
    """The debug server as smoke.run uses it: an activation logs the lines scripted for its label."""

    def __init__(self, activations: dict[str, list[str]]):
        self.activations, self.log, self.mark = activations, ["loaded 0 apps"], 0

    def call(self, cmd, args=None, timeout=None):
        args = args or {}
        if cmd == "ui_activate":
            self.mark = len(self.log)
            self.log += self.activations[args["arg"]]
        elif cmd == "wait":
            for line in self.log[self.mark:]:
                for pattern in args["log_re"]:
                    if re.search(pattern, line):
                        return {"code": 0, "text": f"matched --log-re {pattern!r}: {line}"}
            return {"code": 2, "text": "timeout"}
        elif cmd == "log":
            hits = [line for line in self.log[args["since"]:] if re.search(args["pattern"], line, re.I)]
            return {"code": 0, "text": "\n".join([f"{len(hits)} matches", *hits[-1:], f"cursor {len(self.log)}"])}
        return {"code": 0, "text": "", "cursor": len(self.log)}


class SmokeRunTest(unittest.TestCase):
    STEPS = [smoke.Step("go", activate="go", ok=("done",), fail=("bad",)),
             smoke.Step("quiet", activate="quiet", fail=("bad",)),
             smoke.Step("back", back=True)]

    def run_smoke(self, **activations) -> tuple[int, str]:
        server = FakeServer({"go": ["done"], "quiet": [], **activations})
        lines = []
        with mock.patch.object(smoke.client, "call", server.call), \
                mock.patch.dict(smoke.SCENARIOS, {"T": [smoke.Scenario("s", self.STEPS)]}), \
                mock.patch.dict(smoke.STARTUP, {"T": "loaded"}):
            return smoke.run("T", [], lambda: 1, out=lines.append), "\n".join(lines)

    def test_clean_run_passes(self):
        self.assertEqual(self.run_smoke()[0], 0)

    def test_a_fresh_process_after_another_scenario(self):
        server = FakeServer({"go": ["done"], "quiet": []})
        launches = []

        def relaunch():
            launches.append(1)
            server.mark = len(server.log)
            server.log.append("loaded 0 apps")
            return len(launches)
        scenarios = [smoke.Scenario("a", self.STEPS, needs_clean=True), smoke.Scenario("b", self.STEPS),
                     smoke.Scenario("c", self.STEPS, needs_clean=True)]
        with mock.patch.object(smoke.client, "call", server.call), \
                mock.patch.dict(smoke.SCENARIOS, {"T": scenarios}), mock.patch.dict(smoke.STARTUP, {"T": "loaded"}):
            self.assertEqual(smoke.run("T", [], relaunch, out=lambda _: None), 0)
        self.assertEqual(len(launches), 2)   # before a (the first) and before c, not before b

    def test_missing_ok_line_fails(self):
        self.assertEqual(self.run_smoke(go=["other"])[0], 1)

    def test_fail_line_before_the_ok_line_fails(self):
        rc, text = self.run_smoke(go=["bad", "done"])
        self.assertEqual((rc, "s: go: FAILED (bad)" in text), (1, True))

    def test_fail_line_after_the_ok_line_fails(self):
        rc, text = self.run_smoke(go=["done", "bad"])
        self.assertEqual((rc, "s: go: FAILED ('bad': bad)" in text), (1, True))

    def test_fail_line_in_a_step_that_waits_for_nothing_fails(self):
        rc, text = self.run_smoke(quiet=["bad"])
        self.assertEqual((rc, "s: quiet: FAILED" in text), (1, True))

    def test_fatal_line_fails_the_scenario(self):
        rc, text = self.run_smoke(quiet=["E/art: java.lang.UnsatisfiedLinkError: No implementation found"])
        self.assertEqual((rc, "s: FAILED: 'UnsatisfiedLinkError'" in text), (1, True))

    def test_tap_and_drag_steps_send_real_input(self):
        server = FakeServer({})
        sent = []

        def call(cmd, args=None, timeout=None):
            if cmd.startswith("ui_"):
                sent.append((cmd, args, timeout))
            return server.call(cmd, args, timeout)
        steps = [smoke.Step("tap", tap="hello++"), smoke.Step("pop", drag=("@1,420", "@300,420", 2000)),
                 smoke.Step("back", back=True)]
        with mock.patch.object(smoke.client, "call", call), \
                mock.patch.dict(smoke.SCENARIOS, {"T": [smoke.Scenario("s", steps)]}), \
                mock.patch.dict(smoke.STARTUP, {"T": "loaded"}):
            self.assertEqual(smoke.run("T", [], lambda: 1, out=lambda _: None), 0)
            self.assertEqual(smoke.listing("T").splitlines()[1:3],
                             ["  tap 'hello++'", "  drag '@1,420' to '@300,420' in 2000 ms"])
        self.assertEqual(sent[:2], [("ui_tap", {"arg": "hello++"}, 30),
                                    ("ui_drag", {"arg": "@1,420", "text": "@300,420", "ms": 2000}, 32)])


class SmokeDebugTest(unittest.TestCase):
    STEPS = [smoke.Step("attach", dbg=("attach", {}), says="attached"),
             smoke.Step("bp", dbg=("bp", {"op": "add"}), says="breakpoint"),
             smoke.Step("stop", dbg=("wait", {"at": "f:1"}), says="matched"),
             smoke.Step("detach", dbg=("detach", {}), says="detached")]
    REPLIES = {"attach": "attached to pid 1", "bp": "breakpoint 4: f:1", "wait": "matched --stop", "detach": "detached"}

    def run_smoke(self, **replies):
        calls = []

        def call(cmd, args=None, timeout=None):
            calls.append((cmd, args or {}))
            if cmd == "log":
                return {"code": 0, "text": "0 matches"}
            return {"code": 0, "text": {**self.REPLIES, **replies}.get(cmd, ""), "cursor": 1}
        with mock.patch.object(smoke.client, "call", call), \
                mock.patch.dict(smoke.SCENARIOS, {"T": [smoke.Scenario("s", self.STEPS)]}), \
                mock.patch.dict(smoke.STARTUP, {"T": "loaded"}):
            return smoke.run("T", [], lambda: 1, out=lambda _: None), calls

    def test_a_passing_run_detaches_once(self):
        rc, calls = self.run_smoke()
        self.assertEqual(rc, 0)
        self.assertEqual([c for c, _ in calls].count("detach"), 1)

    def test_another_reply_fails_and_lets_the_app_go(self):
        rc, calls = self.run_smoke(wait="stopped elsewhere")
        self.assertEqual(rc, 1)
        self.assertEqual(calls[-2:], [("detach", {}), ("bp", {"op": "rm", "spec": "4"})])


class ExecGuardTest(unittest.TestCase):
    def test_parked_in_kernel(self):
        self.assertTrue(parked_in_kernel("com.apple.root.default-qos", "libsystem_kernel.dylib"))
        self.assertTrue(parked_in_kernel(None, "libsystem_kernel.dylib"))
        self.assertFalse(parked_in_kernel("com.apple.main-thread", "libsystem_kernel.dylib"))
        self.assertFalse(parked_in_kernel(None, "Dine"))


if __name__ == "__main__":
    unittest.main()
