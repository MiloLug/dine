/* SPDX-License-Identifier: MIT */
// Dev builds only (CMake DINE_DEV).

#include "bridge.h"
#include "dineart_dev.h"

#include <atl/atl_embedded.h>

#include <dlfcn.h>
#include <errno.h>
#include <fcntl.h>
#include <mach/mach.h>
#include <pthread.h>
#include <pwd.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/wait.h>
#include <unistd.h>

#include <memory>
#include <string>
#include <vector>

namespace dine {
namespace {

std::string Hex(const void *p) {
  char buf[32];
  snprintf(buf, sizeof buf, "%p", p);
  return buf;
}

std::string ErrnoText(int err) { return std::string("errno ") + std::to_string(err) + " " + strerror(err); }

std::string gProbe;

void Report(const char *name, const std::string &value) {
  os_log(Log(), "art probe %{public}s %{public}s", name, value.c_str());
  gProbe += name;
  gProbe += ' ';
  gProbe += value;
  gProbe += '\n';
}

void ProbeReservation() {
  constexpr size_t kUnit = 64ull << 20;
  auto reserve = [](size_t size) {
    void *p = mmap(nullptr, size, PROT_NONE, MAP_PRIVATE | MAP_ANON, -1, 0);
    return p == MAP_FAILED ? nullptr : p;
  };
  // Largest n in [0, 1024] with an n * 64 MB reservation, assuming smaller ones always fit.
  size_t good = 0, bad = 1025;
  while (bad - good > 1) {
    size_t mid = (good + bad) / 2;
    if (void *p = reserve(mid * kUnit)) {
      munmap(p, mid * kUnit);
      good = mid;
    } else {
      bad = mid;
    }
  }
  void *at = good ? reserve(good * kUnit) : nullptr;
  if (at) munmap(at, good * kUnit);
  Report("reserve-max", std::to_string(good * 64) + " MB at " + Hex(at));
}

void ProbeLowHint() {
  void *hint = reinterpret_cast<void *>(0x10000000);
  void *p = mmap(hint, 16384, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANON, -1, 0);
  if (p == MAP_FAILED) return Report("low-hint", ErrnoText(errno));
  munmap(p, 16384);
  Report("low-hint", Hex(hint) + " got " + Hex(p));
}

void ProbeFork() {
  pid_t pid = fork();
  if (pid == 0) _exit(0);
  if (pid < 0) return Report("fork", ErrnoText(errno));
  waitpid(pid, nullptr, 0);
  Report("fork", "child " + std::to_string(pid));
}

void ProbeStack(size_t size) {
  void *stack = mmap(nullptr, size, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANON, -1, 0);
  pthread_attr_t attr;
  pthread_attr_init(&attr);
  int rc = pthread_attr_setstack(&attr, stack, size);
  pthread_attr_destroy(&attr);
  munmap(stack, size);
  Report(("setstack-" + std::to_string(size / 1024) + "k").c_str(), rc ? ErrnoText(rc) : "ok");
}

void ProbeMprotect() {
  constexpr size_t kSize = 64 * 1024;
  void *p = mmap(nullptr, kSize, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANON, -1, 0);
  int rc = mprotect(static_cast<char *>(p) + 4096, 4096, PROT_NONE);
  Report("mprotect-4k-offset", rc ? ErrnoText(errno) : "ok");
  munmap(p, kSize);
}

void ProbeSymbols() {
  void *self = dlopen(nullptr, RTLD_NOW);
  for (const char *name : {"JNI_CreateJavaVM", "JNI_OnLoad_javacore", "JNI_OnLoad_openjdk",
                           "JNI_OnLoad_dinejniargs"}) {
    Report((std::string("dlsym-") + name).c_str(), self && dlsym(self, name) ? "found" : "missing");
  }
}

void ProbePasswd() {
  struct passwd pw, *found = nullptr;
  char buf[4096];
  int rc = getpwuid_r(getuid(), &pw, buf, sizeof buf, &found);
  if (rc || !found) return Report("getpwuid_r", rc ? ErrnoText(rc) : "no entry");
  Report("getpwuid_r", std::string("uid ") + std::to_string(getuid()) + " name " + pw.pw_name +
                           " home " + pw.pw_dir);
}

struct Run {
  std::string resource_dir, data_dir, class_path, main_class, log_tags;
  bool create_vm;
};

bool gRunning = false;

// java.class.path of the VM a run created; empty when an app's start created it. As with dalvikvm,
// a test's classes are the system loader's, which ART counts as shared by all apps.
std::string gClassPath;

// true when main threw
bool RunMain(JNIEnv *env, const std::string &main_class) {
  jclass loader_class = env->FindClass("java/lang/ClassLoader");
  jobject loader = env->CallStaticObjectMethod(
      loader_class, env->GetStaticMethodID(loader_class, "getSystemClassLoader", "()Ljava/lang/ClassLoader;"));
  jclass cls = nullptr;
  if (loader) {
    jmethodID load = env->GetMethodID(loader_class, "loadClass", "(Ljava/lang/String;)Ljava/lang/Class;");
    cls = static_cast<jclass>(env->CallObjectMethod(loader, load, env->NewStringUTF(main_class.c_str())));
  }
  jmethodID main = cls ? env->GetStaticMethodID(cls, "main", "([Ljava/lang/String;)V") : nullptr;
  if (main) {
    jobjectArray argv = env->NewObjectArray(0, env->FindClass("java/lang/String"), nullptr);
    env->CallStaticVoidMethod(cls, main, argv);
  }
  if (!env->ExceptionCheck()) return false;
  env->ExceptionDescribe();
  // ART's ExceptionDescribe leaves it pending: the thread's detach would hand it to the uncaught
  // handler, whose exit ends Dine
  env->ExceptionClear();
  return true;
}

void *VmThread(void *arg) {
  std::unique_ptr<Run> run(static_cast<Run *>(arg));
  JNIEnv *env = nullptr;
  if (run->create_vm) {
    std::string class_path = "-Djava.class.path=" + run->class_path;
    // -Xone-process as atl_embedded_vm_options gives it to the VM that runs apps
    const JavaVMOption options[] = {{const_cast<char *>("-Xone-process"), nullptr},
                                    {const_cast<char *>(class_path.c_str()), nullptr}};
    env = CreateVm(run->resource_dir, run->data_dir, run->log_tags.c_str(), options, 2);
    if (!env) ParkFailedVmThread();
  } else {
    gVm->AttachCurrentThread(&env, nullptr);
  }
  bool threw = false;
  if (env) {
    threw = RunMain(env, run->main_class);
    gVm->DetachCurrentThread();
  }
  {
    std::lock_guard<std::mutex> lock(gLock);
    gRunning = false;
  }
  // Written once the next run may start, through fd 1 behind the run's own output: Relay keeps the
  // stream's order, so a reader that stops at this line has every line the run wrote.
  if (threw) {
    fputs("art main threw\n", stdout);
  } else if (env) {
    fputs("art main returned\n", stdout);
  }
  fflush(stdout);
  return nullptr;
}

bool gAtlExited = false;
// the first app's main thread's stack, for AtlProbe; null until then
char *gAtlStackLow = nullptr;
char *gAtlStackTop = nullptr;

// The stack's pages fault in on first use and nothing touches them ahead (ART's stack-overflow
// checks are explicit), so the lowest resident page marks the deepest use so far.
size_t AtlStackUsed() {
  // mincore writes a byte for every page the range touches; the stack bounds needn't be aligned
  uintptr_t page = getpagesize();
  uintptr_t low = reinterpret_cast<uintptr_t>(gAtlStackLow) & ~(page - 1);
  uintptr_t top = (reinterpret_cast<uintptr_t>(gAtlStackTop) + page - 1) & ~(page - 1);
  std::vector<char> pages((top - low) / page);
  if (mincore(reinterpret_cast<void *>(low), top - low, pages.data()) != 0) {
    os_log_error(Log(), "atl probe: mincore: %{public}s", strerror(errno));
    return 0;
  }
  size_t i = 0;
  // MINCORE_ANONYMOUS alone also marks pages never touched; PAGED_OUT is compressed
  while (i < pages.size() && !(pages[i] & (MINCORE_INCORE | MINCORE_PAGED_OUT))) i++;
  return (pages.size() - i) * page;
}

kern_return_t TaskVmInfo(task_vm_info_data_t &info) {
  mach_msg_type_number_t count = TASK_VM_INFO_COUNT;
  return task_info(mach_task_self(), TASK_VM_INFO, reinterpret_cast<task_info_t>(&info), &count);
}

void AtlProbe(const char *phase) {
  task_vm_info_data_t info;
  kern_return_t kr = TaskVmInfo(info);
  if (kr != KERN_SUCCESS) return os_log_error(Log(), "atl probe %{public}s: task_info %d", phase, kr);
  size_t used = 0, size = 0;
  {
    std::lock_guard<std::mutex> lock(gLock);  // the stack stays while it is held
    if (gAtlStackLow && !gAtlExited) {
      used = AtlStackUsed();
      size = gAtlStackTop - gAtlStackLow;
    }
  }
  os_log(Log(), "atl probe %{public}s: stack used %zu KiB of %zu KiB, phys_footprint %llu MiB, peak %lld MiB",
         phase, used >> 10, size >> 10, info.phys_footprint >> 20, info.ledger_phys_footprint_peak >> 20);
}

// written before Relay starts, constant afterwards
char gOutputPath[1024] = "";
int gOutputFile = -1;

}  // namespace

std::string DevInstrumentationJar(const std::string &resource_dir) {
  std::string jar = resource_dir + "/../dev/test_runner.jar";
  return access(jar.c_str(), R_OK) == 0 ? jar : "";
}

void DevOutputOpens() {
  const char *temp = getenv("TMPDIR");
  if (!temp) return os_log_error(Log(), "art output file: no TMPDIR");
  snprintf(gOutputPath, sizeof gOutputPath, "%s/vm-output.log", temp);
  gOutputFile = open(gOutputPath, O_WRONLY | O_CREAT | O_TRUNC | O_APPEND, 0600);
  if (gOutputFile < 0) os_log_error(Log(), "art output file: %{public}s", strerror(errno));
}

void DevOutput(const char *data, size_t size) {
  while (gOutputFile >= 0 && size) {
    ssize_t n = write(gOutputFile, data, size);
    if (n < 0 && errno == EINTR) continue;
    if (n <= 0) return;
    data += n;
    size -= n;
  }
}

void DevVmArgs(const std::string &resource_dir, std::string &boot_class_path, std::vector<std::string> &args) {
  // the bundle's dev/ sits next to art/ (xtool.yml)
  for (const char *jar : {"core-junit", "hamcrest", "junit-runner"}) {
    boot_class_path += ":" + resource_dir + "/../dev/" + jar + "-hostdex.jar";
  }
  args.push_back("-Xcheck:jni");
}

void DevAtlVmStarts() {
  // the first layout's dump and the freed lines, for the phone's rows (views:real-app-ios, views:main-ios)
  setenv("ATL_DUMP_VIEWTREE", "1", 1);
  AtlProbe("before vm");
  if (const char *seconds = getenv("DINE_HOLD_VM")) {
    os_log(Log(), "atl vm held");
    usleep(static_cast<useconds_t>(atof(seconds) * 1e6));
  }
}

bool DevAtlFails(const char *step) {
  const char *fails = getenv("DINE_FAIL_VM");
  return fails && !strcmp(fails, step);
}

void DevAtlAppStarted() {
  {
    std::lock_guard<std::mutex> lock(gLock);
    if (!gAtlStackLow) {
      gAtlStackTop = static_cast<char *>(pthread_get_stackaddr_np(pthread_self()));
      gAtlStackLow = gAtlStackTop - pthread_get_stacksize_np(pthread_self());
    }
  }
  AtlProbe("app started");
}

void DevAtlAppExits() {
  std::lock_guard<std::mutex> lock(gLock);
  if (pthread_get_stackaddr_np(pthread_self()) == gAtlStackTop) gAtlExited = true;
}

}  // namespace dine

