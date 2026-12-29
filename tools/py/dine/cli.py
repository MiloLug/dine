# SPDX-License-Identifier: MIT
"""tools/dine: the single entry point for dine's dev tooling. `tools/dine <group> --help`."""

import argparse
import json
import os
import shlex
import signal
import subprocess
import sys
import time
from pathlib import Path

from . import dineui, display, ios, iosdrive, linux, paths, phone
from .dbg import client, session
from .dbg.targets import LINUX_TARGETS, TARGETS
from .paths import DineError

DBG_EXIT_HELP = "exit codes: 0 ok/matched, 1 error or bad state, 2 wait timeout, " \
                "3 process exited/crashed during a wait, 4 server not running"


def _ios(sub):
    p = sub.add_parser("ios", help="device: tunnel, build, run, processes, logs, symbols, lldb")
    s = p.add_subparsers(dest="action", required=True)

    t = s.add_parser("tunnel", help="iOS 17+ developer services tunnel (start uses sudo)")
    t.add_argument("op", choices=["start", "status"])
    t.set_defaults(func=lambda a: print(ios.tunnel_start() if a.op == "start" else ios.tunnel_status()))

    t = s.add_parser("build-native", help="native/<lib> → out/ios (DINE_IOS_BUILD_TYPE, default RelWithDebInfo); "
                                          "native/dev/* unless DINE_RELEASE=1")
    t.add_argument("libs", nargs="*")
    t.set_defaults(func=lambda a: ios.build_native(*a.libs))

    t = s.add_parser("build-art", help="dine-art runtime + libcore natives (and ICU, lz4, liblzma) → "
                                       "static archives in out/ios/lib")
    t.set_defaults(func=lambda a: ios.run_libexec("build-ios-art.sh"))

    t = s.add_parser("build-atl", help="dine-atl uikit build → out/ios/lib/libtranslation_layer_main.a, jars → "
                                       "out/ios/share/atl (after linux build atl); DINE_RELEASE=1: no test hooks")
    t.set_defaults(func=_ios_build_atl)

    t = s.add_parser("icons", help="apps/Dine/Resources/Icons.xcassets from its sources.txt and the icon pack's "
                                   "clone in third_party")
    t.set_defaults(func=lambda a: ios.run_libexec("sync-ios-icons.sh"))

    t = s.add_parser("run", help="build-native + dev payload + build-assets + xtool dev (build/sign/install) + launch; "
                                 "kills a running instance first. DINE_RELEASE=1: release build, no dev or test code")
    t.add_argument("app", nargs="?", default="Dine")
    t.set_defaults(func=_ios_run)

    t = s.add_parser("launch", help="launch through DVT (kills a running instance); prints the pid")
    t.add_argument("app", nargs="?", default="Dine")
    t.add_argument("--suspended", action="store_true", help="wait for a debugger before running any code")
    t.add_argument("--no-vm", action="store_true", help="no VM until an app starts: the art screen's runs need the process's only one")
    t.set_defaults(func=_ios_launch)

    t = s.add_parser("ps", help="running processes (default: the app's)")
    t.add_argument("app", nargs="?", default="Dine")
    t.add_argument("--all", action="store_true")
    t.set_defaults(func=_ios_ps)

    t = s.add_parser("kill", help="kill an app by name, or a pid")
    t.add_argument("target")
    t.set_defaults(func=_ios_kill)

    t = s.add_parser("logs", help="live syslog of the app to this terminal (for a recorded, waitable "
                                  "log use `dbg syslog start`)")
    t.add_argument("app", nargs="?", default="Dine")
    t.set_defaults(func=lambda a: os.execv(str(paths.PMD), [str(paths.PMD), "syslog", "live", "-pn", a.app]))

    t = s.add_parser("reports", help="the reports of the apps that failed in Dine, the oldest first (the newest 20 stay); "
                                     "Dine's dev build has to run")
    t.set_defaults(func=lambda a: print(iosdrive.reports()))

    t = s.add_parser("symbols", help="phone's dyld shared cache → out/ios-symbols (Swift po); per iOS build")
    t.set_defaults(func=lambda a: ios.cmd_symbols())

    t = s.add_parser("lldb", help="interactive lldb: launch + attach (args after -- go to lldb)")
    t.add_argument("app", nargs="?", default="Dine")
    t.add_argument("--suspended", action="store_true")
    t.set_defaults(func=lambda a: ios.cmd_lldb(a.app, a.suspended, a.extra), passthrough="tail")

    t = s.add_parser("lldb-offline", help="lldb on a synthetic core stopped at <bp>, no phone")
    t.add_argument("where", nargs="+", metavar="[App] bp")
    t.set_defaults(func=_ios_lldb_offline, passthrough="tail")


