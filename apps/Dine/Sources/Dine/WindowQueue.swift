// SPDX-License-Identifier: MIT
import CArtBridge

/// What Dine may have to tell the user about an app, or about all of them.
enum WindowEvent {
    /// The app ended with this failure; a D code: something failed outside the apps.
    case failed(atl_failure_code)
    case hung
    case vmStuck
}

enum WindowPolicy {
    /// The one place that decides which event shows a window. `inFront`: the app was on the screen when it
    /// happened, for an event of no app it doesn't count.
    static func shows(_ event: WindowEvent, inFront: Bool, devBuild: Bool) -> Bool {
        switch event {
        case .failed(ATL_FAILURE_OUT_OF_MEMORY): inFront
        case .failed(ATL_FAILURE_OWN_HANDLER): devBuild
        case .failed(ATL_FAILURE_HUNG), .failed(ATL_FAILURE_START_HUNG): false  // the user closed it from its question
        case .failed: true
        case .hung: inFront
        case .vmStuck: true
        }
    }
}

/// Dine's windows, one open at a time; the others wait in the order they came.
struct WindowQueue<Content> {
    enum Key: Hashable {
        case failed(app: String)
        case hung(app: String)
        case failedOutsideApps
        case vmStuck
    }

    private(set) var entries: [(key: Key, content: Content)] = []

    var open: (key: Key, content: Content)? { entries.first }

    /// False when that window is open or waits already: the first one stays. An app's crash takes the place of its
    /// question, or removes it.
    @discardableResult
    mutating func add(_ key: Key, _ content: Content) -> Bool {
        guard !entries.contains(where: { $0.key == key }) else {
            if case .failed(let app) = key { remove(.hung(app: app)) }
            return false
        }
        if case .failed(let app) = key, let question = entries.firstIndex(where: { $0.key == .hung(app: app) }) {
            entries[question] = (key, content)
        } else if key == .vmStuck {
            entries.insert((key, content), at: 0)  // no other window can be acted on until the VM answers
        } else {
            entries.append((key, content))
        }
        return true
    }

    mutating func remove(_ key: Key) {
        entries.removeAll { $0.key == key }
    }
}