const char *dine_art_probe(void) {
  using namespace dine;
  gProbe.clear();
  Report("page-size", std::to_string(getpagesize()) + " sysconf " + std::to_string(sysconf(_SC_PAGESIZE)));
  ProbeReservation();
  ProbeLowHint();
  ProbeFork();
  ProbeStack(68 * 1024);
  ProbeStack(80 * 1024);
  ProbeMprotect();
  ProbeSymbols();
  ProbePasswd();
  os_log(Log(), "art probe done");
  return gProbe.c_str();
}

int dine_art_run(const char *resource_dir, const char *data_dir, const char *class_path,
                 const char *main_class, const char *log_tags) {
  using namespace dine;
  std::lock_guard<std::mutex> lock(gLock);
  if (gVmState == VmState::kFailed) {
    os_log_error(Log(), "art: VM creation failed earlier in this process: relaunch Dine");
    return -1;
  }
  if (gRunning || gVmState == VmState::kCreating) {
    os_log_error(Log(), "art: a run is still active");
    return -1;
  }
  bool create = gVmState == VmState::kNone;
  if (!create && gClassPath != class_path) {
    os_log_error(Log(), "art: this process's VM wasn't created for %{public}s: relaunch Dine", class_path);
    return -1;
  }
  if (gOutput < 0) RedirectOutput();
  auto *run = new Run{resource_dir, data_dir, class_path, main_class, log_tags, create};
  if (!StartVmThread(VmThread, run)) {
    delete run;
    return -1;
  }
  if (create) {
    gVmState = VmState::kCreating;
    gClassPath = class_path;
  }
  gRunning = true;
  return 0;
}