def _ios_launch(a) -> int:
    print(f"launched {a.app} pid {client.launch(a.app, a.suspended, {"DINE_NO_VM": "1"} if a.no_vm else None)}")
    return 0


def _ios_run(a) -> int:
    ios.check_atl_build()
    # A previously debugged instance makes the install hang at "[Installing] 100%".
    for proc in ios.processes(a.app):
        client.note("killing", f"killing pid {proc['pid']} before reinstalling", mark=True)
        ios.kill(proc["pid"])
    rc = ios.cmd_install(a.app)
    return rc or _ios_launch(argparse.Namespace(app=a.app, suspended=False, no_vm=False))


def _ios_ps(a):
    for p in ios.processes(None if a.all else a.app):
        print(f"{p['pid']:>7}  {p.get('name')}  {p.get('bundleIdentifier', '')}")


def _ios_kill(a):
    pids = [int(a.target)] if a.target.isdigit() else [p["pid"] for p in ios.processes(a.target)]
    if not pids:
        raise DineError(f"no running process named {a.target}")
    for pid in pids:
        client.note("killing", f"killing pid {pid}", mark=True)
        ios.kill(pid)
        print(f"killed {pid}")


def _ios_lldb_offline(a):
    if len(a.where) > 2:
        raise DineError("usage: tools/dine ios lldb-offline [App] <bp> [-- lldb args]")
    app, bp = (a.where if len(a.where) == 2 else ["Dine", a.where[0]])
    ios.cmd_lldb_offline(app, bp, a.extra)


def _ios_build_atl(a):
    # it reads the Linux build's jars and JNI headers
    with linux.builds(exclusive=False):
        return ios.run_libexec("build-ios-atl.sh")


def _linux_build(a):
    with linux.builds(exclusive=True):
        return ios.run_libexec("build-linux-stack.sh", *a.stages)


def _linux(sub):
    p = sub.add_parser("linux", help="Linux ATL/ART stack")
    s = p.add_subparsers(dest="action", required=True)
    t = s.add_parser("build", help="bionic → art → opensles → atl into out/linux/prefix, then the "
                                   "headless builds in their build dirs: atl-headless (one app per process) "
                                   "and atl-headless-one (several in one) (default: all); atl-java: only the "
                                   "headless build's jars and JNI headers")
    t.add_argument("stages", nargs="*", choices=[[], "bionic", "art", "opensles", "atl", "atl-headless",
                                                  "atl-headless-one", "atl-java"],
                   metavar="stage")
    t.set_defaults(func=_linux_build)


