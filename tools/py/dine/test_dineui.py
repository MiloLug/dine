# SPDX-License-Identifier: MIT
import json
import re
import unittest
from unittest import mock

from dine import dineui
from dine.dbg.targets.ios import parked_in_kernel
from dine.paths import ROOT


class DineUiTableTest(unittest.TestCase):
    def test_table_shape(self):
        scenarios = dineui.table("Dine")
        names = [sc.name for sc in scenarios]
        self.assertEqual(len(names), len(set(names)))
        for sc in scenarios:
            self.assertTrue(sc.steps, sc.name)
            self.assertTrue(sc.needs_clean or not sc.env, f"{sc.name}: a running Dine takes no variables")
            last = sc.steps[-1]
            self.assertTrue(sc.quits or last.back or last.action == "Home" or "Add App" in last.ui,
                            f"{sc.name} must end back on the launcher")
            for st in sc.steps:
                if st.action == "Home":
                    self.assertIn("Add App", st.ui, f"{sc.name}: {st.title}: a log line alone isn't the launcher")
            for st in sc.steps:
                for rx in st.ok + st.fail:
                    re.compile(rx)
            for rx in sc.fatal:
                re.compile(rx)
            # a forbidden line counts up to the end of the next step: it must wait for a line, and none
            # of its own may be forbidden
            for st, after in zip(sc.steps, [*sc.steps[1:], None]):
                if st.fail and not (st.ok or st.ui or st.gone or st.away):   # away lasts long enough for its lines
                    self.assertTrue(after and after.ok, f"{sc.name}: {st.title}: no next step that waits for a line")
                for ok in after.ok if after else ():
                    for rx in st.fail:
                        self.assertIsNone(re.search(rx, ok), f"{sc.name}: {after.title}: {ok!r} is forbidden by "
                                                             f"{st.title!r}")

    def test_scenarios_by_name_and_area(self):
        a, b, c = (dineui.Scenario(name, area, []) for name, area in (("a", "x"), ("b", "y"), ("c", "x")))
        for names, want in (([], [a, b, c]), (["x"], [a, c]), (["y", "a"], [a, b]), (["a", "x"], [a, c])):
            with self.subTest(names):
                self.assertEqual(dineui.pick([a, b, c], names), want)
        with self.assertRaisesRegex(dineui.DineError, "area z; there are: a, b, c; areas: x, y"):
            dineui.pick([a, b, c], ["a", "z"])

    def test_an_area_is_one_of_the_suites_or_dines_own(self):
        tests = ROOT / "dine-atl/tests"
        folders = {p.name for suite in ("app-ui", "app-code") for p in (tests / suite).iterdir() if p.is_dir()}
        self.assertLessEqual({sc.area for sc in dineui.table("Dine")}, folders | {"windows", "launcher", "debugger"})

    def test_a_step_names_only_apps_that_dine_has(self):
        view = (ROOT / "apps/Dine/Sources/Dine/Dev/AtlView.swift").read_text()
        tiles = {m[2] or m[1] for m in re.finditer(r'tile\("([^"]+)".*?(?:title: "([^"]+)")?\)?$', view, re.M)}
        for sc in dineui.table("Dine"):
            started = [json.loads(st.control.removeprefix("start ")) for st in sc.steps if (st.control or "").startswith("start ")]
            names = {s["title"] for s in started} | {st.tap for st in sc.steps if st.tap in tiles}
            bundled = {s["apk"].removeprefix("dev/") for s in started}
            for s in started:
                source = re.sub(r"\.apk$", "", s["apk"].removeprefix("dev/"))
                self.assertTrue((ROOT / "dine-atl/tests/app-ui/apks" / source / "src" / f"{s['activity']}.java").exists(), s)
            for st, after in zip(sc.steps, sc.steps[1:]):
                if st.tap == "atl":
                    self.assertIn(after.tap, tiles, f"{sc.name}: {after.title}")
            for st in sc.steps:
                with self.subTest(sc.name, step=st.title):
                    for rx in st.ok:
                        name = (re.match(r"nav: app (?:ended|ending) (.+?)(?: \d+)?$", rx) or re.match(r"nav: container shown (.+)", rx)
                                or re.match(r"nav: (.+) runs already", rx))
                        self.assertTrue(name is None or name[1] in names, rx)
                    said = (st.says or "").replace("\\", "") + (st.control if (st.control or "").startswith(("close ", "restore ")) else "")
                    self.assertLessEqual(set(re.findall(r"[\w-]+\.apk", said)), bundled)

    def test_fail_hit_reads_the_matched_condition(self):
        fail = ("art main threw", r"atl app main returned (?!0\b)")
        self.assertEqual(dineui.fail_hit("matched --log-re 'art main threw':\n  #5 …", fail), "art main threw")
        self.assertIsNone(dineui.fail_hit("matched --log-re 'jni args ok':\n  #5 …", fail))
        stale = "warning: the server runs older dbg code: …\nmatched --log-re 'art main threw':\n  #5 …"
        self.assertEqual(dineui.fail_hit(stale, fail), "art main threw")
        self.assertIsNone(re.search(fail[1], "atl app main returned 0"))
        self.assertIsNotNone(re.search(fail[1], "atl app main returned -1"))



