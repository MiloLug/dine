# SPDX-License-Identifier: MIT
import asyncio
import contextlib
import io
import json
import os
import plistlib
import shutil
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from dine import ios, linux
from dine.paths import DineError


class ReleaseFlagTest(unittest.TestCase):
    def test_values(self):
        for value, want in (("", False), ("0", False), ("1", True)):
            with mock.patch.dict(os.environ, {"DINE_RELEASE": value}):
                self.assertEqual(ios.release(), want)
        with mock.patch.dict(os.environ, {"DINE_RELEASE": "true"}):
            with self.assertRaisesRegex(DineError, "DINE_RELEASE='true'"):
                ios.release()

    def test_cli_flag(self):
        from dine import cli
        seen = []
        with mock.patch.dict(os.environ, {"DINE_RELEASE": ""}), \
                mock.patch.object(ios, "tunnel_status", lambda: seen.append(ios.release()) or ""), \
                mock.patch.object(ios, "cmd_lldb", lambda app, suspended, extra: seen.append((ios.release(), extra))), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(cli.main(["ios", "tunnel", "status"]), 0)
            self.assertEqual(cli.main(["--release", "ios", "tunnel", "status"]), 0)
            self.assertEqual(cli.main(["--release", "ios", "lldb", "--", "-o", "bt"]), 0)
        self.assertEqual(seen, [False, True, (True, ["-o", "bt"])])


class AtlHooksTest(unittest.TestCase):
    def build(self, options: list[dict]) -> Path:
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp)
        (tmp / "meson-info").mkdir()
        (tmp / "meson-info/intro-buildoptions.json").write_text(json.dumps(options))
        return tmp

    def test_matching_build(self):
        self.assertIsNone(ios.atl_hooks_problem(self.build([{"name": "test_hooks", "value": True}]), release=False))
        self.assertIsNone(ios.atl_hooks_problem(self.build([{"name": "test_hooks", "value": False}]), release=True))

    def test_mismatch_names_the_build(self):
        problem = ios.atl_hooks_problem(self.build([{"name": "test_hooks", "value": True}]), release=True)
        self.assertIn("test_hooks=true, this is a release build: run tools/dine --release ios build-atl", problem)
        problem = ios.atl_hooks_problem(self.build([{"name": "test_hooks", "value": False}]), release=False)
        self.assertIn("test_hooks=false, this is a dev build: run tools/dine ios build-atl", problem)

    def test_missing_build_or_option(self):
        self.assertIn("no iOS ATL build", ios.atl_hooks_problem(Path(tempfile.gettempdir()) / "no-such-build", False))
        self.assertIn("predates its test_hooks option", ios.atl_hooks_problem(self.build([{"name": "ui", "value": "uikit"}]), False))

class AtlJarsTest(unittest.TestCase):
    def test_the_bundled_jars_of_the_gtk_build_must_be_fresh(self):
        from dine import linux
        with mock.patch.object(ios, "atl_hooks_problem", return_value=None), \
                mock.patch.object(ios, "atl_jars_problem", return_value=None), \
                mock.patch.object(ios.paths, "env", return_value="/prefix"), \
                mock.patch.object(linux, "require_fresh") as fresh:
            ios.check_atl_build()
        targets = fresh.call_args_list[0].args
        self.assertEqual(ios.paths.ATL_GTK_BUILD, targets[0])
        for jar in ("api-impl.jar", "test_runner.jar"):
            self.assertIn(jar, targets[2:])

    def test_staged_jars_must_be_the_linux_builds(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp)
        for d in ("linux", "staged"):
            (tmp / d).mkdir()
            for name in ("api-impl.jar", "framework-res.apk"):
                (tmp / d / name).write_bytes(b"same")
        self.assertIsNone(ios.atl_jars_problem(tmp / "linux", tmp / "staged"))
        (tmp / "linux/api-impl.jar").write_bytes(b"rebuilt")
        self.assertIn("ios build-atl", ios.atl_jars_problem(tmp / "linux", tmp / "staged"))
        (tmp / "staged/framework-res.apk").unlink()
        self.assertIn("ios build-atl", ios.atl_jars_problem(tmp / "linux", tmp / "staged"))


class InstalledTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        (self.tmp / "out/ios/lib").mkdir(parents=True)
        (self.tmp / "out/ios/lib/libart.a").write_bytes(b"1")
        (self.tmp / "apps/App/Sources").mkdir(parents=True)
        (self.tmp / "apps/App/Sources/Main.swift").write_text("a")
        for name, value in (("ROOT", self.tmp), ("OUT", self.tmp / "out"), ("APPS", self.tmp / "apps")):
            patch = mock.patch.object(ios.paths, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    def test_install_must_match_the_checkout(self):
        with self.assertRaisesRegex(DineError, "ios run"):
            ios.check_installed("App")
        (self.tmp / "out/ios/App.installed").write_text(ios.install_fingerprint("App"))
        ios.check_installed("App")
        (self.tmp / "out/ios/lib/libart.a").write_bytes(b"22")
        with self.assertRaisesRegex(DineError, "ios run"):
            ios.check_installed("App")
        (self.tmp / "out/ios/App.installed").write_text(ios.install_fingerprint("App"))
        (self.tmp / "apps/App/Sources/New.swift").write_text("b")
        with self.assertRaisesRegex(DineError, "ios run"):
            ios.check_installed("App")

    def test_install_covers_resources_and_the_payloads_sources(self):
        for name in ("apps/App/Resources/Assets.xcassets/Contents.json", "dine-atl/tests/app-ui/apks/activities/src/A.java",
                     "dine-atl/tests/package/fixtures/driver/src/Main.java", "dine-atl/tests/package/keys/a.p12",
                     "dine-art/tests/runtime/authored/dine-0002-jni-args/src/Main.java",
                     "tests/probes/speed/Speed.java", "tests/probes/speed/natives.cc",
                     "dine-atl/tests/app-code/isolation/target-25/src/A.java"):
            with self.subTest(name):
                (self.tmp / "out/ios/App.installed").write_text(ios.install_fingerprint("App"))
                (self.tmp / name).parent.mkdir(parents=True, exist_ok=True)
                (self.tmp / name).write_text("edited")
                with self.assertRaisesRegex(DineError, "ios run"):
                    ios.check_installed("App")

    def test_the_app_code_suites_expectations_arent_bundled(self):
        (self.tmp / "out/ios/App.installed").write_text(ios.install_fingerprint("App"))
        expectations = self.tmp / "dine-atl/tests/app-code/expectations/ios-arm64-uikit.json"
        expectations.parent.mkdir(parents=True)
        expectations.write_text("{}")
        ios.check_installed("App")

    def test_install_fingerprint_covers_the_agent_sources(self):
        agent = self.tmp / "agent"
        agent.mkdir()
        (agent / "x.mm").write_text("int x;")
        with mock.patch.object(ios, "agent_src", return_value=agent):
            first = ios.install_fingerprint("App")
            os.utime(agent / "x.mm", ns=(1, 1))
            self.assertNotEqual(ios.install_fingerprint("App"), first)

    def test_a_changed_header_renews_the_module_maps(self):
        lib, headers = self.tmp / "apps/App/Sources/CLib/module.modulemap", self.tmp / "out/ios/include/atl"
        lib.parent.mkdir(parents=True)
        headers.mkdir(parents=True)
        lib.write_text('module CLib [system] {\n    header "../../../../out/ios/include/atl/nav.h"\n    link "c"\n}\n')
        (headers / "nav.h").write_text("struct a { int x; };")

        def renewed() -> bool:
            os.utime(lib, ns=(1, 1))
            ios.renew_module_maps("App")
            return lib.stat().st_mtime_ns != 1
        self.assertTrue(renewed())   # nothing known of the last build
        self.assertFalse(renewed())
        (headers / "nav.h").write_text("struct a { int y; };")
        os.utime(headers / "nav.h", ns=(1, 1))   # an installed header keeps its source's time
        self.assertTrue(renewed())
        self.assertFalse(renewed())
        (headers / "included.h").write_text("")
        self.assertTrue(renewed())

    def test_a_golden_edit_needs_no_install(self):
        (self.tmp / "dine-atl/tests/app-ui/apks/activities").mkdir(parents=True)
        (self.tmp / "out/ios/App.installed").write_text(ios.install_fingerprint("App"))
        (self.tmp / "dine-atl/tests/app-ui/goldens").mkdir(parents=True)
        (self.tmp / "dine-atl/tests/app-ui/goldens/views.viewtree").write_text("viewtree: end")
        ios.check_installed("App")


class DeviceDeadlineTest(unittest.TestCase):
    def test_a_device_call_that_never_returns_ends(self):
        rsd = mock.Mock()
        rsd.close = mock.AsyncMock()

        async def hangs(_):
            await asyncio.sleep(5)
        start = time.monotonic()
        with mock.patch("pymobiledevice3.tunneld.api.get_tunneld_devices", mock.AsyncMock(return_value=[rsd])):
            with self.assertRaisesRegex(DineError, "didn't answer within"):
                ios._with_rsd(hangs, timeout=0.2)
        self.assertLess(time.monotonic() - start, 2)
        rsd.close.assert_awaited()

    def test_the_calls_own_timeout_stays_its_own(self):
        rsd = mock.Mock()
        rsd.close = mock.AsyncMock()

        async def times_out(_):
            raise TimeoutError
        with mock.patch("pymobiledevice3.tunneld.api.get_tunneld_devices", mock.AsyncMock(return_value=[rsd])):
            with self.assertRaises(TimeoutError):
                ios._with_rsd(times_out, timeout=5)


class BuildNativeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        lib = self.tmp / "native/dev/probe"
        (lib / "include").mkdir(parents=True)
        (lib / "CMakeLists.txt").write_text("project(probe CXX)\nadd_library(dineprobe STATIC probe.cpp)\n")
        (lib / "include/dineprobe.h").write_text("")
        for name in ("lib/libdineprobe.a", "lib/libart.a", "include/dineprobe.h", "include/jni.h"):
            (self.tmp / "out/ios" / name).parent.mkdir(parents=True, exist_ok=True)
            (self.tmp / "out/ios" / name).write_text("")
        for name, value in (("ROOT", self.tmp), ("OUT", self.tmp / "out")):
            patch = mock.patch.object(ios.paths, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    def build(self, release: str) -> set[str]:
        with mock.patch.dict(os.environ, {"DINE_RELEASE": release}), \
                mock.patch.object(ios, "run_libexec", return_value=0) as run:
            self.assertEqual(ios.build_native("artbridge"), 0)
        run.assert_called_once_with("build-ios-native.sh", "artbridge")
        return {p.name for p in (self.tmp / "out/ios").rglob("*") if p.is_file()}

    def test_release_removes_what_a_dev_build_installed(self):
        self.assertEqual(self.build("1"), {"libart.a", "jni.h"})

    def test_dev_removes_nothing(self):
        self.assertEqual(self.build(""), {"libdineprobe.a", "libart.a", "dineprobe.h", "jni.h"})


class MergeInfoPlistTest(unittest.TestCase):
    ACCORD = {"CFBundleIcons": {"CFBundlePrimaryIcon": {"CFBundleIconName": "AppIcon"}}, "NSAccentColorName": "AccentColor"}

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        for name, value in (("OUT", self.tmp / "out"), ("APPS", self.tmp / "apps")):
            patch = mock.patch.object(ios.paths, name, value)
            patch.start()
            self.addCleanup(patch.stop)
        self.built = self.tmp / "out/ios/assets/App/Info.plist"
        self.built.parent.mkdir(parents=True)
        self.built.write_bytes(plistlib.dumps(self.ACCORD))
        self.fragment = self.tmp / "apps/App/Resources/Info.plist"
        self.fragment.parent.mkdir(parents=True)

    def test_keys_merged(self):
        self.fragment.write_bytes(plistlib.dumps({"NSMotionUsageDescription": "steps", "CFBundleAllowMixedLocalizations": True}))
        ios.merge_info_plist("App")
        self.assertTrue(self.built.read_bytes().startswith(b"<?xml"))
        self.assertEqual(plistlib.loads(self.built.read_bytes()),
                         self.ACCORD | {"NSMotionUsageDescription": "steps", "CFBundleAllowMixedLocalizations": True})

    def test_a_shared_key_fails(self):
        before = self.built.read_bytes()
        self.fragment.write_bytes(plistlib.dumps({"NSAccentColorName": "Ours", "NSMotionUsageDescription": "steps"}))
        with self.assertRaisesRegex(DineError, "both set NSAccentColorName$"):
            ios.merge_info_plist("App")
        self.assertEqual(self.built.read_bytes(), before)

    def test_malformed_input_fails(self):
        before = self.built.read_bytes()
        for data in (b"<plist><dict><key>a</key>", b"<plist><dict><key>a</key></dict></plist>",
                     plistlib.dumps(["not", "a", "dict"])):
            self.fragment.write_bytes(data)
            with self.assertRaisesRegex(DineError, f"^{self.fragment}: "):
                ios.merge_info_plist("App")
        self.assertEqual(self.built.read_bytes(), before)

    def test_no_accord_plist_fails(self):
        self.fragment.write_bytes(plistlib.dumps({"NSMotionUsageDescription": "steps"}))
        self.built.unlink()
        with self.assertRaisesRegex(DineError, f"^{self.built}: "):
            ios.merge_info_plist("App")

    def test_no_fragment_leaves_accords_plist_as_is(self):
        self.built.write_bytes(b"accord's bytes")
        ios.merge_info_plist("App")
        self.assertEqual(self.built.read_bytes(), b"accord's bytes")


class InstallTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        for patch in (mock.patch.object(ios, "require_tunnel"),
                      mock.patch.object(ios, "build_native", return_value=0),
                      mock.patch.object(ios, "_install_stamp", return_value=self.tmp / "stamp")):
            patch.start()
            self.addCleanup(patch.stop)
        merge = mock.patch.object(ios, "merge_info_plist")   # the real one writes the checkout's out/ios/assets
        self.merge = merge.start()
        self.addCleanup(merge.stop)

    def test_a_plist_conflict_stops_before_xtool(self):
        self.merge.side_effect = DineError("both set NSAccentColorName")
        with mock.patch.dict(os.environ, {"DINE_RELEASE": "1"}), mock.patch.object(ios, "run_libexec", return_value=0), \
                mock.patch.object(ios.subprocess, "Popen") as popen:
            with self.assertRaisesRegex(DineError, "both set"):
                ios.cmd_install("Dine")
        self.merge.assert_called_once_with("Dine")
        popen.assert_not_called()

    def test_release_takes_no_lock_on_the_linux_builds(self):
        busy = DineError("the Linux builds are being built")
        with mock.patch.dict(os.environ, {"DINE_RELEASE": "1"}), mock.patch.object(linux, "builds", side_effect=busy), \
                mock.patch.object(ios, "run_libexec", side_effect=lambda script, *a: int("assets" in script)):
            self.assertEqual(ios.cmd_install("Dine"), 1)

    def test_a_dev_bundle_without_a_marker_fails(self):
        with mock.patch.dict(os.environ, {"DINE_RELEASE": ""}), \
                mock.patch.object(linux, "builds", return_value=contextlib.nullcontext()), \
                mock.patch.object(ios, "run_libexec", return_value=0), \
                mock.patch.object(ios.subprocess, "Popen") as popen, mock.patch.object(ios.os, "read", return_value=b""), \
                mock.patch.object(ios, "install_fingerprint", return_value="fingerprint"), \
                mock.patch.object(ios, "dev_marker_problems", return_value=["Dine lacks 'probe done '"]), \
                contextlib.redirect_stderr(io.StringIO()) as said:
            popen.return_value.wait.return_value = 0
            self.assertEqual(ios.cmd_install("Dine"), 1)
        self.assertIn("lacks 'probe done '", said.getvalue())
        self.assertFalse((self.tmp / "stamp").exists())


class LaunchInjectTest(unittest.TestCase):
    def setUp(self):
        import uidrive.ios
        self.uidrive_launch = mock.AsyncMock(return_value=42)
        for patch in (mock.patch.object(ios, "require_tunnel"),
                      mock.patch.object(ios, "_with_rsd", side_effect=lambda fn, timeout=30: asyncio.run(fn(object()))),
                      mock.patch.object(ios, "_bundle_id", mock.AsyncMock(return_value="XTL-T.dev.dine.Dine")),
                      mock.patch.object(uidrive.ios, "launch", self.uidrive_launch)):
            patch.start()
            self.addCleanup(patch.stop)

    def launched_with(self, release: str) -> dict:
        import uidrive.ios
        with mock.patch.dict(os.environ, {"DINE_RELEASE": release}):
            self.assertEqual(ios.launch("Dine"), 42)
        args, kwargs = self.uidrive_launch.await_args
        self.assertEqual(args[1], "XTL-T.dev.dine.Dine")
        self.assertEqual(kwargs["port"], uidrive.ios.DEFAULT_PORT)
        return kwargs

    def test_launch_injects_the_dev_payloads_dylib(self):
        kwargs = self.launched_with("")
        self.assertEqual((kwargs["dylib"], kwargs["inject"]), ("dev/libuidrive.dylib", True))

    def test_release_launch_injects_nothing(self):
        kwargs = self.launched_with("1")
        self.assertFalse(kwargs["inject"])
        self.assertIsNone(kwargs["env"])

    def test_a_dev_launch_names_the_control_port(self):
        self.assertEqual(self.launched_with("")["env"], {"DINE_CONTROL_PORT": str(ios.CONTROL_PORT)})

    def test_a_dev_launch_takes_variables(self):
        with mock.patch.dict(os.environ, {"DINE_RELEASE": ""}):
            ios.launch("Dine", env={"DINE_NO_VM": "1"})
        self.assertEqual(self.uidrive_launch.await_args[1]["env"], {"DINE_CONTROL_PORT": str(ios.CONTROL_PORT), "DINE_NO_VM": "1"})

    def test_a_uidrive_error_is_a_dine_error(self):
        import uidrive.ios
        self.uidrive_launch.side_effect = uidrive.ios.NotInstalled("XTL-T.dev.dine.Dine")
        with self.assertRaisesRegex(DineError, "launching Dine failed: XTL-T.dev.dine.Dine"):
            ios.launch("Dine")


class LaunchTest(unittest.TestCase):
    def test_a_refused_launch_names_the_phones_state(self):
        from pymobiledevice3.dtx.exceptions import DTXNsError
        refused = DTXNsError.__new__(DTXNsError)
        Exception.__init__(refused, "Request to launch dev.dine.Dine failed.")
        with mock.patch.object(ios, "require_tunnel"), mock.patch.object(ios, "_with_rsd", side_effect=refused):
            with self.assertRaisesRegex(DineError, "phone locked"):
                ios.launch("Dine")


class AwayTest(unittest.TestCase):
    LEAVES = "com.apple.Preferences"
    RETURNS = ("--no-kill-existing", "XTL-T.dev.dine.Dine")

    def away(self, refused: dict) -> list:
        """The launches of a trip; refused: how often each app's launch fails."""
        launched = []

        def pmd(*args, timeout=60):
            launched.append(args[5:])
            if refused.get(args[-1], 0) > 0:
                refused[args[-1]] -= 1
                raise DineError(f"no {args[-1]}")
            return ""
        with mock.patch.object(ios, "require_tunnel"), mock.patch.object(ios, "_with_rsd", return_value="XTL-T.dev.dine.Dine"), \
                mock.patch.object(ios, "pmd", pmd), mock.patch.object(ios.time, "sleep", lambda s: launched.append(s)):
            try:
                ios.away("Dine", 12)
            except DineError as e:
                launched.append(str(e))
        return launched

    def test_goes_and_returns(self):
        self.assertEqual(self.away({}), [(self.LEAVES,), 12, self.RETURNS])

    def test_returns_after_a_failure(self):
        self.assertEqual(self.away({self.LEAVES: 1}), [(self.LEAVES,), self.RETURNS, f"no {self.LEAVES}"])
        self.assertEqual(self.away({self.RETURNS[-1]: 1}), [(self.LEAVES,), 12, self.RETURNS, self.RETURNS])


class ReleaseBundleTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        self.bundle = self.tmp / "App.app"
        (self.bundle / "dev").mkdir(parents=True)
        (self.bundle / "App").write_bytes(b"\xcf\xfa release code")
        (self.bundle / "Assets.car").write_bytes(b"DefaultApp")
        self.lib = self.tmp / "lib"
        self.lib.mkdir()
        (self.lib / "libart.a").write_bytes(b"!<arch>")

    def problems(self):
        return ios.release_problems(self.bundle, "App", self.lib)

    def test_clean_release(self):
        self.assertEqual(self.problems(), [])

    def test_payload(self):
        (self.bundle / "dev/package").mkdir()
        (self.bundle / "dev/package/ext.apk").write_bytes(b"PK")
        self.assertIn("dev/package/ext.apk", "\n".join(self.problems()))

    def test_each_marker(self):
        for file, markers in ios.DEV_MARKERS.items():
            path = self.bundle / file.format(app="App")
            before = path.read_bytes() if path.exists() else None
            for marker in markers:
                with self.subTest(marker):
                    path.write_bytes((before or b"") + marker.encode() + b"\0")
                    self.assertIn(repr(marker), "\n".join(self.problems()))
            if before is None:
                path.unlink()
            else:
                path.write_bytes(before)

    def test_dev_archive_left_to_the_link(self):
        for name in ios.dev_archives():
            with self.subTest(name):
                (self.lib / name).write_bytes(b"!<arch>")
                self.assertIn(name, "\n".join(self.problems()))
                (self.lib / name).unlink()

    def test_a_marker_gone_from_a_dev_bundle_is_named(self):
        for file, markers in ios.DEV_MARKERS.items():
            path = self.bundle / file.format(app="App")
            path.write_bytes("\0".join(markers).encode())
        self.assertEqual(ios.dev_marker_problems(self.bundle, "App"), [])
        for file, markers in ios.DEV_MARKERS.items():
            path = self.bundle / file.format(app="App")
            whole = path.read_bytes()
            for marker in markers:
                with self.subTest(marker):
                    path.write_bytes(whole.replace(marker.encode(), b"renamed"))
                    self.assertIn(repr(marker), "\n".join(ios.dev_marker_problems(self.bundle, "App")))
            path.write_bytes(whole)

    def test_every_dev_lib_is_known(self):
        self.assertEqual(sorted(ios.dev_archives()), ["libdinehello.a", "libruntimetests.a"])

    def test_no_bundle(self):
        shutil.rmtree(self.bundle)
        self.assertTrue(self.problems())


if __name__ == "__main__":
    unittest.main()