def _test(sub):
    p = sub.add_parser("test", help="test suites")
    s = p.add_subparsers(dest="action", required=True)
    t = s.add_parser("runtime", help="ART run-tests on dalvikvm -Xint, --ios the phone's list in Dine on the phone "
                                     "(after ios run); args go to the harness (tools/dine test runtime -- --help)")
    t.set_defaults(func=_test_runtime, passthrough="all")
    t = s.add_parser("app-code", help="android.* JUnit suites in-VM on the headless build, --gtk on the gtk one on a "
                                       "hidden display, --one-vm side by side on the one-process one (after "
                                       "linux build), --ios in Dine on the phone (after ios run); args go to "
                                       "tests/harness/appcode.py")
    t.set_defaults(func=lambda a: _test_phone("appcode.py", a), passthrough="all")
    t = s.add_parser("apps", help="real APKs (tests/android-compat/apps) to their log markers on the headless build, "
                                  "--gtk on the gtk one on a hidden display (after linux build), --ios in Dine on the "
                                  "phone (after ios run); args go to tests/harness/apps.py")
    t.set_defaults(func=lambda a: _test_phone("apps.py", a), passthrough="all")
    t = s.add_parser("package", help="package install, query and removal on the headless build (after linux "
                                     "build); args go to tests/harness/package.py")
    t.set_defaults(func=lambda a: _test_harness("package.py", a), passthrough="all")
    t = s.add_parser("app-ui", help="the app-ui suite: dine-atl's test APKs as scenarios on the headless "
                                         "build, --one-process on the one for several apps in a process, --gtk on the gtk one on a hidden display (after linux build), --ios "
                                         "in Dine on the phone (after ios run; rows share a Dine, --fresh: one each); args go to tests/harness/appui.py")
    t.set_defaults(func=lambda a: _test_phone("appui.py", a), passthrough="all")
    t = s.add_parser("native", help="an ATL build's meson tests (the loop slot, the pointer tracker) on the headless "
                                    "build, --gtk on the gtk one (after linux build); args go to "
                                    "tests/harness/native.py")
    t.set_defaults(func=lambda a: _test_harness("native.py", a), passthrough="all")
    t = s.add_parser("toolchain", help="Dine's native C++ library and asset catalog, checked in Dine on the phone "
                                       "(after ios run); args go to tests/harness/toolchain.py")
    t.set_defaults(func=_test_toolchain, passthrough="all")
    t = s.add_parser("dine-ui", help="Dine's own checks on the phone through its UI (after ios run; starts the debug "
                                   "server when none runs), one line per step; --list shows them")
    t.add_argument("names", nargs="*", metavar="scenario|area", help="default: all, in table order")
    t.add_argument("--list", action="store_true")
    t.set_defaults(func=_test_dineui)
    t = s.add_parser("phone", help="every suite that runs on the phone, one after another, or only these areas of them (after ios run)")
    t.add_argument("names", nargs="*", metavar="area", help="an area, or a suite without areas (runtime, toolchain, apps); default: all")
    t.add_argument("--fresh", action="store_true", help="app-ui: a Dine for each row")
    t.add_argument("--blank", action="store_true", help="end with a fresh Dine under a black window that keeps the phone awake, after a failure too")
    t.add_argument("--list", action="store_true", help="the areas and which suites have them")
    t.set_defaults(func=_run_phone)
    t = s.add_parser("unit", help="unit tests: tests/harness and tools/py")
    t.set_defaults(func=_test_unit)


def _harness(cmd, env=None) -> int:
    """Runs a test harness. SIGTERM and SIGHUP go on to it: it ends its own children, which sit in
    sessions of their own, before it exits."""
    proc = subprocess.Popen(cmd, env=env)
    old = {sig: signal.signal(sig, lambda signum, _: proc.send_signal(signum))
           for sig in (signal.SIGTERM, signal.SIGHUP)}
    try:
        while True:
            try:
                return proc.wait()
            except KeyboardInterrupt:   # a terminal's ^C reached the harness too; a lone SIGINT didn't
                proc.send_signal(signal.SIGINT)
    finally:
        for sig, handler in old.items():
            signal.signal(sig, handler)


