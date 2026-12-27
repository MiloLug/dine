/* SPDX-License-Identifier: MIT */
#ifndef DINEART_H
#define DINEART_H

#ifdef __cplusplus
extern "C" {
#endif

struct atl_app;               // atl/nav.h
struct atl_embedded_listener; // atl/nav.h

struct dine_atl_window {
  void *view;        // a UIView the app's views go in; it may adopt ATLSurface (atl/surface.h)
  int width, height; // px
  int density_dpi;   // 160 × the screen's scale: ATL converts px to the view's points with it
  int night;         // Configuration.UI_MODE_NIGHT_YES (0x20) or _NO (0x10); 0: unknown
};

/// A handle for the app `dine_atl_run` starts, which atl/nav.h's calls take, also before the
/// start. It lives as long as the process. `listener` (copied; NULL: none) hears its task moves, its
/// start and its end, on threads of any kind (atl/nav.h).
struct atl_app *dine_atl_app_new(const struct atl_embedded_listener *listener);

/// Runs `activity` (NULL: the manifest's main one) of `apk` as `app` through ATL on a new thread
/// that stays its Android main thread. ATL's jars are in `atl_dir`. `prefix_dir` holds the package
/// registry, installed APKs and app data (the APK is installed there unless it already is);
/// `cache_dir` the runtime's caches and tmp files. An app that can't start fails like a running one: the
/// listener's `failed`, then `ended`. `window` is copied; ATL retains its view later, on that thread, so
/// the caller keeps the view until `ended`. The first run creates the process's only VM; each later one runs its app in that VM.
/// It returns -1, after logging why, while the first run is starting and when the art screen
/// made the VM; the listener hears nothing then. A package that already ran in this process can't start,
/// a present limit (:=multi-app::MA4=:).
int dine_atl_run(const char *resource_dir, const char *atl_dir, const char *prefix_dir,
                 const char *cache_dir, const char *apk, const char *activity,
                 const struct dine_atl_window *window, struct atl_app *app);

/// Temporary (:=general-todo::DINE-18=:): Dine's launcher button, until a per-app permissions screen replaces it.
/// Every app's stored permission answers in `prefix_dir` go at ATL's next read of them. 0, else -1
/// with errno. Any thread; no VM needed.
int dine_atl_reset_permissions(const char *prefix_dir);

#ifdef __cplusplus
}
#endif

#endif
