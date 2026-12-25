// SPDX-License-Identifier: MIT
import Foundation

/// ATL's prefix: the package registry, installed APKs and app data, out of the purgeable Caches.
/// nil when iOS gives no Application Support dir.
func dinePrefix() -> URL? {
    FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask).first?
        .appendingPathComponent("dine")
}