def _test_harness(script, a):
    """A suite on an ATL build: a headless one, or the gtk one on a hidden display."""
    gtk, one = "--gtk" in a.extra, bool({"--one-vm", "--one-process"} & set(a.extra))
    build, stage = (paths.ATL_GTK_BUILD, "atl") if gtk else (paths.ATL_HEADLESS_BUILD, "atl-headless")
    runner = ("test_runner.jar",) if script in ("appcode.py", "package.py") else ()
    cmd = [sys.executable, str(paths.ROOT / "tests/harness" / script), *a.extra]
    if "-h" in a.extra or "--help" in a.extra:
        return subprocess.run(cmd).returncode
    with linux.builds(exclusive=False):
        if one:
            rebuild = "tools/dine linux build atl-headless-one"
            linux.require_fresh(build, rebuild, "api-impl.jar", "gstub.jar", "ghax.jar", "jni_calls.h", *runner, default=False)
            linux.require_fresh(paths.ATL_HEADLESS_ONE_BUILD, rebuild)
        else:
            linux.require_fresh(build, f"tools/dine linux build {stage}", *runner)
        if not gtk:
            return _harness(cmd)
        with display.headless() as d:
            return _harness(cmd, d.env())


def on_phone(what: str, atl: bool) -> None:
    """A phone suite's checks: Dine's dev build, installed from this checkout."""
    if ios.release():
        raise DineError(f"{what} drives Dine's dev build: drop --release and unset DINE_RELEASE, tools/dine ios run")
    if atl:
        ios.check_atl_build()
    ios.check_installed("Dine")


def _test_phone(script, a):
    """A suite on an ATL build, or with --ios in Dine on the phone."""
    if "--ios" not in a.extra or "-h" in a.extra or "--help" in a.extra:
        return _test_harness(script, a)
    on_phone(f"tools/dine test {a.action} --ios", atl=True)
    return _harness([sys.executable, str(paths.ROOT / "tests/harness" / script), *a.extra])


def _test_runtime(a):
    cmd = [sys.executable, str(paths.ROOT / "tests/harness"), *a.extra]
    if "--ios" in a.extra and not {"build", "-h", "--help"} & set(a.extra):
        on_phone("tools/dine test runtime --ios", atl=False)
    return _harness(cmd)


def _test_toolchain(a):
    cmd = [sys.executable, str(paths.ROOT / "tests/harness/toolchain.py"), *a.extra]
    if not {"-h", "--help"} & set(a.extra):
        on_phone("tools/dine test toolchain", atl=False)
    return _harness(cmd)


def _test_dineui(a) -> int:
    if a.list:
        print(dineui.listing(iosdrive.APP))
        return 0
    on_phone("tools/dine test dine-ui", atl=True)
    iosdrive.Phone()   # the debug server's ios session; refuses one that is stale, attached or another target's
    st = client.call("status", timeout=10)
    return dineui.run(st["app"], a.names, lambda env: _relaunch(st, env={**iosdrive.TEST_ENV, **env}))


def _run_phone(a) -> int:
    if a.list:
        print(phone.listing(phone.areas()))
        return 0
    on_phone("tools/dine test phone", atl=True)
    return phone.run(a.names, a.fresh, a.blank)


def _test_unit(a):
    rc = 0
    for start, top in (("tests/harness", "tests/harness"), ("tools/py/dine", "tools/py")):
        print(f"==> {start}", flush=True)
        rc |= subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", start, "-t", top, "-q"],
                             cwd=paths.ROOT).returncode
    return rc


