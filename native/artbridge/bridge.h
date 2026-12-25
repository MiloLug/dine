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

// The process has one VM. Runs attach to it once it's ready; ATL needs its own class path from
// creation on, so it only starts on a process with no VM yet.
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
// On the first app's ATL main thread: at its start, once the VM exists, and as it ends.
void DevAtlThreadStarted();
void DevAtlVmCreated();
void DevAtlExited();
// On a later app's main thread, at its start.
void DevAtlAppStarted();
#else
inline void DevVmArgs(const std::string &, std::string &, std::vector<std::string> &) {}
inline void DevAtlThreadStarted() {}
inline void DevAtlVmCreated() {}
inline void DevAtlExited() {}
inline void DevAtlAppStarted() {}
#endif

}  // namespace dine

#endif
