/* SPDX-License-Identifier: MIT */
#include "bridge.h"
#include "dineart.h"
#include "jni_symbols.h"

#include <CoreFoundation/CoreFoundation.h>
#include <art_embedder.h>
#include <atl/atl_embedded.h>
#include <errno.h>
#include <pthread.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <unistd.h>

#include <condition_variable>
#include <memory>
#include <string>
#include <vector>

namespace dine {

os_log_t Log() {
  static os_log_t log = os_log_create("dev.dine.Dine", "art");
  return log;
}

std::mutex gLock;
JavaVM *gVm = nullptr;
VmState gVmState = VmState::kNone;
// fds 1 and 2 write into a socket; Relay sends each line to os_log. A socket rather than a pipe so
// Drain can read without blocking while Relay blocks on the same descriptor.
int gOutput = -1;

namespace {

// its own category: readers tell the VM's output from artbridge's and Dine's own `art` lines
os_log_t OutputLog() {
  static os_log_t log = os_log_create("dev.dine.Dine", "output");
  return log;
}

void EmitLines(std::string &pending, const char *data, size_t size) {
  DevOutput(data, size);
  pending.append(data, size);
  for (size_t nl; (nl = pending.find('\n')) != std::string::npos; pending.erase(0, nl + 1)) {
    os_log(OutputLog(), "%{public}s", pending.substr(0, nl).c_str());
  }
}

void *Relay(void *) {
  std::string pending;
  char buf[4096];
  for (;;) {
    ssize_t n = recv(gOutput, buf, sizeof buf, 0);
    if (n < 0 && errno == EINTR) continue;
    if (n <= 0) return nullptr;
    EmitLines(pending, buf, n);
  }
}

// The process is about to die: whatever Relay hasn't read yet would be lost.
void Drain() {
  std::string pending;
  char buf[4096];
  for (ssize_t n; (n = recv(gOutput, buf, sizeof buf, MSG_DONTWAIT)) > 0;) EmitLines(pending, buf, n);
  if (!pending.empty()) os_log(OutputLog(), "%{public}s", pending.c_str());
}

void OnAbort(int sig) {
  Drain();
  signal(sig, SIG_DFL);
  raise(sig);
}

}  // namespace

void RedirectOutput() {
  int fds[2];
  if (socketpair(AF_UNIX, SOCK_STREAM, 0, fds) != 0) {
    os_log_error(Log(), "art socketpair: %{public}s", strerror(errno));
    return;
  }
  dup2(fds[1], STDOUT_FILENO);
  dup2(fds[1], STDERR_FILENO);
  close(fds[1]);
  gOutput = fds[0];
  DevOutputOpens();
  setvbuf(stdout, nullptr, _IOLBF, 0);
  pthread_t thread;
  pthread_create(&thread, nullptr, Relay, nullptr);
  pthread_detach(thread);
  // LOG(FATAL) ends in abort(); System.exit in exit().
  struct sigaction sa = {};
  sa.sa_handler = OnAbort;
  sigaction(SIGABRT, &sa, nullptr);
  atexit(Drain);
}

namespace {

// ART's default order (dine-art/art/runtime/parsed_options.cc), which a static link can't derive:
// it looks next to libart.so. Its junit jars come in dev builds only (DevVmArgs).
constexpr const char *kBootJars[] = {
    "core-oj", "apachehttp", "apache-xml", "bouncycastle", "conscrypt", "core-libart", "okhttp",
};

constexpr size_t kVmThreadStack = 8 << 20;

// empty when the phone's zone has no name
std::string SystemTimeZoneId() {
  CFTimeZoneRef zone = CFTimeZoneCopySystem();
  char id[128] = "";
  if (!CFStringGetCString(CFTimeZoneGetName(zone), id, sizeof id, kCFStringEncodingUTF8)) id[0] = 0;
  CFRelease(zone);
  return id;
}

// For threads of no app: iOS has no writable /tmp. A -D property would be final, and each app sets its own.
void SetTempDir(JNIEnv *env, const std::string &dir) {
  jclass system = env->FindClass("java/lang/System");
  jmethodID set = env->GetStaticMethodID(system, "setProperty",
                                         "(Ljava/lang/String;Ljava/lang/String;)Ljava/lang/String;");
  jstring key = env->NewStringUTF("java.io.tmpdir"), value = env->NewStringUTF(dir.c_str());
  env->DeleteLocalRef(env->CallStaticObjectMethod(system, set, key, value));
  env->DeleteLocalRef(value);
  env->DeleteLocalRef(key);
  env->DeleteLocalRef(system);
}

}  // namespace

void ParkFailedVmThread() {
  for (;;) pause();
}

JNIEnv *CreateVm(const std::string &resource_dir, const std::string &data_dir, const char *log_tags,
                 const JavaVMOption *extra, int n_extra) {
  setenv("ANDROID_ROOT", resource_dir.c_str(), 1);
  setenv("ANDROID_DATA", data_dir.c_str(), 1);
  setenv("XDG_CACHE_HOME", data_dir.c_str(), 1);
  setenv("ANDROID_LOG_TAGS", log_tags, 1);
  setenv("ANDROID_PRINTF_LOG", "brief", 1);

  std::string boot = "-Xbootclasspath:";
  for (const char *jar : kBootJars) {
    if (jar != kBootJars[0]) boot += ':';
    boot += resource_dir + "/" + jar + "-hostdex.jar";
  }
  std::vector<std::string> args = {
      "-Xint", "-Xusejit:false", "-Xnorelocate", "-XX:DumpNativeStackOnSigQuit:false",
      // libcore's default zone (java.util.TimeZone)
      "-Dpersist.sys.timezone=" + SystemTimeZoneId(),
  };
  DevVmArgs(resource_dir, boot, args);
  args.insert(args.begin(), boot);
  std::vector<JavaVMOption> options;
  for (const std::string &arg : args) options.push_back({const_cast<char *>(arg.c_str()), nullptr});
  options.insert(options.end(), extra, extra + n_extra);
  JavaVMInitArgs init = {JNI_VERSION_1_6, static_cast<jint>(options.size()), options.data(), JNI_FALSE};
  for (size_t i = 0; i < dine_jni_symbols_count; i++) {
    art_register_jni_symbols(dine_jni_symbols[i].library, dine_jni_symbols[i].names, dine_jni_symbols[i].count);
  }

  JavaVM *vm = nullptr;
  JNIEnv *env = nullptr;
  if (JNI_CreateJavaVM(&vm, &env, &init) != JNI_OK) {
    {
      // final for the process: whether ART takes a second creation after a failed one is untried
      std::lock_guard<std::mutex> lock(gLock);
      gVmState = VmState::kFailed;
    }
    os_log_error(Log(), "art JNI_CreateJavaVM failed");
    return nullptr;
  }
  SetTempDir(env, data_dir);
  std::lock_guard<std::mutex> lock(gLock);
  gVm = vm;
  gVmState = VmState::kReady;
  os_log(Log(), "art vm created");
  return env;
}

bool StartVmThread(void *(*body)(void *), void *arg) {
  pthread_attr_t attr;
  pthread_attr_init(&attr);
  pthread_attr_setstacksize(&attr, kVmThreadStack);
  pthread_t thread;
  int rc = pthread_create(&thread, &attr, body, arg);
  pthread_attr_destroy(&attr);
  if (rc != 0) {
    os_log_error(Log(), "art pthread_create: %{public}s", strerror(rc));
    return false;
  }
  pthread_detach(thread);
  return true;
}

namespace {

// written before the VM's thread starts, constant afterwards
struct AtlFiles {
  std::string resource_dir, cache_dir, api_impl, framework_res, instrumentation_jar;
} gFiles;

struct AtlRun {
  std::string apk, activity, runner;
  dine_atl_window window;
  atl_app *app;
};

atl_embedded_config Config(const dine_atl_window &window) {
  return {
      .api_impl_jar = gFiles.api_impl.c_str(),
      .framework_res_apk = gFiles.framework_res.c_str(),
      .instrumentation_jar = gFiles.instrumentation_jar.empty() ? nullptr : gFiles.instrumentation_jar.c_str(),
      .window_width = window.width,
      .window_height = window.height,
      .density_dpi = window.density_dpi,
      .night = window.night,
  };
}

enum class Atl { kNone, kMaking, kReady, kFailed };
Atl gAtl = Atl::kNone;  // under gLock; kReady and kFailed are final
std::condition_variable gAtlChanged;

void SetAtl(Atl state) {
  {
    std::lock_guard<std::mutex> lock(gLock);
    gAtl = state;
    if (state == Atl::kFailed) gVmState = VmState::kFailed;
  }
  gAtlChanged.notify_all();
}

void NoVm(const char *why) {
  os_log_error(Log(), "atl: no VM: %{public}s", why);
  atl_embedded_no_vm(why);
  SetAtl(Atl::kFailed);
}

// makes the VM and sets ATL up in it, for the apps' threads to attach to
void *AtlVmThread(void *) {
  os_log(Log(), "atl vm start");
  DevAtlVmStarts();
  const atl_embedded_config config = Config({});
  int n_options;
  JavaVMOption *options = atl_embedded_vm_options(&config, &n_options);
  if (!options || DevAtlFails("options")) {
    NoVm("the VM's options can't be made");
    return nullptr;
  }
  // *:i: ATL logs its lifecycle (onResume) at info
  JNIEnv *env = CreateVm(gFiles.resource_dir, gFiles.cache_dir, "*:i", options, n_options);
  atl_embedded_vm_options_free(options, n_options);
  if (!env) {
    NoVm("the VM can't be made");
    ParkFailedVmThread();
  }
  if (atl_embedded_vm_init(env) != 0 || DevAtlFails("setup")) {
    NoVm("ATL can't be set up in the VM");
  } else {
    os_log(Log(), "atl vm ready");
    SetAtl(Atl::kReady);
  }
  // ART aborts the process when a thread it knows exits attached
  gVm->DetachCurrentThread();
  return nullptr;
}

// an app, on its Android main thread
void *AtlAppThread(void *arg) {
  std::unique_ptr<AtlRun> run(static_cast<AtlRun *>(arg));
  os_log(Log(), "atl app start %{public}s", run->apk.substr(run->apk.rfind('/') + 1).c_str());
  atl_embedded_app_starts(run->app);
  bool ready;
  {
    std::unique_lock<std::mutex> lock(gLock);
    gAtlChanged.wait(lock, [] { return gAtl != Atl::kMaking; });
    ready = gAtl == Atl::kReady;
  }
  if (!ready) {
    atl_embedded_no_start(run->app);
    return nullptr;
  }
  JavaVMAttachArgs args = {JNI_VERSION_1_6, const_cast<char *>("main"), nullptr};
  JNIEnv *env;
  if (gVm->AttachCurrentThread(&env, &args) != JNI_OK) {
    os_log_error(Log(), "atl: can't attach the app's thread");
    atl_embedded_start_failed(run->app, "its main thread can't attach to the VM");
    return nullptr;
  }
  DevAtlAppStarted();
  atl_embedded_config config = Config(run->window);
  config.apk = run->apk.c_str();
  config.activity = run->activity.empty() ? nullptr : run->activity.c_str();
  config.instrumentation = run->runner.empty() ? nullptr : run->runner.c_str();
  config.surface = run->window.view;
  config.app = run->app;
  int rc = atl_embedded_main(env, &config);  // its listener hears of the end
  os_log(Log(), "atl app main returned %d", rc);
  gVm->DetachCurrentThread();
  DevAtlAppExits();
  return nullptr;
}

}  // namespace

int StartAtlApp(const char *apk, const char *activity, const char *runner, const dine_atl_window &window, atl_app *app) {
  {
    std::lock_guard<std::mutex> lock(gLock);
    if (gAtl == Atl::kNone) {
      os_log_error(Log(), "atl: this process's VM isn't ATL's: relaunch Dine");
      return -1;
    }
  }
  auto *run = new AtlRun{apk, activity ? activity : "", runner ? runner : "", window, app};
  if (DevAtlFails("app-thread") || !StartVmThread(AtlAppThread, run)) {
    delete run;
    atl_embedded_start_failed(app, "it gets no thread");
  }
  return 0;
}

}  // namespace dine