def _dbg(sub):
    p = sub.add_parser("dbg", aliases=["debugger"], help="the debug server: start-server, attach, wait, …",
                       description="One debug server per session; nothing starts implicitly. " + DBG_EXIT_HELP)
    p.add_argument("--max-lines", type=int, default=60, help="truncate output (default 60)")
    p.add_argument("--json", action="store_true", help="print the raw response")
    s = p.add_subparsers(dest="action", required=True)

    t = s.add_parser("start-server", help="spawn the server (fails if one runs)")
    t.add_argument("--target", default="ios", choices=sorted(TARGETS),
                   help="ios: the app on the phone; gtk: ATL's gtk build on a hidden display; headless: ATL's "
                        "headless build under its -c lines")
    t.add_argument("--app", help="ios: the app (default Dine); gtk, headless: the APK's path (required)")
    t.add_argument("--timeout", type=float, default=90)
    t.set_defaults(func=_start_server)

    t = s.add_parser("stop-server", help="detach, stop streams, exit; logs are kept")
    t.add_argument("--kill-app", action="store_true", help="also end the app, attached or not")
    t.add_argument("--timeout", type=float, default=30)
    t.set_defaults(func=_stop_server)

    def req(name, cmd, help, args=lambda a: {}, timeout=30.0, setup=None):
        t = s.add_parser(name, help=help)
        if setup:
            setup(t)
        t.add_argument("--timeout", type=float, default=timeout, help=f"seconds (default {timeout:g})")
        t.set_defaults(func=lambda a: _request(a, cmd, args(a)))
        return t

    req("status", "status", "server, process, streams, cursor")
    def syslog_setup(t):
        t.add_argument("op", choices=["start", "stop"])
        t.add_argument("--debug", action="store_true", help="keep DEBUG entries (noisy)")
        t.add_argument("--subsystem", help="only this subsystem, e.g. dev.dine.Dine")
    req("syslog", None, "capture the app's syslog into the session (start|stop)", setup=syslog_setup).set_defaults(
        func=lambda a: _request(a, f"syslog_{a.op}",
                                {"debug": a.debug, "subsystem": a.subsystem} if a.op == "start" else {}))
    req("attach", "attach", "attach lldb to the running app (never launches it)", timeout=120,
        args=lambda a: {"pid": a.pid}, setup=lambda t: t.add_argument("--pid", type=int))
    req("detach", "detach", "detach lldb; the app keeps running")

    def bp_setup(t):
        t.add_argument("op", choices=["add", "ls", "rm", "enable", "disable"])
        t.add_argument("spec", nargs="?", help="add: file:line or symbol; rm/enable/disable: id")
        t.add_argument("--cond", help="condition expression")
        t.add_argument("--once", action="store_true", help="one-shot breakpoint")
    req("bp", "bp", "breakpoints: add <file:line|symbol> | ls | rm|enable|disable <id>", setup=bp_setup,
        args=lambda a: {"op": a.op, "spec": a.spec, "cond": a.cond, "once": a.once})

    for name, help in (("continue", "resume; returns at once (then: wait --stop)"),
                       ("step", "step into (source line)"), ("next", "step over (source line)"),
                       ("finish", "step out of the frame"), ("stepi", "one instruction")):
        req(name, name, help, setup=lambda t: t.add_argument("--thread", type=int),
            args=lambda a: {"thread": a.thread})
    req("interrupt", "interrupt", "stop the running process, or interrupt a stuck lldb command")

    req("threads", "threads", "threads with their top frame")
    req("bt", "bt", "backtrace of the selected thread",
        setup=lambda t: (t.add_argument("-n", type=int, default=20), t.add_argument("--thread", type=int)),
        args=lambda a: {"n": a.n, "thread": a.thread})
    req("frame", "frame", "show or select a frame", setup=lambda t: t.add_argument("index", type=int, nargs="?"),
        args=lambda a: {"index": a.index})
    req("up", "up", "select the caller frame")
    req("down", "down", "select the callee frame")
    req("source", "source", "source around the selected frame",
        setup=lambda t: t.add_argument("-c", type=int, default=8, help="lines of context"),
        args=lambda a: {"context": a.c})
    req("vars", "vars", "variables of the selected frame (default: all locals and args)",
        setup=lambda t: t.add_argument("names", nargs="*"), args=lambda a: {"names": a.names})

    def exec_setup(t):
        t.add_argument("--lang", choices=["swift", "c++", "c", "objc"],
                       help="default: the selected frame's language")
        t.add_argument("--po", action="store_true", help="object description (like po)")
        t.add_argument("--force", action="store_true",
                       help="run it on a non-main thread blocked in the kernel (refused by default)")
        t.add_argument("--allow-exceptions", action="store_true",
                       help="let exceptions thrown and caught inside the expression run (an uncaught one "
                            "aborts the app); default: stop the expression at the first throw")
        t.add_argument("expr", nargs="+")
    req("exec", "exec", "evaluate an expression in the selected frame", timeout=60, setup=exec_setup,
        args=lambda a: {"expr": " ".join(a.expr), "lang": a.lang, "po": a.po, "allow_exceptions": a.allow_exceptions,
                        "force": a.force})
    req("cmd", "cmd", "raw lldb command (escape hatch); options go before it", timeout=60,
        setup=lambda t: t.add_argument("command", nargs=argparse.REMAINDER),
        args=lambda a: {"command": " ".join(a.command)})

    def wait_setup(t):
        t.add_argument("--timeout", type=float, required=True, help="seconds (required)")
        t.add_argument("--since", default="mark",
                       help="mark (default: before the last action command), now, or a seq number")
        t.add_argument("--all", action="store_true", help="all conditions, not any")
        t.add_argument("--stop", action="store_true", help="the process stops")
        t.add_argument("--at", help="… at file:line, file or function substring (implies --stop)")
        t.add_argument("--log", action="append", default=[], help="syslog line, loose match")
        t.add_argument("--log-re", action="append", default=[], help="syslog line, regex")
        t.add_argument("--exit", action="store_true", help="the process exits or crashes")
        t.add_argument("--ui", action="append", default=[], help="a UI element with this label appears")
    t = s.add_parser("wait", help="block until a condition holds; bounded, fails fast",
                     description="Loose match: case-insensitive, punctuation ignored, each word prefixes a "
                                 "word of the line, in order. " + DBG_EXIT_HELP)
    wait_setup(t)
    t.set_defaults(func=lambda a: _request(a, "wait", {
        "stop": a.stop, "at": a.at, "log": a.log, "log_re": a.log_re, "exit": a.exit, "ui": a.ui,
        "all": a.all, "since": a.since}))

    def log_setup(t):
        t.add_argument("op", choices=["tail", "head", "since", "grep", "show", "path"])
        t.add_argument("arg", nargs="?", help="since: seq; grep: regex (case-insensitive); show: seq")
        t.add_argument("-n", type=int, default=40, help="events (default 40)")
        t.add_argument("--src", action="append", choices=["syslog", "event", "lldb", "cmd"],
                       help="default: syslog, event, lldb")
        t.add_argument("-C", type=int, default=0, help="grep: context events")
        t.add_argument("--from", dest="since", type=int,
                       help="only events after this seq (default: since the last launch; 0: all)")
        t.add_argument("--app", action="store_true", help="drop other subsystems' syslog lines")
        t.add_argument("--text", action="store_true", help="message text only, no seq/time/source prefix")
    req("log", "log", "session log: tail|head|since <seq>|grep <re>|show <seq>|path", setup=log_setup,
        args=_log_args)

    def ui_setup(t):
        t.add_argument("op", choices=["ls", "activate", "insert", "tap", "drag", "press", "back", "action", "appearance",
                                      "windows", "screenshot"])
        t.add_argument("arg", nargs="?", help="activate, insert: label (loose match) or #N from ls; tap, drag (ios, "
                                              "headless), insert (headless): the same, or a screen point @X,Y "
                                              "(headless: window px); press (ios, headless): a key's name "
                                              "(return, tab, escape, a, …); action (ios): an "
                                              "accessibility custom action's name (Back, Home, Recent apps); "
                                              "appearance (ios): light, dark or system; screenshot: path")
        t.add_argument("text", nargs="?", help="insert: the text put into the field; drag: where the finger lifts")
        t.add_argument("--ms", type=int, help="drag: duration in ms (default 300); a short one makes a swipe or fling")
        t.add_argument("--window", type=int, help="tap, drag (ios): a window index from `ui windows` instead of the "
                                                  "one the point hits")
    req("ui", None, "app UI: ls | activate <label|#N> | insert <label|#N> <text> | tap <label|#N|@X,Y> | "
                    "drag <from> <to> [--ms N] | press <key> | back | action <name> | appearance <style> | windows | "
                    "screenshot [path]",
        timeout=60, setup=ui_setup).set_defaults(
        func=lambda a: _request(a, f"ui_{a.op}", {k: v for k, v in (("arg", a.arg), ("text", a.text), ("ms", a.ms),
                                                                    ("window", a.window)) if v is not None}))

    def call_setup(t):
        t.add_argument("--po", action="store_true", help="object description (like po)")
        t.add_argument("fn")
        t.add_argument("args", nargs="*", help="numbers as-is, anything else a C string")
    req("call", "call", "call a function in the app on its main thread through lldb (pauses, then resumes it)",
        timeout=60, setup=call_setup, args=lambda a: {"fn": a.fn, "args": a.args, "po": a.po})

    t = s.add_parser("fresh", help="syslog on, relaunch the app (its UI agent on), wait until its UI "
                                   "answers; --attach: then attach and continue")
    t.add_argument("--attach", action="store_true")
    t.add_argument("--activity", help="gtk, headless: the activity to start, as ATL's -l takes it (default: the "
                                      "APK's launcher activity)")
    t.set_defaults(func=_fresh)

    t = s.add_parser("fake", help="test hook: make the fake target (--target fake) emit an event")
    t.add_argument("fake_action")
    t.add_argument("text", nargs="?", default="")
    t.add_argument("--delay", type=float, default=0)
    t.add_argument("--timeout", type=float, default=10)
    t.set_defaults(func=lambda a: _request(a, "slow", {"seconds": float(a.text)}) if a.fake_action == "slow"
                   else _request(a, "fake", {"action": a.fake_action, "text": a.text, "delay": a.delay}))


