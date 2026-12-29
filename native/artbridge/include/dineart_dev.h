/* SPDX-License-Identifier: MIT */
#ifndef DINEART_DEV_H
#define DINEART_DEV_H

// Dev builds only: artbridge's dev sources (CMake DINE_DEV).

#include "dineart.h"

#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

/// Checks the platform facts ART depends on. Logs each result to os_log as
/// `art probe <name> <value>` and returns them newline-separated; the string stays valid until
/// the next call.
const char *dine_art_probe(void);

/// Runs `main(String[])` of `main_class` (a binary name, `a.b.Main`) from the dex jar `class_path`
/// on a new thread, as dalvikvm does. The first call creates the process's only VM, with that jar
/// as `java.class.path`, the boot jars and ANDROID_ROOT in `resource_dir`, a writable `data_dir`
/// and ART's `log_tags` (ANDROID_LOG_TAGS); from then on the VM's stdout and stderr go to os_log,
/// category `output`, and each run ends there with `art main returned` or `art main threw`. Returns
/// 0, or -1 after logging why not: the VM was created for another jar or is ATL's, a previous run
/// is still active, VM creation failed in this process, or the run's thread didn't start.
int dine_art_run(const char *resource_dir, const char *data_dir, const char *class_path,
                 const char *main_class, const char *log_tags);

/// Starts the multi-app probe `name` (dev_multiapp.cpp) on its own thread; it logs
/// `ma probe <name> …`. Returns 0, or -1 for an unknown name or a thread that can't start.
/// `jetsam` runs until iOS kills Dine.
int dine_ma_probe(const char *name);

/// Logs `atl probe now: stack used N KiB …`, the ATL main thread's deepest stack use so far (the first app's), and
/// the process's physical footprint and its peak. For the debugger (`dbg call`).
void dine_atl_probe(void);

/// Throws an exception on a Java thread of no app: D02. -1 while there is no VM.
int dine_atl_throw(void);

/// The view tree of `app`'s window and its dialogs on stdout, so in os_log (category `output`), as
/// the cli host's -c `dump` (ATL's atl_embedded_test_dump), then "artbridge: dump done": a first
/// layout's dump ends alike. NULL once printed, else the problem. Never from the app's Android
/// main thread: it waits for that thread.
const char *dine_atl_dump(struct atl_app *app);

/// `dine_atl_run` for an Instrumentation of `apk`, the class `runner`, in place of an activity; its jar is the
/// bundle's dev/test_runner.jar.
int dine_atl_instrument(const char *apk, const char *runner, const struct dine_atl_window *window, struct atl_app *app);

/// The file in the temp dir that holds the VM's stdout and stderr as written, without the lines the syslog
/// loses; empty until the VM's output is redirected.
const char *dine_output_path(void);

/// Prints `artbridge: mark <id>` on the VM's stdout, behind what was written before.
void dine_atl_mark(int id);

/// The process's physical footprint in bytes; 0 when iOS doesn't say.
uint64_t dine_footprint(void);

#ifdef __cplusplus
}
#endif

#endif
