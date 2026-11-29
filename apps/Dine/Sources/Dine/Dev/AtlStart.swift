#if DEBUG
import CArtBridge
import Foundation
import OSLog

private let log = Logger(subsystem: "dev.dine.Dine", category: "art")

/// The atl tiles' and the dev control's start of a bundled APK (`dev/widgets.apk`) in ATL's VM: false
/// when it didn't reach the navigator (its log line says why). `env` is process-wide: set it only
/// before a start, never while the app's threads read it. A scenario's fixtures are the APKs beside it.
@MainActor @discardableResult
func startBundledApk(_ navigator: Navigator, _ bundled: String, activity: String?, title: String,
                     env: [String: String] = [:], prefix: URL? = nil) -> Bool {
    // `art/` holds the runtime boot jars, `atl/` ATL's jars, `dev/` the test APKs (xtool.yml)
    let path = Bundle.main.bundleURL.appendingPathComponent(bundled).path
    guard let root = Bundle.main.path(forResource: "art", ofType: nil),
          let atl = Bundle.main.path(forResource: "atl", ofType: nil),
          FileManager.default.fileExists(atPath: path),
          let caches = FileManager.default.urls(for: .cachesDirectory, in: .userDomainMask).first,
          let support = FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask).first
    else {
        log.error("atl: art/, atl/, \(bundled, privacy: .public) or a library dir missing")
        return false
    }
    // the package registry, installed APKs and app data, out of the purgeable Caches
    let prefix = prefix ?? support.appendingPathComponent("dine")
    do {
        try FileManager.default.createDirectory(at: prefix, withIntermediateDirectories: true)
    } catch {
        log.error("atl: can't create \(prefix.path, privacy: .public): \(error, privacy: .public)")
        return false
    }
    for (name, value) in env {
        setenv(name, value, 1)
    }
    if env["DINE_TEST_SCENARIO"] != nil {
        setenv("DINE_TEST_FIXTURES", (path as NSString).deletingLastPathComponent, 1)
    }
    navigator.run(title, apk: path) { window, listener, app in
        dine_atl_run(root, atl, prefix.path, caches.path, path, activity, window, listener, app)
    }
    return true
}
#endif