def _relaunch(st: dict, activity: str | None = None, env: dict[str, str] | None = None) -> int:
    """ios: syslog on, `ios launch`; gtk, headless: the server kills and launches ATL. Then wait for the
    UI agent (ios), the gtk agent or the first layout (headless) to show the UI; the pid."""
    app = st["app"]
    if target := LINUX_TARGETS.get(st["target"]):
        if (st.get("state") or {}).get("attached"):
            raise DineError("the debug server is attached, which blocks a relaunch: tools/dine dbg detach first")
        linux.require_fresh(target.build(), target.rebuild)
        client.call("kill", timeout=30)
        client.note("launching", f"launching {app}", mark=True)
        resp = client.call("launch", {"activity": activity}, timeout=30)
        if resp["code"]:
            raise DineError(resp["text"])
        client.note("launched", resp["text"])
        pid = client.call("status", timeout=10)["state"]["pid"]
    else:
        if activity:
            raise DineError("--activity is for the gtk and headless targets")
        resp = client.call("syslog_start", {"debug": False, "subsystem": None})
        if resp["code"]:
            raise DineError(resp["text"])
        pid = client.launch(app, False, env)
    deadline = time.monotonic() + 30
    while (resp := client.call("ui_ls", timeout=10))["code"] or resp["text"].endswith("(no accessibility elements)"):
        if time.monotonic() > deadline:
            raise DineError(f"{app} pid {pid} launched, but its debug agent didn't answer within 30 s:\n"
                            f"{resp['text']}")
        time.sleep(0.2)
    return pid