void dine_atl_probe(void) { dine::AtlProbe("now"); }

int dine_atl_instrument(const char *apk, const char *runner, const dine_atl_window *window, atl_app *app) {
  os_log(dine::Log(), "atl instrument with %{public}s", runner);
  return dine::StartAtlApp(apk, nullptr, runner, *window, app);
}

const char *dine_output_path(void) { return dine::gOutputPath; }

void dine_atl_mark(int id) {
  printf("artbridge: mark %d\n", id);
  fflush(stdout);
}

uint64_t dine_footprint(void) {
  task_vm_info_data_t info;
  return dine::TaskVmInfo(info) == KERN_SUCCESS ? info.phys_footprint : 0;
}

int dine_atl_throw(void) {
  using namespace dine;
  {
    std::lock_guard<std::mutex> lock(gLock);
    if (gVmState != VmState::kReady) return -1;
  }
  auto body = [](void *) -> void * {
    JavaVMAttachArgs args = {JNI_VERSION_1_6, const_cast<char *>("dine-throws"), nullptr};
    JNIEnv *env;
    if (gVm->AttachCurrentThread(&env, &args) != JNI_OK) return nullptr;
    jclass exception = env->FindClass("java/lang/IllegalStateException");
    env->ThrowNew(exception, "thrown by the dev control");
    gVm->DetachCurrentThread();  // hands the pending exception to the uncaught handler
    return nullptr;
  };
  return StartVmThread(body, nullptr) ? 0 : -1;
}

const char *dine_atl_dump(struct atl_app *app) {
  const char *problem = atl_embedded_test_dump(app);
  if (!problem) {
    puts("artbridge: dump done");
    fflush(stdout);
  }
  return problem;
}
