<!-- SPDX-License-Identifier: MIT -->
# Multiple apps per launch: maybes

Why Dine runs one ATL app per launch, and what running a second app after it, or two apps in
parallel, would take. The first findings for multi-app support: the roadmap is `todo.md` in this
directory, the design `design.md`, later findings the `findings-*.md` files. The one-process
constraint is in `notes/meta.md`. Outcome (2026-11-02): one VM with an app record per app; a
second VM from bundled ART copies is rejected ("too complicated").

## Why one VM per launch

- Dine makes ATL's VM when it opens (`dine_atl_open`), and each app starts in that VM; one tapped before the VM
  is there waits for it. When the art screen made the VM, no app starts (`atl: this process's VM isn't ATL's`):
  that VM lacks ATL's class and library paths. A package runs once per VM, a limit until
  :=multi-app::MA4=:: Dine answers a second start with a log line, and ATL itself refuses it (`ATLLoadedAppManager.prepare`).
- ART allows one runtime per process: `Runtime::Create` fails while `Runtime::instance_` is set,
  whichever thread calls it. There is no VM per thread.
- On Linux each ATL launch is its own process, so the limit never shows. iOS apps can't spawn
  processes (`notes/meta.md`); the phone probe's `fork()` returns `EPERM`.
- The art screen runs the same jar again in its VM, on an attached thread; another jar needs a relaunch, since the VM is
  created with the jar as its class path.

## A second VM

- **Destroy and recreate.** Out of reach with `-Xone-process`, by reading: `DestroyJavaVM` deletes the runtime only when no daemon
  thread is left (`notes/art-findings.md` "Values per app in shared classes"), and ART's "App stop" thread, started with the VM, is one. Without
  daemons `DestroyJavaVM` deletes it, and `~Runtime` clears `instance_`
  and `WellKnownClasses` so another runtime can start; ART's gtests create and destroy runtimes in
  one process. No test recreates through `JNI_CreateJavaVM` with the `JNI_OnLoad_*` libraries
  loaded and an app running. Untested here. Risks:
  - `DestroyJavaVM` waits for every non-daemon thread to exit (`WaitForOtherNonDaemonThreadsToExit`),
    so one ATL or app thread still running hangs it;
  - libjavacore and libopenjdk are linked into Dine statically and may keep caches from the old
    VM (unverified);
  - ATL's native globals survive;
  - a failure is an ART FATAL, which kills Dine.

  artbridge needs changes too: `gAtl` and `gVmState` never go back to `kNone`, `dine_atl_open` refuses
  once any VM state is set, and the thread of a failed `CreateVm` parks for good.
- **Two VMs at once.** This needs a second copy of ART's code and statics, for example ART built
  as a renamed dynamic library instead of the static `libart.a`. The copy also needs its own
  libjavacore, libopenjdk and ATL native code, which hold per-VM statics. Untested. Both copies
  would install signal handlers through sigchain, each needs its own heap reservation out of the
  6144 MB the phone probe found (`notes/art-findings.md`), and memory use roughly doubles
  (estimate: two heaps and two copies of the runtime).

## Several apps in one VM

A second app needs no second VM: apps share one VM, each in its own class loader and app record,
with its own Android main thread and main loop (:=multi-app::MA2b=:: the embedded host, the
cli host's headless-one build). This is the model `notes/meta.md` assumes; `multi-app-support/design.md` "App
record" is the design.

Upstream ATL has groundwork:
- "api-impl: Put applications into their own class loader": `ATLLoadedApp.loadFromPath` gives
  each APK its own `PathClassLoader`, `AssetManager` and `Resources`.
- "api-impl: Implement extra package loading": `ATLLoadedAppManager` loads other installed APKs
  into the running VM, each as its own record; a record that no host started has no Application
  (a package context, a service).

What still limits apps side by side is staged in `todo.md`: one task stack per app (:=multi-app::MA6=:), the
Binder stub and guests without `Application.onCreate` (:=multi-app::MA7=:).

Risks no ATL change removes:
- Crash isolation has the limits that `notes/meta.md` describes: a native fault in one app ends Dine and every app
  (:=multi-app::B1=:). Exits and Java crashes end only their app (`design.md` "Containment").
- No access control between apps. They share one iOS sandbox, so one app's Java code can open
  another app's data folder, and reflection reaches the statics in ATL's shared classes. With JIT,
  where an APK's own `.so` can load, its native code can also read the whole process's memory.
  Fine for trusted apps, wrong for untrusted ones.

## Options

1. One app per launch; relaunch Dine for the next (`tools/dine dbg fresh` in development). No
   work.
2. Destroy and recreate the VM between apps. Sequential only; needs the daemons' end and the artbridge changes above,
   every non-daemon thread gone before `DestroyJavaVM`, and the static-state risks to hold up.
3. Several apps in one VM, per the blocker table. The only route to apps in parallel, the largest
   job, and apps get no access control between them.