def _fresh(a) -> int:
    st = client.call("status", timeout=10)
    pid = _relaunch(st, a.activity)
    print(f"launched {st['app']} pid {pid}\n" + client.call("ui_ls", timeout=10)["text"])
    if a.attach:
        for cmd, timeout in (("attach", 120), ("continue", 30)):
            resp = client.call(cmd, {}, timeout=timeout)
            print(resp["text"])
            if resp["code"]:
                return resp["code"]
    return 0


def _log_args(a):
    args = {"op": a.op, "n": a.n, "src": a.src or [], "since": a.since, "context": a.C, "app": a.app, "text": a.text}
    if a.op == "since":
        args["since"] = int(a.arg or 0)
    elif a.op == "grep":
        if not a.arg:
            raise DineError("usage: tools/dine dbg log grep <regex>")
        args["pattern"] = a.arg
    elif a.op == "show":
        args["seq"] = a.arg
    return args


def _request(a, cmd, args) -> int:
    argv = "tools/dine dbg " + shlex.join(sys.argv[sys.argv.index(a.action) if a.action in sys.argv else 1:])
    resp = client.call(cmd, args, timeout=a.timeout, max_lines=a.max_lines, argv=argv)
    print(json.dumps(resp) if a.json else resp["text"])
    return resp["code"]


