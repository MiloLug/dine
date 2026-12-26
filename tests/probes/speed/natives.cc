/* SPDX-License-Identifier: MIT */
// Speed's natives, built as a Linux .so and into Dine's dev builds (JNI_OnLoad renamed to
// JNI_OnLoad_dinespeed).

#include <jni.h>

#if __APPLE__
#include <sys/types.h>

#include <cstdint>

// xnu's sys/resource_private.h, which the SDK leaves out: THSC_CPI fills in instructions, then cycles.
extern "C" int thread_selfcounts(uint32_t kind, void *buf, size_t size);
constexpr uint32_t kThscCpi = 1;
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

// This thread's instructions and cycles so far; null where the system doesn't count them.
jlongArray Counters(JNIEnv *env, jclass) {
#if __APPLE__
  uint64_t counts[2];
  if (thread_selfcounts(kThscCpi, counts, sizeof counts) != 0) {
    env->ThrowNew(env->FindClass("java/lang/IllegalStateException"), "thread_selfcounts failed");
    return nullptr;
  }
  const jlong values[] = {static_cast<jlong>(counts[0]), static_cast<jlong>(counts[1])};
  jlongArray array = env->NewLongArray(2);
  if (array != nullptr) env->SetLongArrayRegion(array, 0, 2, values);
  return array;
#else
  (void)env;
  return nullptr;
#endif
}

const JNINativeMethod kMethods[] = {
    {"counters", "()[J", reinterpret_cast<void *>(Counters)},
    {"globalRefPairs", "(I)V", reinterpret_cast<void *>(Pairs)},
    {"globalRefsAmongLive", "(I)V", reinterpret_cast<void *>(AmongLive)},
};

}  // namespace

JNIEXPORT jint JNI_OnLoad(JavaVM *vm, void *) {
  JNIEnv *env;
  if (vm->GetEnv(reinterpret_cast<void **>(&env), JNI_VERSION_1_6) != JNI_OK) return JNI_ERR;
  jclass cls = env->FindClass("Speed");
  if (cls == nullptr) return JNI_ERR;
  if (env->RegisterNatives(cls, kMethods, sizeof(kMethods) / sizeof(kMethods[0])) != JNI_OK) return JNI_ERR;
  return JNI_VERSION_1_6;
}
