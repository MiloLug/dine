/* SPDX-License-Identifier: MIT */
// The natives of Speed and of the widgets APK's ScrollSpeedActivity, built as a Linux .so and into Dine's dev
// builds (JNI_OnLoad renamed to JNI_OnLoad_dinespeed).

#include <jni.h>

#if __APPLE__
#include <sys/resource.h>
#include <sys/types.h>
#include <unistd.h>

#include <cstdint>

// xnu's sys/resource_private.h, which the SDK leaves out: THSC_CPI fills in instructions, then cycles.
extern "C" int thread_selfcounts(uint32_t kind, void *buf, size_t size);
constexpr uint32_t kThscCpi = 1;
// libproc.h's, which the iOS SDK leaves out
extern "C" int proc_pid_rusage(int pid, int flavor, rusage_info_t *buffer);
#endif

namespace {

constexpr int kLive = 1000;

// The live references fill the holes that the VM's start left near the table's end: a new one would
// go into the last of them, at a cost that differs from VM to VM.
void Pairs(JNIEnv *env, jclass cls, jint n) {
  jobject refs[kLive];
  for (jobject &ref : refs) ref = env->NewGlobalRef(cls);
  for (jint i = 0; i < n; i++) env->DeleteGlobalRef(env->NewGlobalRef(cls));
  for (jobject ref : refs) env->DeleteGlobalRef(ref);
}

// The oldest of kLive references goes first, so each new one fills a hole inside the table.
void AmongLive(JNIEnv *env, jclass cls, jint n) {
  static jobject refs[kLive];
  for (jobject &ref : refs) ref = env->NewGlobalRef(cls);
  for (jint i = 0; i < n; i++) {
    jobject &ref = refs[i % kLive];
    env->DeleteGlobalRef(ref);
    ref = env->NewGlobalRef(cls);
  }
  for (jobject ref : refs) env->DeleteGlobalRef(ref);
}

#if __APPLE__
jlongArray Counts(JNIEnv *env, uint64_t instructions, uint64_t cycles) {
  const jlong values[] = {static_cast<jlong>(instructions), static_cast<jlong>(cycles)};
  jlongArray array = env->NewLongArray(2);
  if (array != nullptr) env->SetLongArrayRegion(array, 0, 2, values);
  return array;
}

jlongArray ProcessCounters(JNIEnv *env, jclass) {
  rusage_info_v4 usage;
  if (proc_pid_rusage(getpid(), RUSAGE_INFO_V4, reinterpret_cast<rusage_info_t *>(&usage)) != 0) {
    env->ThrowNew(env->FindClass("java/lang/IllegalStateException"), "proc_pid_rusage failed");
    return nullptr;
  }
  return Counts(env, usage.ri_instructions, usage.ri_cycles);
}
#endif

// This thread's instructions and cycles so far; null where the system doesn't count them.
jlongArray Counters(JNIEnv *env, jclass) {
#if __APPLE__
  uint64_t counts[2];
  if (thread_selfcounts(kThscCpi, counts, sizeof counts) != 0) {
    env->ThrowNew(env->FindClass("java/lang/IllegalStateException"), "thread_selfcounts failed");
    return nullptr;
  }
  return Counts(env, counts[0], counts[1]);
#else
  (void)env;
  return nullptr;
#endif
}

const JNINativeMethod kSpeedMethods[] = {
    {"counters", "()[J", reinterpret_cast<void *>(Counters)},
    {"globalRefPairs", "(I)V", reinterpret_cast<void *>(Pairs)},
    {"globalRefsAmongLive", "(I)V", reinterpret_cast<void *>(AmongLive)},
};

#if __APPLE__
const JNINativeMethod kScrollMethods[] = {
    {"counters", "()[J", reinterpret_cast<void *>(Counters)},
    {"processCounters", "()[J", reinterpret_cast<void *>(ProcessCounters)},
};
#endif

}  // namespace

JNIEXPORT jint JNI_OnLoad(JavaVM *vm, void *) {
  JNIEnv *env;
  if (vm->GetEnv(reinterpret_cast<void **>(&env), JNI_VERSION_1_6) != JNI_OK) return JNI_ERR;
  const JNINativeMethod *methods = kSpeedMethods;
  jint count = sizeof(kSpeedMethods) / sizeof(kSpeedMethods[0]);
  jclass cls = env->FindClass("Speed");
#if __APPLE__
  if (cls == nullptr) {   // loaded by the app
    env->ExceptionClear();
    methods = kScrollMethods;
    count = sizeof(kScrollMethods) / sizeof(kScrollMethods[0]);
    cls = env->FindClass("dev/dine/widgets/ScrollSpeedActivity");
  }
#endif
  if (cls == nullptr || env->RegisterNatives(cls, methods, count) != JNI_OK) return JNI_ERR;
  return JNI_VERSION_1_6;
}
