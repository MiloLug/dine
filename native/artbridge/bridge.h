/* SPDX-License-Identifier: MIT */
#ifndef ARTBRIDGE_BRIDGE_H
#define ARTBRIDGE_BRIDGE_H

// artbridge's internals, shared with dev.cpp (dev builds: DINE_DEV).

#include <jni.h>
#include <os/log.h>

#include <mutex>
#include <string>
#include <vector>

namespace dine {

os_log_t Log();

// The process has one VM: ATL's, or in dev builds that of an art run, since each needs its own class path from
// creation on.
enum class VmState { kNone, kCreating, kReady, kFailed };

extern std::mutex gLock;
extern JavaVM *gVm;
extern VmState gVmState;
// the VM's stdout and stderr, relayed to os_log; -1 until RedirectOutput
extern int gOutput;

void RedirectOutput();

// nullptr when creation fails, after logging: the caller reports it and then parks its thread.
JNIEnv *CreateVm(const std::string &resource_dir, const std::string &data_dir, const char *log_tags,
                 const JavaVMOption *extra, int n_extra);
// For the thread of a failed CreateVm: ART may have attached it before failing, and a thread that
// exits attached aborts the process.
[[noreturn]] void ParkFailedVmThread();

// a detached thread with an 8 MiB stack; false after logging the error
bool StartVmThread(void *(*body)(void *), void *arg);

#ifdef DINE_DEV
void DevVmArgs(const std::string &resource_dir, std::string &boot_class_path, std::vector<std::string> &args);
// On the VM's thread, before anything of ATL's: the rows' variables, and DINE_HOLD_VM.
void DevAtlVmStarts();
// DINE_FAIL_VM names this step of the VM's making or of an app's start.
bool DevAtlFails(const char *step);
// On an app's main thread, attached, at its start; and as it exits. The first app's stack is measured.
void DevAtlAppStarted();
void DevAtlAppExits();
#else
inline void DevVmArgs(const std::string &, std::string &, std::vector<std::string> &) {}
inline void DevAtlVmStarts() {}
inline bool DevAtlFails(const char *) { return false; }
inline void DevAtlAppStarted() {}
inline void DevAtlAppExits() {}
#endif

}  // namespace dine

#endif