atl_app *dine_atl_app_new(const atl_embedded_listener *listener) { return atl_embedded_app_new(listener); }

// Temporary (:=general-todo::DINE-18=:)
int dine_atl_reset_permissions(const char *prefix_dir) { return atl_embedded_reset_permissions(prefix_dir); }

void dine_atl_open(const char *resource_dir, const char *atl_dir, const char *prefix_dir, const char *cache_dir,
                   const dine_atl_window *screen, const atl_embedded_vm_listener *listener) {
  using namespace dine;
  {
    std::lock_guard<std::mutex> lock(gLock);
    if (gVmState != VmState::kNone) {
      os_log_error(Log(), "atl: this process has a VM already: relaunch Dine");
      return;
    }
    gVmState = VmState::kCreating;
    gAtl = Atl::kMaking;
    if (gOutput < 0) RedirectOutput();
  }
  const atl_embedded_config config = Config(*screen);
  if (atl_embedded_open(&config, prefix_dir, listener) != 0) {
    return NoVm(prefix_dir ? "Dine's directory can't be opened" : "iOS gives no Application Support directory");
  }
  if (!resource_dir || !atl_dir || !cache_dir) {
    return NoVm(!resource_dir ? "Dine's bundle has no art/" : !atl_dir ? "Dine's bundle has no atl/" : "iOS gives no Caches directory");
  }
  gFiles = {resource_dir, cache_dir, std::string(atl_dir) + "/api-impl.jar", std::string(atl_dir) + "/framework-res.apk",
            DevInstrumentationJar(resource_dir)};
  if (!StartVmThread(AtlVmThread, nullptr)) NoVm("the VM gets no thread");
}

int dine_atl_run(const char *apk, const char *activity, const dine_atl_window *window, atl_app *app) {
  return dine::StartAtlApp(apk, activity, nullptr, *window, app);
}
