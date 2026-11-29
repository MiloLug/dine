#ifndef DINEART_DEV_H
#define DINEART_DEV_H

// Dev builds only: artbridge's dev sources (CMake DINE_DEV).

#ifdef __cplusplus
extern "C" {
#endif

/// Checks the platform facts ART depends on. Logs each result to os_log as
/// `art probe <name> <value>` and returns them newline-separated; the string stays valid until
/// the next call.
const char *dine_art_probe(void);

/// Runs `main(String[])` of `main_class` (a binary name, `a.b.Main`) from the dex jar `class_path`
/// on a new thread, through one class loader per jar. The first call creates the process's only
/// VM, with the boot jars and ANDROID_ROOT in `resource_dir` and a writable `data_dir`; from then
/// on the VM's stdout and stderr go to os_log. Returns 0, or -1 after logging why not: a
/// previous run is still active, or VM creation failed in this process.
int dine_art_run(const char *resource_dir, const char *data_dir, const char *class_path,
                 const char *main_class);

/// Starts the multi-app probe `name` (dev_multiapp.cpp) on its own thread; it logs
/// `ma probe <name> …`. Returns 0, or -1 for an unknown name or a thread that can't start.
/// `jetsam` runs until iOS kills Dine.
int dine_ma_probe(const char *name);

/// Logs `atl probe now: stack used N KiB …`, the ATL main thread's deepest stack use so far, and
/// the process's physical footprint and its peak. For the debugger (`dbg call`).
void dine_atl_probe(void);

struct atl_app;  // dineart.h
/// The view tree of `app`'s window and its dialogs on stdout, so in os_log, as the cli host's -c
/// `dump` (ATL's atl_embedded_test_dump), then "artbridge: dump done": a first layout's dump ends
/// alike. NULL once printed, else the problem. Never from the app's Android main thread: it waits
/// for that thread.
const char *dine_atl_dump(struct atl_app *app);

#ifdef __cplusplus
}
#endif

#endif