class FakeServer:
    """The debug server as dineui.run uses it: a UI action logs the lines scripted for its argument and
    shows the labels scripted for it."""

    def __init__(self, activations: dict[str, list[str]], screens: dict[str, list[str]] | None = None):
        self.activations, self.screens, self.log, self.mark = activations, screens or {}, ["loaded 0 apps"], 0
        self.labels = self.screens.get("", ["Add App"])
        self.others: list[str] = []   # lines of another process
        self.late: list[str] = []   # lines that arrive at the next action, after this one's checks

    def call(self, cmd, args=None, timeout=None, max_lines=60):
        args = args or {}
        if cmd.startswith("ui_") and cmd != "ui_ls":
            what = args.get("arg") or cmd
            self.mark = len(self.log)
            self.log += self.late
            self.late = []
            self.log += self.activations.get(what, [])
            self.labels = self.screens.get(what, self.labels)
            return {"code": 0, "text": f"ran {what!r}"}
        if cmd == "ui_ls":
            return {"code": 0, "text": "\n".join(f"#{i} {label}" for i, label in enumerate(self.labels))
                    or "(no accessibility elements)"}
        if cmd == "wait" and "ui" in args:
            shown = any(label.startswith(args["ui"][0]) for label in self.labels)
            return {"code": 0 if shown else 2, "text": "matched --ui" if shown else "timeout"}
        if cmd == "wait":
            for line in self.log[self.mark:]:
                for pattern in args["log_re"]:
                    if re.search(pattern, line):
                        return {"code": 0, "text": f"matched --log-re {pattern!r}: {line}"}
            return {"code": 2, "text": "timeout"}
        if cmd == "log":
            hits = [line for line in self.log[args["since"]:] if not ("pid" in args and line in self.others) and re.search(args["pattern"], line, re.I)]
            return {"code": 0, "text": "\n".join([f"{len(hits)} matches", *hits[-args["n"]:], f"cursor {len(self.log)}"])}
        return {"code": 0, "text": "", "cursor": len(self.log)}


class WindowRequestTest(unittest.TestCase):
    def test_codes_are_all_and_in_order(self):
        def reply(*shown):
            return json.dumps({"ok": True, "windows": [{"buttons": ["Close"], "code": c, "title": "x"} for c in shown]},
                              sort_keys=True)
        self.assertRegex(reply("A01", "A07"), dineui.codes("A01", "A07"))
        for other in ((), ("A01",), ("A07", "A01"), ("A01", "A07", "A04"), ("A04", "A01", "A07"), ("A01", "A04", "A07")):
            self.assertNotRegex(reply(*other), dineui.codes("A01", "A07"))


