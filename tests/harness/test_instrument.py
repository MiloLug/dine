# SPDX-License-Identifier: MIT
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import common  # noqa: F401  (sys.path for dine)
import instrument
from dine import iosdrive
from dine.dbg.targets.base import CmdError


def status(package: str, test: str, code: int, total: int = 1) -> str:
    return "".join(f"[{package}] {line}\n" for line in (
        "INSTRUMENTATION_STATUS: class=a.B", f"INSTRUMENTATION_STATUS: numtests={total}",
        f"INSTRUMENTATION_STATUS: test={test}", f"INSTRUMENTATION_STATUS_CODE: {code}"))


def started(package: str, test: str = "t", total: int = 1) -> str:
    return status(package, test, 1, total)


def ended(package: str, test: str = "t", total: int = 1) -> str:
    return status(package, test, 0, total)


def code(package: str) -> str:
    return f"[{package}] INSTRUMENTATION_CODE: -1\n"


def passing(package: str, delist: float = 1) -> list:
    return [(0, "print", started(package)), (0.5, "print", ended(package) + code(package)), (delist, "end", None)]


class Clock:
    def __init__(self):
        self.now = 0.0

    def monotonic(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.now += seconds


class Dine:
    """One launched Dine: its apps follow their scripts, (seconds after the start, action, argument) lines."""

    def __init__(self, phone: "Phone", number: int):
        self.phone, self.number = phone, number
        self.output = b""
        self.apps: dict[str, dict] = {}
        self.dead = False
        self.marks: list[tuple[float, int]] = []   # asked for and not yet written
        self.footprint = 5 << 20

    def advance(self) -> None:
        now = self.phone.clock.now
        due = sorted((app["start"] + at, apk, i) for apk, app in self.apps.items()
                     for i, (at, _, _) in enumerate(app["script"]) if i not in app["done"] and app["start"] + at <= now)
        for at, apk, i in due:
            app = self.apps[apk]
            app["done"].add(i)
            _, action, arg = app["script"][i]
            self.write_marks(at)
            if action == "print":
                self.output += arg.encode()
            elif action == "ending":
                app["listed"], app["ending"] = False, True
            elif action == "end":
                app["listed"] = app["ending"] = False
            elif action == "stopped":
                app["listed"], app["ending"], app["stopped"] = False, False, arg
            elif action == "back":
                app["front"] = False
            elif action == "footprint":
                self.footprint = arg
            elif action == "die":
                self.dead = True
        self.write_marks(now)

    def write_marks(self, until: float) -> None:
        for at, number in [m for m in self.marks if m[0] <= until]:
            self.marks.remove((at, number))
            self.output += f"artbridge: mark {number}\n".encode()

    def reply(self, line: str) -> dict:
        self.advance()
        verb, _, rest = line.partition(" ")
        self.phone.sent.append((self.number, self.phone.clock.now, verb, rest))
        if self.phone.unsent.get(verb, 0):
            self.phone.unsent[verb] -= 1
            raise iosdrive.Unsent("no usbmux connection")
        if self.dead:
            raise iosdrive.Down("Dine's control didn't answer")
        if verb == "instrument":
            apk = json.loads(rest)["apk"]
            if apk in self.phone.refused:
                raise CmdError(f"{apk} didn't start")
            for app in self.apps.values():
                app["front"] = False
            self.apps[apk] = {"script": self.phone.scripts[apk], "start": self.phone.clock.now, "done": set(),
                              "front": True, "listed": True, "ending": False, "stopped": None}
            self.advance()
        elif verb == "output":
            start = json.loads(rest)["from"]
            data = self.output[start:start + self.phone.page]
            if (end := data.rfind(b"\n")) >= 0:
                data = data[:end + 1]
            elif len(data) < self.phone.page:
                data = b""
            return {"ok": True, "text": data.decode(), "next": start + len(data), "footprint": self.footprint}
        elif verb == "apps":
            listed = [{"apk": apk, "front": a["front"]} for apk, a in self.apps.items() if a["listed"]]
            stopped = [{"apk": apk, "front": False, "stopped": a["stopped"]} for apk, a in self.apps.items() if a["stopped"]]
            return {"ok": True, "apps": listed + stopped, "ending": [apk for apk, a in self.apps.items() if a["ending"]]}
        elif verb == "mark":
            if self.phone.mark_delay is not None:
                self.marks.append((self.phone.clock.now + self.phone.mark_delay, json.loads(rest)["id"]))
        elif verb == "minimize":
            for app in self.apps.values():
                app["front"] = False
        elif verb == "restore":
            self.apps[rest]["front"] = True
        elif verb == "settled":
            self.dead = self.dead or self.phone.dies_settled
            return {"ok": True, "settled": True}
        return {"ok": True}


class Phone(iosdrive.Phone):
    subsystem = "dev.dine.Dine"

    def __init__(self, events: Path, scripts: dict[str, list], page: int):
        self.events, self.scripts, self.page = events, scripts, page
        self.clock = Clock()
        self.dines: list[Dine] = []
        self.envs: list[dict] = []
        self.sent: list[tuple[int, float, str, str]] = []
        self.unsent: dict[str, int] = {}
        self.stacked: list[Path] = []
        self.refused: set[str] = set()
        self.mark_delay: float | None = 0   # None: no mark is ever written
        self.dies_settled = False

    def launch(self, control, env=None, note=None):
        self.envs.append(env)
        self.dines.append(Dine(self, len(self.dines) + 1))
        return len(self.dines), 0

    def alive(self, pid):
        return not self.dines[pid - 1].dead

    def stacks(self, path):
        self.stacked.append(path)

    def control(self, line, timeout=10):
        return self.dines[-1].reply(line)


ONE, OTHER = instrument.PAIR


class RunSuitesTest(unittest.TestCase):
    def setup(self, scripts: dict[str, list], page: int = 65536):
        """scripts: suite name to its app's script; the package is `p.` and the name's last part without hyphens."""
        d = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (d / "events.jsonl").write_text("")
        self.suites = []
        for name in sorted(scripts):
            (d / "src" / name).mkdir(parents=True)
            (d / "src" / name / "AndroidManifest.xml").write_text(f'<manifest package="{self.package(name)}"/>')
            self.suites.append(d / "src" / name)
        self.phone = Phone(d / "events.jsonl", {f"dev/app-code/{n}.apk": s for n, s in scripts.items()}, page)
        self.enterContext(mock.patch.object(instrument.appcode, "SUITES", d / "src"))
        self.enterContext(mock.patch.object(instrument, "time", self.phone.clock))
        self.enterContext(mock.patch.object(iosdrive, "time", self.phone.clock))
        self.enterContext(mock.patch.object(iosdrive.Run, "control", staticmethod(self.phone.control)))
        self.work = d / "run"
        self.printed = []

    @staticmethod
    def package(name: str) -> str:
        return "p." + name.rpartition("/")[2].replace("-", "")

    def run_suites(self) -> dict:
        done = instrument.run_suites(self.suites, self.work, self.phone, out=self.printed.append)
        rows = {name: (result, status) for name, result, status in done}
        self.shared, self.shared_status = rows.pop("dine")
        return rows

    def verbs(self, *wanted: str) -> list:
        return [(dine, verb, rest) for dine, _, verb, rest in self.phone.sent if verb in wanted]

    def started(self) -> list:
        return [(dine, json.loads(rest)["apk"].removeprefix("dev/app-code/").removesuffix(".apk")) for dine, _, rest in self.verbs("instrument")]

    def test_apps_one_after_another_in_one_dine(self):
        self.setup({"a": passing("p.a"), "b": passing("p.b")})
        done = self.run_suites()
        self.assertEqual({"a": "pass", "b": "pass"}, {n: s for n, (_, s) in done.items()})
        self.assertEqual({"a.B#t": "pass"}, done["a"][0].tests)
        self.assertEqual([(1, "a"), (1, "b")], self.started())
        self.assertEqual({"apk": "dev/app-code/a.apk", "runner": "android.test.InstrumentationTestRunner", "title": "a"},
                         json.loads(self.verbs("instrument")[0][2]))
        self.assertEqual([{"ATL_WATCH_LIMITS": "60000,120000", "DINE_TEST_PROCESS_MODE": "one-process"}], self.phone.envs)
        self.assertEqual(started("p.a") + ended("p.a") + code("p.a") + "artbridge: mark 1\n",
                         (self.work / "a/output").read_text())
        self.assertEqual(("pass", []), (self.shared_status, self.shared.problems))
        self.assertRegex((self.work / "a/times.tsv").read_text(), r"^a\.B#t\t\d+\.\d\n$")
        rows = [line.split("\t") for line in (self.work / "apps.tsv").read_text().splitlines()]
        self.assertEqual([["a", "1", "pass", "5", "1"], ["b", "1", "pass", "5", "1"]], [[r[0], *r[2:]] for r in rows])
        self.assertEqual(2, len(self.printed))

    def test_all_pages_of_a_burst_are_read_and_joined(self):
        burst = "".join(started("p.a", f"t{i}", 20) + ended("p.a", f"t{i}", 20) for i in range(20))
        self.setup({"a": [(0.3, "print", burst + code("p.a")), (0.3, "end", None)]}, page=90)
        result, status_ = self.run_suites()["a"]
        self.assertEqual(("pass", []), (status_, result.problems))
        self.assertEqual({f"a.B#t{i}": "pass" for i in range(20)}, result.tests)

    def test_the_end_code_before_apps_lets_go_of_the_app_and_after(self):
        for delist in (0.3, 3):
            with self.subTest(delist=delist):
                self.setup({"a": passing("p.a", delist)})
                self.assertEqual("pass", self.run_suites()["a"][1])

    def test_late_output_counts_after_the_app_left_the_list(self):
        self.setup({"a": [(0, "print", started("p.a")), (0.3, "end", None), (0.8, "print", ended("p.a") + code("p.a"))]})
        self.assertEqual("pass", self.run_suites()["a"][1])

    def test_an_app_that_left_without_its_end_code_fails(self):
        self.setup({"a": [(0, "print", started("p.a")), (0.3, "end", None)]})
        result, status_ = self.run_suites()["a"]
        self.assertEqual("fail", status_)
        self.assertIn("no INSTRUMENTATION_CODE: -1", result.problems)

    def test_an_app_that_doesnt_end_is_a_problem_and_the_next_gets_a_new_dine(self):
        self.setup({"a": passing("p.a", delist=1000), "b": passing("p.b")})
        done = self.run_suites()
        self.assertEqual(("fail", ["didn't end"]), (done["a"][1], done["a"][0].problems))
        self.assertEqual([(1, "a"), (2, "b")], self.started())

    def test_a_cleared_exception_fails_the_suite(self):
        self.setup({"a": [(0, "print", "atl: app exception cleared:\n"), *passing("p.a")]})
        self.assertEqual("fail", self.run_suites()["a"][1])

    def test_a_pair_runs_side_by_side(self):
        # each ends only after both have started
        def half(package: str, wait: float) -> list:
            return [(0, "print", started(package)), (wait, "print", ended(package) + code(package)), (wait, "end", None)]
        self.setup({ONE: half("p.target25", 5), OTHER: half("p.target29", 1)})
        done = self.run_suites()
        self.assertEqual(["pass", "pass"], [s for _, s in done.values()])
        order = [v for _, v, _ in self.verbs("instrument", "minimize", "settled", "restore")]
        self.assertEqual(["instrument", "minimize", "settled", "instrument"], order)
        self.assertLess(self.verbs_at("instrument")[1], 5)

    def verbs_at(self, verb: str) -> list:
        return [at for _, at, v, _ in self.phone.sent if v == verb]

    def test_one_of_a_pair_runs_alone(self):
        self.setup({OTHER: passing("p.target29")})
        self.assertEqual("pass", self.run_suites()[OTHER][1])
        self.assertEqual([], self.verbs("minimize"))

    def test_an_app_sent_back_is_restored_once_its_test_ended(self):
        self.setup({"a": [(0, "print", started("p.a")), (1, "back", None), (5, "print", ended("p.a")),
                          (8, "print", code("p.a")), (8, "end", None)]})
        self.assertEqual("pass", self.run_suites()["a"][1])
        restores = self.verbs_at("restore")
        self.assertEqual(1, len(restores))
        self.assertTrue(5 <= restores[0] < 6, restores)

    def test_a_stall_is_a_timeout_and_the_next_app_gets_a_new_dine(self):
        self.setup({"a": [(0, "print", started("p.a"))], "b": passing("p.b")})
        done = self.run_suites()
        self.assertEqual(["timeout", "pass"], [s for _, s in done.values()])
        self.assertEqual([(1, "a"), (2, "b")], self.started())
        self.assertEqual([(1, "dump", "dev/app-code/a.apk")], self.verbs("dump"))
        self.assertEqual([self.work / "stacks-1"], self.phone.stacked)
        self.assertTrue(120 <= self.verbs_at("dump")[0] < 122)

    def test_a_dead_dine_is_a_crash_and_the_others_go_on_in_a_new_one(self):
        self.setup({"a": passing("p.a"), "b": [(0, "print", started("p.b")), (1, "die", None)], "c": passing("p.c")})
        done = self.run_suites()
        self.assertEqual(["pass", "crash", "pass"], [s for _, s in done.values()])
        self.assertEqual([(1, "a"), (1, "b"), (2, "c")], self.started())

    def killed_after_each_app(self) -> dict:
        real = instrument.Runner.finish

        def finish(runner, *args):
            real(runner, *args)
            self.phone.dines[-1].dead = True
        with mock.patch.object(instrument.Runner, "finish", finish):
            return self.run_suites()

    def test_a_death_between_two_suites_is_no_suites_crash(self):
        self.setup({"a": passing("p.a"), "b": passing("p.b")})
        done = self.killed_after_each_app()
        self.assertEqual(["pass", "pass"], [s for _, s in done.values()])
        self.assertEqual([(1, "a"), (2, "b")], self.started())
        self.assertEqual("crash", self.shared_status)
        self.assertEqual(2, len(self.shared.problems), self.shared.problems)
        self.assertIn("Dine died before b", self.shared.problems[0])

    def test_a_death_after_the_last_app_is_in_the_shared_row(self):
        self.setup({"a": passing("p.a")})
        self.assertEqual("pass", self.killed_after_each_app()["a"][1])
        self.assertEqual("crash", self.shared_status)
        self.assertIn("Dine died after a", self.shared.problems[0])

    def pair(self, first: list | None = None, second: list | None = None) -> None:
        self.setup({ONE: first or passing("p.target25", 3), OTHER: second or passing("p.target29")})

    def test_a_pairs_second_app_has_a_result_when_dine_dies_before_its_start(self):
        self.pair()
        self.phone.dies_settled = True
        done = self.run_suites()
        self.assertEqual(["crash", "crash"], [done[n][1] for n in (ONE, OTHER)])
        self.assertIn("not run: Dine died before its start", done[OTHER][0].problems)
        self.assertEqual([(1, ONE)], self.started())
        self.assertEqual([], self.shared.problems)

    def test_a_pairs_failure_line_counts_for_the_app_it_names(self):
        for name, other in (("target25", "target29"), ("target29", "target25")):
            with self.subTest(name):
                failed = (0.2, "print", f"atl: app failed: A04 p.{name}: java.lang.Error: x\n")
                named = [failed, *passing(f"p.{name}", 3)]
                self.pair(**{"first" if name == "target25" else "second": named})
                done = self.run_suites()
                suite = {"target25": ONE, "target29": OTHER}
                self.assertEqual(("fail", "pass"), (done[suite[name]][1], done[suite[other]][1]))

    def test_a_pairs_line_that_names_no_package_counts_for_both(self):
        self.pair(second=[(0.2, "print", "atl: app exception cleared:\n"), *passing("p.target29")])
        self.assertEqual(["fail", "fail"], [s for _, s in self.run_suites().values()])

    def failing_after(self, line: bytes) -> dict:
        """The run with a line that Dine writes right after each app was graded."""
        real = instrument.Runner.finish

        def finish(runner, *args):
            real(runner, *args)
            self.phone.dines[-1].output += line

        with mock.patch.object(instrument.Runner, "finish", finish):
            return self.run_suites()

    def test_a_failure_after_an_app_was_graded_is_in_the_shared_row(self):
        self.setup({"a": passing("p.a"), "b": passing("p.b")})
        done = self.failing_after(b"atl: D02 -: java.lang.Error: x\n")
        self.assertEqual(["pass", "pass"], [s for _, s in done.values()])
        self.assertEqual(2, len(self.shared.problems), self.shared.problems)

    def test_a_pairs_failure_line_after_its_app_was_graded_counts(self):
        self.pair(second=[*passing("p.target29")[:2], (6, "print", "atl: app failed: A01 p.target25: x\n"), (8, "end", None)])
        self.assertEqual(["pass", "fail"], [s for _, s in self.run_suites().values()])

    def test_only_the_repeated_requests_stay_out_of_the_log(self):
        self.pair()
        self.run_suites()
        log = (self.work / "dine-1.log").read_text()
        for verb in ("instrument", "minimize", "mark"):
            self.assertIn(f"> control {verb}", log)
        for verb in ("output", "apps", "settled"):
            self.assertNotIn(f"> control {verb}", log)

    def test_an_app_that_prints_on_and_on_times_out(self):
        chatter = [(at, "print", "still here\n") for at in range(10, 500, 10)]
        self.setup({"a": [(0, "print", started("p.a")), *chatter], "b": passing("p.b")})
        done = self.run_suites()
        self.assertEqual(["timeout", "pass"], [s for _, s in done.values()])
        self.assertIn("still ran after 300 s", done["a"][0].problems)
        self.assertTrue(300 <= self.verbs_at("dump")[0] < 302, self.verbs_at("dump"))
        self.assertEqual([(1, "a"), (2, "b")], self.started())

    def test_an_app_is_graded_once_its_end_has_run(self):
        self.setup({"a": [*passing("p.a")[:2], (1, "ending", None), (4, "print", "atl: D02 -: java.lang.Error: x\n"),
                          (5, "end", None)]})
        self.assertEqual("fail", self.run_suites()["a"][1])

    def test_an_end_that_takes_too_long_is_a_problem(self):
        self.setup({"a": [(0, "print", started("p.a")), (0.5, "ending", None)]})
        result, status_ = self.run_suites()["a"]
        self.assertEqual("fail", status_)
        self.assertIn("didn't end", result.problems)

    def test_a_stopped_app_fails_with_its_code(self):
        self.setup({"a": [*passing("p.a")[:2], (1, "stopped", "A04")]})
        result, status_ = self.run_suites()["a"]
        self.assertEqual(("fail", ["stopped: A04"]), (status_, result.problems))

    def test_output_and_footprint_behind_the_end_are_the_apps(self):
        self.setup({"a": [*passing("p.a"), (1.5, "print", "atl: D02 -: java.lang.Error: x\n"), (1.5, "footprint", 9 << 20)]})
        self.phone.mark_delay = 1
        self.assertEqual("fail", self.run_suites()["a"][1])
        self.assertEqual("9", (self.work / "apps.tsv").read_text().split("\t")[4])

    def test_a_mark_that_never_comes_is_asked_again_and_is_in_the_shared_row(self):
        self.setup({"a": passing("p.a")})
        self.phone.mark_delay = None
        self.assertEqual("pass", self.run_suites()["a"][1])
        asked = [json.loads(rest)["id"] for _, _, rest in self.verbs("mark")]
        self.assertEqual(len(asked), len(set(asked)))
        self.assertEqual(8, len(asked))   # 4 behind the app, 4 behind the last one
        self.assertEqual("fail", self.shared_status)
        self.assertIn("never came", self.shared.problems[0])

    def test_a_new_dine_that_refuses_its_first_app_is_dropped(self):
        self.setup({"a": passing("p.a"), "b": passing("p.b")})
        self.phone.refused = {"dev/app-code/a.apk"}
        done = self.run_suites()
        self.assertEqual(["fail", "pass"], [s for _, s in done.values()])
        self.assertEqual([(1, "a"), (2, "b")], self.started())

    def test_unsent_is_asked_again(self):
        self.setup({"a": passing("p.a")})
        self.phone.unsent = {"output": 3, "apps": 1}
        self.assertEqual("pass", self.run_suites()["a"][1])
        self.assertEqual(1, len(self.phone.dines))

    def test_a_link_that_stays_down_aborts_the_run(self):
        self.setup({"a": passing("p.a")})
        self.phone.unsent = {"output": 10 ** 6}
        with self.assertRaises(iosdrive.Abort):
            self.run_suites()


if __name__ == "__main__":
    unittest.main()