def _start_server(a) -> int:
    if a.target in LINUX_TARGETS:
        if not a.app:
            raise DineError(f"--target {a.target} needs --app <apk>")
        # the server runs in the repo root
        app = str(Path(a.app).resolve())
    else:
        app = a.app or "Dine"
    code, text = client.start_server(a.target, app, a.timeout)
    print(text)
    return code


def _exited(pid: int | None) -> bool:
    """A zombie counts. An empty cmdline doesn't: it comes before the kernel drops the process's flock."""
    try:
        stat = Path(f"/proc/{pid}/stat").read_bytes()
    except OSError:
        return True
    return stat.rpartition(b")")[2].split()[0] in (b"Z", b"X")


def _stop_server(a) -> int:
    pid = session.server_pid()
    resp = client.call("shutdown", {"kill_app": a.kill_app}, timeout=a.timeout, max_lines=a.max_lines)
    print(resp["text"])
    deadline = time.monotonic() + 15
    # the process outlasts its pid file and holds the lock; the lock alone may be another start's
    while not _exited(pid) and time.monotonic() < deadline:
        time.sleep(0.1)
    if not _exited(pid):
        print(f"server pid {pid} still alive after 15s; kill it: kill {pid}")
        return 1
    return resp["code"]


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="tools/dine", description="dine dev tooling. Debugging: tools/dine dbg --help")
    p.add_argument("--release", action="store_true", help="DINE_RELEASE=1 for this run: iOS release builds")
    sub = p.add_subparsers(dest="group", required=True)
    _ios(sub)
    _linux(sub)
    _test(sub)
    _dbg(sub)
    return p


PASSTHROUGH = (["ios", "lldb"], ["ios", "lldb-offline"], ["test", "runtime"])


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    tail = []
    # Only commands that hand args to another tool split at `--`; elsewhere argparse keeps its
    # meaning (`dbg exec -- -1`).
    lead = argv[1:] if argv[:1] == ["--release"] else argv
    if lead[:2] in PASSTHROUGH and "--" in argv:
        i = argv.index("--")
        argv, tail = argv[:i], argv[i + 1:]
    p = parser()
    args, extra = p.parse_known_args(argv)
    mode = getattr(args, "passthrough", None)
    if extra and mode != "all":
        p.error(f"unrecognized arguments: {' '.join(extra)}"
                + (" (arguments for lldb go after --)" if mode == "tail" else ""))
    args.extra = extra + tail
    if args.release:
        os.environ["DINE_RELEASE"] = "1"
    try:
        rc = args.func(args)
    except DineError as e:
        print(e, file=sys.stderr)
        return 1
    except client.NotRunning:
        print("server not running: tools/dine dbg start-server", file=sys.stderr)
        return client.NOT_RUNNING
    except subprocess.CalledProcessError as e:
        return e.returncode or 1
    except KeyboardInterrupt:
        return 130
    return rc if isinstance(rc, int) else 0