class DineUiRunTest(unittest.TestCase):
    STEPS = [dineui.Step("go", activate="go", ok=("done",), fail=("bad",)),
             dineui.Step("quiet", activate="quiet", fail=("bad",)),
             dineui.Step("back", back=True)]

    def setUp(self):
        self.enterContext(mock.patch.object(dineui.iosdrive, "control", return_value={"ok": True, "settled": True}))

    def run_dineui(self, steps=None, screens=None, late=None, fatal=(), **activations) -> tuple[int, str]:
        server = FakeServer({"go": ["done"], "quiet": [], **activations}, screens)
        lines = []

        def call(cmd, args=None, timeout=None, max_lines=60):
            if late and cmd.startswith("ui_") and (args or {}).get("arg") in late:
                server.late = late[args["arg"]]
            return server.call(cmd, args, timeout)
        with mock.patch.object(dineui.client, "call", call), \
                mock.patch.object(dineui.time, "sleep"), mock.patch.object(dineui, "GONE_WAIT", 0), \
                mock.patch.dict(dineui.SCENARIOS, {"T": [dineui.Scenario("s", "x", steps or self.STEPS, fatal=fatal)]}), \
                mock.patch.dict(dineui.STARTUP, {"T": "loaded"}):
            return dineui.run("T", [], lambda env: 1, out=lines.append), "\n".join(lines)

    def test_clean_run_passes(self):
        self.assertEqual(self.run_dineui()[0], 0)

    def test_a_fresh_process_after_another_scenario(self):
        server = FakeServer({"go": ["done"], "quiet": []})
        launches = []

        def relaunch(env):
            launches.append(env)
            server.mark = len(server.log)
            server.log.append("loaded 0 apps")
            return len(launches)
        scenarios = [dineui.Scenario("a", "x", self.STEPS, needs_clean=True), dineui.Scenario("b", "x", self.STEPS),
                     dineui.Scenario("c", "x", self.STEPS, needs_clean=True, env={"X": "1"}), dineui.Scenario("d", "x", self.STEPS)]
        with mock.patch.object(dineui.client, "call", server.call), \
                mock.patch.dict(dineui.SCENARIOS, {"T": scenarios}), mock.patch.dict(dineui.STARTUP, {"T": "loaded"}):
            self.assertEqual(dineui.run("T", [], relaunch, out=lambda _: None), 0)
        self.assertEqual(launches, [{}, {"X": "1"}, {}])   # before a, c and d (c's variables would stay), not before b

    def run_control(self, says, *replies) -> tuple[int, str]:
        with mock.patch.object(dineui.iosdrive, "control", side_effect=replies) as sent:
            result = self.run_dineui([dineui.Step("ask", control="windows", says=says)])
        self.assertEqual(sent.call_args_list, [mock.call("windows", 10)] * len(replies))
        return result

    def test_a_control_request_and_its_reply(self):
        self.assertEqual(self.run_control('"text": "ñ"', {"ok": True, "text": "ñ"})[0], 0)
        self.assertEqual(self.run_control('"text": "n"', {"ok": True, "text": "ñ"})[0], 1)
        rc, text = self.run_control(None, dineui.iosdrive.CmdError("no such event"))
        self.assertEqual((rc, "s: ask: FAILED: no such event" in text), (1, True))
        late = dineui.iosdrive.Unsent("no usbmux connection")
        self.assertEqual(self.run_control(None, late, {"ok": True})[0], 0)   # the link stalls now and then: once more
        self.assertEqual(self.run_control(None, late, late)[0], 1)

    def test_a_busy_control_is_asked_again(self):
        busy, wrong = dineui.iosdrive.CmdError("x is in front: minimize it first"), dineui.iosdrive.CmdError("x didn't start")
        for replies, rc in (([busy, busy, {"ok": True}], 0), ([busy, wrong], 1)):
            with self.subTest(replies), mock.patch.object(dineui.iosdrive, "control", side_effect=replies) as sent:
                self.assertEqual(self.run_dineui([dineui.Step("ask", control="start", busy="is in front")])[0], rc)
                self.assertEqual(sent.call_count, len(replies))

    def test_missing_ok_line_fails(self):
        self.assertEqual(self.run_dineui(go=["other"])[0], 1)

    def test_fail_line_before_the_ok_line_fails(self):
        rc, text = self.run_dineui(go=["bad", "done"])
        self.assertEqual((rc, "s: go: FAILED (bad)" in text), (1, True))

    def test_fail_line_after_the_ok_line_fails(self):
        rc, text = self.run_dineui(go=["done", "bad"])
        self.assertEqual((rc, "s: go: FAILED ('bad': bad)" in text), (1, True))

    def test_fail_line_in_a_step_that_waits_for_nothing_fails(self):
        rc, text = self.run_dineui(quiet=["bad"])
        self.assertEqual((rc, "s: quiet: FAILED" in text), (1, True))

    def test_fatal_line_fails_the_scenario(self):
        rc, text = self.run_dineui(quiet=["E/art: java.lang.UnsatisfiedLinkError: No implementation found"])
        self.assertEqual((rc, "s: FAILED: 'UnsatisfiedLinkError'" in text), (1, True))
        for line in ("atl: app failed: A01 a.b: java.lang.Error: x", "atl: D02 again, thread x"):
            with self.subTest(line):
                self.assertEqual(self.run_dineui(quiet=[line])[0], 1)

    def test_a_fatal_line_as_dine_opens_fails_the_first_scenario(self):
        server = FakeServer({"go": ["done"], "quiet": []})

        def relaunch(env):
            server.mark = len(server.log)
            server.log += ["atl: app failed: D03 -: no VM", "loaded 0 apps"]
            return 1
        lines = []
        with mock.patch.object(dineui.client, "call", server.call), \
                mock.patch.dict(dineui.SCENARIOS, {"T": [dineui.Scenario("s", "x", self.STEPS)]}), mock.patch.dict(dineui.STARTUP, {"T": "loaded"}):
            self.assertEqual(dineui.run("T", [], relaunch, out=lines.append), 1)
        self.assertIn("s: FAILED: 'atl: app failed: ': atl: app failed: D03 -: no VM", "\n".join(lines))

    def test_a_late_fatal_line_of_the_dine_before_is_not_this_ones(self):
        server = FakeServer({"go": ["done"], "quiet": []})
        server.others = ["FATAL EXCEPTION: of the last one"]

        def relaunch(env):
            server.log += [*server.others, "loaded 0 apps"]
            return 1
        with mock.patch.object(dineui.client, "call", server.call), \
                mock.patch.dict(dineui.SCENARIOS, {"T": [dineui.Scenario("s", "x", self.STEPS)]}), mock.patch.dict(dineui.STARTUP, {"T": "loaded"}):
            self.assertEqual(dineui.run("T", [], relaunch, out=lambda _: None), 0)

    def test_a_log_that_cant_be_read_is_no_pass(self):
        server = FakeServer({"go": ["done"], "quiet": []})

        def call(cmd, args=None, *a, **kw):
            if cmd == "log" and "pid" in args:
                return {"code": 1, "text": "the log is gone"}
            return server.call(cmd, args, *a, **kw)

        def relaunch(env):
            server.log.append("loaded 0 apps")
            return 1
        said = []
        with mock.patch.object(dineui.client, "call", call), \
                mock.patch.dict(dineui.SCENARIOS, {"T": [dineui.Scenario("s", "x", self.STEPS)]}), mock.patch.dict(dineui.STARTUP, {"T": "loaded"}):
            self.assertEqual(dineui.run("T", [], relaunch, out=said.append), 1)
        self.assertIn("s: FAILED: no look at the log: the log is gone", "\n".join(said))

    def test_a_scenario_has_to_print_its_own_fatal_lines_and_no_others(self):
        own = ("atl: app failed: A01 a: ", "FATAL EXCEPTION: ")
        lines = ["FATAL EXCEPTION: main", "atl: app failed: A01 a: x"]
        self.assertEqual(self.run_dineui(fatal=own, quiet=lines), (0, mock.ANY))
        rc, text = self.run_dineui(fatal=own, quiet=[*lines, "atl: app failed: A01 b: x"])
        self.assertEqual((rc, "s: FAILED: 'atl: app failed: ': atl: app failed: A01 b: x" in text), (1, True))
        rc, text = self.run_dineui(fatal=own, quiet=lines[:1])
        self.assertEqual((rc, "s: FAILED: no line 'atl: app failed: A01 a: '" in text), (1, True))

    def test_a_scenario_whose_app_quits(self):
        for runs, rc in ((False, 0), (True, 1)):
            launches = []
            server = FakeServer({"go": ["done"], "quiet": []})

            def relaunch(env):
                launches.append(1)
                server.mark = len(server.log)
                server.log.append("loaded 0 apps")
                return len(launches)
            scenarios = [dineui.Scenario("a", "x", self.STEPS, quits=True), dineui.Scenario("b", "x", self.STEPS)]
            with mock.patch.object(dineui.client, "call", server.call), mock.patch.object(dineui, "GONE_WAIT", 0), \
                    mock.patch.object(dineui.time, "sleep"), \
                    mock.patch.object(dineui.ios, "processes", return_value=[{"pid": 1}] if runs else []), \
                    mock.patch.dict(dineui.SCENARIOS, {"T": scenarios}), mock.patch.dict(dineui.STARTUP, {"T": "loaded"}):
                self.assertEqual(dineui.run("T", [], relaunch, out=lambda _: None), rc)
            self.assertEqual(len(launches), 1 if runs else 2)   # b gets a process of its own

    def test_a_quick_step_taps_where_the_second_label_is_after_the_first_tap(self):
        opened, sent, log = [False], [], []

        def request(line):
            if line == "windows":
                return {"windows": [{"frame": [0, 0, 390, 844]}]}
            if line == "ls":
                if opened[0]:   # the report comes first and has its button's label
                    return {"labels": [[1, "Details"], [1, "Details"], [1, "Copy"]], "frames": [[0, 140, 100, 400], [0, 100, 100, 40], [0, 600, 100, 40]]}
                return {"labels": [[1, "Details"], [1, "Copy"]], "frames": [[0, 300, 100, 40], [0, 360, 100, 40]]}
            sent.append(line)
            return {}
        server = FakeServer({"go": ["done"]})

        def call(cmd, args=None, timeout=None, max_lines=60):
            if cmd == "ui_tap":
                if args["arg"] == ("@50,120" if opened[0] else "@50,320"):
                    opened[0] = not opened[0]
                log.append(args["arg"])
            return server.call(cmd, args, timeout)
        steps = [dineui.Step("quick", quick=("Details", "Copy", 200)), *self.STEPS[::2]]
        with mock.patch.object(dineui.client, "call", call), mock.patch.object(dineui.agent, "request", request), \
                mock.patch.dict(dineui.SCENARIOS, {"T": [dineui.Scenario("s", "x", steps)]}), \
                mock.patch.dict(dineui.STARTUP, {"T": "loaded"}):
            self.assertEqual(dineui.run("T", [], lambda env: 1, out=lambda _: None), 0)
        self.assertEqual(log, ["@50,320", "@50,120"])
        self.assertEqual(sent, [dineui.uidrive.client.gesture_line([[(50, 320, 0), (50, 320, 60)], [(50, 620, 260), (50, 620, 320)]])])

    def test_an_away_step_leaves_the_app_for_that_long(self):
        with mock.patch.object(dineui.ios, "away") as away:
            self.assertEqual(self.run_dineui([dineui.Step("away", away=10), self.STEPS[0], self.STEPS[2]])[0], 0)
        away.assert_called_once_with("T", 10)

    def test_a_forbidden_line_that_comes_during_the_next_step_fails_its_step(self):
        steps = [dineui.Step("quiet", activate="quiet", fail=("bad",)), dineui.Step("go", activate="go", ok=("done",)),
                 dineui.Step("back", back=True)]
        rc, text = self.run_dineui(steps, late={"go": ["bad"]})
        self.assertEqual(rc, 1)
        self.assertIn("s: quiet: FAILED ('bad': bad) by the end of the next step", text)

    def test_a_forbidden_line_counts_only_up_to_the_next_step(self):
        steps = [dineui.Step("quiet", activate="quiet", fail=("bad",)), dineui.Step("go", activate="go", ok=("done",)),
                 dineui.Step("later", activate="later"), dineui.Step("back", back=True)]
        self.assertEqual(self.run_dineui(steps, later=["bad"])[0], 0)

    def test_a_label_that_leaves_the_screen_is_gone(self):
        steps = [dineui.Step("close", activate="close", gone=("back to app",), ui=("Add App",))]
        screens = {"": ["back to app", "Add App"], "close": ["Add App = 1"]}
        self.assertEqual(self.run_dineui(steps, screens)[0], 0)

    def test_a_label_that_stays_fails_its_step(self):
        steps = [dineui.Step("close", activate="close", gone=("back to app",))]
        rc, text = self.run_dineui(steps, {"": ["back to app", "Add App"]})
        self.assertEqual(rc, 1)
        self.assertIn("s: close: FAILED: 'back to app' is still on screen", text)

    def test_gone_is_a_whole_label(self):
        steps = [dineui.Step("close", activate="close", gone=("back to app",))]
        self.assertEqual(self.run_dineui(steps, {"close": ["back to app now", "Add"]})[0], 0)
        self.assertEqual(self.run_dineui(steps, {"close": ["Running apps", "back to app"]})[0], 1)

    def test_an_empty_screen_is_not_gone(self):
        steps = [dineui.Step("close", activate="close", gone=("back to app",))]
        rc, text = self.run_dineui(steps, {"close": []})
        self.assertEqual(rc, 1)
        self.assertIn("no screen to read", text)

    def test_listing_lines_are_whole_labels(self):
        text = "#0 Toolbar\n#1 Running apps\nunder construction\n#2 Name = Ann = B\n#3 Add App"
        self.assertEqual(dineui.listed(text), ["Toolbar", "Running apps\nunder construction", "Name", "Add App"])
        self.assertEqual(dineui.listed("(no accessibility elements)"), [])

    def test_a_ui_label_that_never_shows_fails(self):
        steps = [dineui.Step("open", activate="open", ui=("back to app",))]
        rc, text = self.run_dineui(steps, {"open": ["Add App"]})
        self.assertEqual(rc, 1)
        self.assertIn("s: open: FAILED waiting for 'back to app' on screen", text)

    def test_an_action_step_runs_the_named_action(self):
        sent = []
        steps = [dineui.Step("home", action="Home", ok=("root",), ui=("Add App",))]
        server = FakeServer({"Home": ["root"]})

        def call(cmd, args=None, timeout=None, max_lines=60):
            sent.append((cmd, args))
            return server.call(cmd, args, timeout)
        with mock.patch.object(dineui.client, "call", call), \
                mock.patch.dict(dineui.SCENARIOS, {"T": [dineui.Scenario("s", "x", steps)]}), \
                mock.patch.dict(dineui.STARTUP, {"T": "loaded"}):
            self.assertEqual(dineui.run("T", [], lambda env: 1, out=lambda _: None), 0)
        self.assertIn(("ui_action", {"arg": "Home"}), sent)

    def test_a_scenario_whose_app_must_stay_up_fails_when_it_is_gone(self):
        for procs, rc in (([{"pid": 1}], 0), ([], 1)):
            with mock.patch.object(dineui.ios, "processes", return_value=procs), \
                    mock.patch.object(dineui, "SCENARIOS", {"T": [dineui.Scenario("s", "x", self.STEPS, alive=True)]}):
                server = FakeServer({"go": ["done"], "quiet": []})
                with mock.patch.object(dineui.client, "call", server.call), \
                        mock.patch.dict(dineui.STARTUP, {"T": "loaded"}):
                    self.assertEqual(dineui.run("T", [], lambda env: 1, out=lambda _: None), rc)

    def test_real_input_waits_for_dines_screen(self):
        moves, stands = {"ok": True, "settled": False}, {"ok": True, "settled": True}
        for touch in ({"tap": "go"}, {"drag": ("@1,1", "@2,2", 100)}, {"quick": ("a", "b", 100)}):
            steps = [dineui.Step("tap", **touch), self.STEPS[2]]
            with self.subTest(touch), mock.patch.object(dineui.iosdrive, "control", side_effect=[moves, moves, stands]) as asked, \
                    mock.patch.object(dineui, "tap_quickly", return_value={"code": 0, "text": ""}):
                self.assertEqual(self.run_dineui(steps)[0], 0)
                self.assertEqual(asked.call_count, 3)
        steps = [dineui.Step("tap", tap="go"), self.STEPS[2]]
        with mock.patch.object(dineui.iosdrive, "control", return_value=moves), mock.patch.object(dineui.iosdrive, "SETTLES", 0.01):
            rc, text = self.run_dineui(steps)
        self.assertEqual((rc, "s: tap: FAILED: a present or dismiss still ran" in text), (1, True))
        with mock.patch.object(dineui.iosdrive, "control", side_effect=dineui.iosdrive.NoReply("no answer")):
            self.assertEqual(self.run_dineui(steps)[0], 1)

    def test_tap_and_drag_steps_send_real_input(self):
        server = FakeServer({})
        sent = []

        def call(cmd, args=None, timeout=None, max_lines=60):
            if cmd.startswith("ui_"):
                sent.append((cmd, args, timeout))
            return server.call(cmd, args, timeout)
        steps = [dineui.Step("tap", tap="hello++"), dineui.Step("pop", drag=("@1,420", "@300,420", 2000)),
                 dineui.Step("back", back=True)]
        with mock.patch.object(dineui.client, "call", call), \
                mock.patch.dict(dineui.SCENARIOS, {"T": [dineui.Scenario("s", "x", steps)]}), \
                mock.patch.dict(dineui.STARTUP, {"T": "loaded"}):
            self.assertEqual(dineui.run("T", [], lambda env: 1, out=lambda _: None), 0)
            self.assertEqual(dineui.listing("T").splitlines()[1:3],
                             ["  tap 'hello++'", "  drag '@1,420' to '@300,420' in 2000 ms"])
        self.assertEqual(sent[:2], [("ui_tap", {"arg": "hello++"}, 30),
                                    ("ui_drag", {"arg": "@1,420", "text": "@300,420", "ms": 2000}, 32)])


