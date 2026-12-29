/* SPDX-License-Identifier: MIT */
#ifndef DINEART_H
#define DINEART_H

#ifdef __cplusplus
extern "C" {
#endif

struct atl_app;               // atl/nav.h
struct atl_embedded_listener; // atl/nav.h
struct atl_embedded_vm_listener;

struct dine_atl_window {
  void *view;        // a UIView the app's views go in; it may adopt ATLSurface (atl/surface.h)
  int width, height; // px
  int density_dpi;   // 160 × the screen's scale: ATL converts px to the view's points with it
  int night;         // Configuration.UI_MODE_NIGHT_YES (0x20) or _NO (0x10); 0: unknown
};

/// Makes the process's one VM on a thread of its own and sets ATL up in it, once, before any other call here and
/// also with no app yet. ATL's jars are in `atl_dir`. `prefix_dir` holds the package registry, installed APKs and app
/// data; `cache_dir` the runtime's caches and tmp files. A path that is NULL is a failure like the VM's own: `listener`
/// (copied) hears `no_vm`, and no app runs in this process. `screen`: the size and density that apps read as the
/// screen's, until the process ends (:=bug-tracker::DINE-26=:); its view isn't used.
void dine_atl_open(const char *resource_dir, const char *atl_dir, const char *prefix_dir, const char *cache_dir,
                   const struct dine_atl_window *screen, const struct atl_embedded_vm_listener *listener);

/// A handle for the app `dine_atl_run` starts, which atl/nav.h's calls take, also before the
/// start. It lives as long as the process. `listener` (copied; NULL: none) hears its task moves, its
/// start and its end, on threads of any kind (atl/nav.h).
struct atl_app *dine_atl_app_new(const struct atl_embedded_listener *listener);

/// Runs `activity` (NULL: the manifest's main one) of `apk` as `app` through ATL on a new thread
/// that stays its Android main thread, once the VM is there; the APK is installed unless it already is.
/// An app that can't start fails like a running one: the listener's `failed`, then `ended`; without a
/// VM only `ended` comes. `window` is copied; ATL retains its view later, on that thread, so the caller
/// keeps the view until `ended`. -1, after logging why, when the process's VM isn't ATL's; the listener
/// hears nothing then. A package can run again once its last run has ended: a start before that waits, and fails
/// (A11) when that end takes longer than ATL's limits allow. A package that runs fails to start (A10).
int dine_atl_run(const char *apk, const char *activity, const struct dine_atl_window *window, struct atl_app *app);

/// Temporary (:=general-todo::DINE-18=:): Dine's launcher button, until a per-app permissions screen replaces it.
/// Every app's stored permission answers in `prefix_dir` go at ATL's next read of them. 0, else -1
/// with errno. Any thread; no VM needed.
int dine_atl_reset_permissions(const char *prefix_dir);

#ifdef __cplusplus
}
#endif

#endif
