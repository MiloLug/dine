// SPDX-License-Identifier: MIT
#if DEBUG
import CArtBridge
import CArtDev
import Foundation
import OSLog

private let log = Logger(subsystem: "dev.dine.Dine", category: "art")

/// The atl tiles' and the dev control's start of a bundled APK (`dev/widgets.apk`) in ATL's VM: false
/// when it didn't reach the navigator (its log line says why). `scenario`: the driver app's
/// DINE_TEST_SCENARIO, whose fixtures are the APKs beside it. `runner`: an Instrumentation's class, run in place of
/// an activity.
@MainActor @discardableResult
func startBundledApk(_ navigator: Navigator, _ bundled: String, activity: String?, title: String,
                     scenario: String? = nil, runner: String? = nil) -> Bool {
    let path = Bundle.main.bundleURL.appendingPathComponent(bundled).path
    guard FileManager.default.fileExists(atPath: path) else {
        log.error("atl: \(bundled, privacy: .public) isn't in the bundle")
        return false
    }
    if let scenario {
        // the VM's threads may read the environment meanwhile
        setenv("DINE_TEST_SCENARIO", scenario, 1)
        setenv("DINE_TEST_FIXTURES", (path as NSString).deletingLastPathComponent, 1)
    }
    navigator.run(title, apk: path) { window, app in
        if let runner {
            return dine_atl_instrument(path, runner, window, app)
        }
        return dine_atl_run(path, activity, window, app)
    }
    return true
}
#endif