class DineUiDebugTest(unittest.TestCase):
    STEPS = [dineui.Step("attach", dbg=("attach", {}), says="attached"),
             dineui.Step("bp", dbg=("bp", {"op": "add"}), says="breakpoint"),
             dineui.Step("stop", dbg=("wait", {"at": "f:1"}), says="matched"),
             dineui.Step("detach", dbg=("detach", {}), says="detached")]
    REPLIES = {"attach": "attached to pid 1", "bp": "breakpoint 4: f:1", "wait": "matched --stop", "detach": "detached"}

    def run_dineui(self, **replies):
        calls = []

        def call(cmd, args=None, timeout=None, max_lines=60):
            calls.append((cmd, args or {}))
            if cmd == "log":
                return {"code": 0, "text": "0 matches"}
            return {"code": 0, "text": {**self.REPLIES, **replies}.get(cmd, ""), "cursor": 1}
        with mock.patch.object(dineui.client, "call", call), \
                mock.patch.dict(dineui.SCENARIOS, {"T": [dineui.Scenario("s", "x", self.STEPS)]}), \
                mock.patch.dict(dineui.STARTUP, {"T": "loaded"}):
            return dineui.run("T", [], lambda env: 1, out=lambda _: None), calls

    def test_a_passing_run_detaches_once(self):
        rc, calls = self.run_dineui()
        self.assertEqual(rc, 0)
        self.assertEqual([c for c, _ in calls].count("detach"), 1)

    def test_another_reply_fails_and_lets_the_app_go(self):
        rc, calls = self.run_dineui(wait="stopped elsewhere")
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
