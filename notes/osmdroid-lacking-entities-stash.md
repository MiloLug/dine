<!-- SPDX-License-Identifier: MIT -->
# osmdroid: lacking entities that crash it

What osmdroid 6.1.20's demo app (`third_party/apks/OpenStreetMapViewer-release.apk`,
`docs/first-run.md` §8) calls that Dine lacks and no stage, todo or tracker entry owns. Each entry
throws when reached (`NoSuchMethodError`, or `UnsatisfiedLinkError` for the native library); on the
app's main thread that ends the app. The other unowned gaps from the same scan, its method and its
limits are in `lacking-entities-stash.md`. An entry leaves this file when it is fixed or a stage or
a code takes it.

| # | Entity | Called from | Reached when | Evidence |
|---|---|---|---|---|
| 6 | the APK's `lib/arm64-v8a/libsqliteX.so` (requery's `org.sqlite.database`) | GeoPackage's `GeoPackageDatabase.getAndroidBindingsSQLiteDatabase` (`System.loadLibrary("sqliteX")`) | the GeoPackage samples | code reading; not run, see below |

Entry 6: iOS loads no `.so` from an APK (`notes/meta.md`), and `System.loadLibrary` resolves only
libraries linked into the app (`notes/atl-port.md`). :=atl-port::M8a=:'s import only warns about an APK's native
libraries. On gtk the start aborts before any sample, while ATL unpacks the library
(:=general-todo::ATL-106=:).

osmdroid's own code also calls `ViewGroup.onTrackballEvent`, which ATL never calls
(`lacking-entities-stash.md`).
