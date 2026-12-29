// SPDX-License-Identifier: MIT
#if DEBUG
import CArtBridge
import CArtDev
import Darwin
import Foundation
import OSLog
import UIKit

private let log = Logger(subsystem: "dev.dine.Dine", category: "art")

private final class BlackController: UIViewController {
    override var prefersStatusBarHidden: Bool { true }
    override var prefersHomeIndicatorAutoHidden: Bool { true }

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = .black
    }
}

/// The phone suites' control of Dine (tests/harness: app-ui, apps, runtime, toolchain, app-code): one
/// request line, one JSON reply per connection on 127.0.0.1:$DINE_CONTROL_PORT (usbmux). Its verbs
/// run Dine's own paths: the tiles' start, the gestures' Back and Home, the apps list's return, the
/// dev screens' runs. `start`, `instrument`, `hello`, `probe` and `art` leave their results to the log. `output` reads
/// the VM's output by byte offset, in whole lines, with Dine's footprint; `mark` writes a numbered line into it; `screen` is iOS's side of
/// the status bar and of the screen that stays on. `back`,
/// `minimize`, `restore`, `close`, `wait` and `dump` take an app, its APK's path in the bundle, all but `close`
/// and `wait` else mean the current one. `close` and `wait` press the button of the app's open question; `close` without
/// one is the user's from elsewhere; what a person can't do on Dine's screen, as Back in an app that isn't in front, is an error.
/// `blank` puts a black window over everything, until Dine quits, and keeps the phone awake.
/// `reset` leaves a Dine for the next row: no app runs, no window is open, and what the apps stored is gone, but for their installs.
enum DevControl {
    @MainActor private static var navigator: Navigator?
    @MainActor private static var black: UIWindow?
    @MainActor private static var awake = UIBackgroundTaskIdentifier.invalid

    /// Whether the VM is made when Dine opens. DINE_NO_VM at launch: only by the first app's start, since an `art` run
    /// needs a VM of its own.
    static let opensVM = getenv("DINE_NO_VM") == nil

    /// DINE_TEST_PREFIX at launch: a prefix with no installs and no app data, not the one a person's own starts use.
    static let testPrefix: URL? = {
        guard getenv("DINE_TEST_PREFIX") != nil else { return nil }
        let prefix = FileManager.default.temporaryDirectory.appendingPathComponent("dine-prefix")
        try? FileManager.default.removeItem(at: prefix)
        return prefix
    }()

    /// DINE_TEST_FIXTURES comes as a path in the bundle; nothing else runs yet that reads the environment.
    static func vmOpens() {
        if let fixtures = getenv("DINE_TEST_FIXTURES").map({ String(cString: $0) }), !fixtures.hasPrefix("/") {
            setenv("DINE_TEST_FIXTURES", Bundle.main.bundleURL.appendingPathComponent(fixtures).path, 1)
        }
    }

    /// From the launcher's first appearance on; a launch without the port serves nothing.
    @MainActor static func attach(_ navigator: Navigator) {
        guard Self.navigator == nil else { return }
        Self.navigator = navigator
        guard let value = ProcessInfo.processInfo.environment["DINE_CONTROL_PORT"], let port = UInt16(value), port > 0 else {
            return
        }
        let thread = Thread { serve(port: port) }
        thread.name = "dine control"
        thread.start()
    }

    private static func serve(port: UInt16) {
        let fd = socket(AF_INET, SOCK_STREAM, 0)
        guard fd >= 0 else { return log.error("control: socket: \(String(cString: strerror(errno)), privacy: .public)") }
        var one: Int32 = 1
        setsockopt(fd, SOL_SOCKET, SO_REUSEADDR, &one, socklen_t(MemoryLayout<Int32>.size))
        var address = sockaddr_in()
        address.sin_len = UInt8(MemoryLayout<sockaddr_in>.size)
        address.sin_family = sa_family_t(AF_INET)
        address.sin_port = port.bigEndian
        address.sin_addr.s_addr = inet_addr("127.0.0.1")
        let bound = withUnsafePointer(to: &address) {
            $0.withMemoryRebound(to: sockaddr.self, capacity: 1) { bind(fd, $0, socklen_t(MemoryLayout<sockaddr_in>.size)) }
        }
        guard bound == 0, listen(fd, 8) == 0 else {
            close(fd)
            return log.error("control: can't listen on 127.0.0.1:\(port): \(String(cString: strerror(errno)), privacy: .public)")
        }
        log.notice("control: listening on 127.0.0.1:\(port)")
        while true {
            let client = accept(fd, nil, nil)
            guard client >= 0 else {
                if errno == EINTR { continue }
                return log.error("control: accept: \(String(cString: strerror(errno)), privacy: .public)")
            }
            var timeout = timeval(tv_sec: 5, tv_usec: 0)
            setsockopt(client, SOL_SOCKET, SO_RCVTIMEO, &timeout, socklen_t(MemoryLayout<timeval>.size))
            setsockopt(client, SOL_SOCKET, SO_SNDTIMEO, &timeout, socklen_t(MemoryLayout<timeval>.size))
            setsockopt(client, SOL_SOCKET, SO_NOSIGPIPE, &one, socklen_t(MemoryLayout<Int32>.size))
            if let line = readLine(client) {
                send(client, reply(line))
            }
            close(client)
        }
    }

    private static func readLine(_ fd: Int32) -> String? {
        var line = [UInt8]()
        var buffer = [UInt8](repeating: 0, count: 4096)
        while true {
            let n = recv(fd, &buffer, buffer.count, 0)
            guard n > 0 else { return nil }
            if let end = buffer[..<n].firstIndex(of: UInt8(ascii: "\n")) {
                line += buffer[..<end]
                return String(decoding: line, as: UTF8.self)
            }
            line += buffer[..<n]
        }
    }

    private static func send(_ fd: Int32, _ object: [String: Any]) {
        guard var data = try? JSONSerialization.data(withJSONObject: object) else { return }
        data.append(UInt8(ascii: "\n"))
        data.withUnsafeBytes { bytes in
            var sent = 0
            while sent < bytes.count {
                let n = Darwin.send(fd, bytes.baseAddress! + sent, bytes.count - sent, 0)
                guard n > 0 else { return }
                sent += n
            }
        }
    }

    /// On the server's thread: Navigator's calls only post to the apps' Android threads, so the main
    /// thread never waits on this one.
    private static func reply(_ line: String) -> [String: Any] {
        let verb = line.prefix { $0 != " " }
        let rest = line.dropFirst(verb.count).drop { $0 == " " }
        switch verb {
        case "ping":
            return ["ok": true]
        case "start":
            return start(rest, instrumented: false)
        case "instrument":
            return start(rest, instrumented: true)
        case "output":
            return output(rest)
        case "mark":
            guard let request = try? JSONSerialization.jsonObject(with: Data(rest.utf8)) as? [String: Any],
                  let id = (request["id"] as? Int).flatMap({ Int32(exactly: $0) })
            else {
                return ["error": "usage: mark {\"id\": 1}"]
            }
            dine_atl_mark(id)
            return ["ok": true]
        case "apps":
            return onMain { navigator in
                let apps = navigator.devApps.map { ["apk": bundled($0.apk), "name": $0.name, "front": $0.front] as [String: Any] }
                    + navigator.devStopped.map { ["apk": bundled($0.apk), "name": $0.name, "front": false, "stopped": $0.code] }
                return ["ok": true, "apps": apps, "ending": navigator.devEnding.map(bundled)]
            }
        case "back", "minimize":
            return onMain { navigator in
                if !rest.isEmpty, !navigator.devApps.contains(where: { $0.front && bundled($0.apk) == rest }) {
                    return ["error": "\(rest) isn't in front"]
                }
                navigator.perform(verb == "back" ? .back : .home)
                return ["ok": true]
            }
        case "close", "wait":
            return onMain { navigator in
                guard let app = navigator.devApps.first(where: { bundled($0.apk) == rest }) else { return ["error": "\(rest) doesn't run"] }
                switch navigator.windows.devAnswer(app.id, wait: verb == "wait") {
                case .answered: break
                case .waits: return ["error": "\(rest)'s question waits behind another window"]
                case .none:
                    if verb == "wait" { return ["error": "\(rest) has no question open"] }
                    navigator.close(app.handle)
                }
                return ["ok": true]
            }
        case "reset":
            return reset()
        case "restore":
            return rest.isEmpty ? restore() : restore(String(rest))
        case "settled":
            return ["ok": true, "settled": onMain { navigator in navigator.devSettled }]
        case "window":
            return window(rest)
        case "windows":
            return ["ok": true, "windows": onMain { navigator in navigator.windows.devWindows }]
        case "screen":  // what iOS makes of the app's flags, not what Dine asked for
            return onMain { _ in
                let bar = UIApplication.shared.appsWindow?.windowScene?.statusBarManager
                return ["ok": true, "statusBar": bar?.isStatusBarHidden == false, "staysOn": UIApplication.shared.isIdleTimerDisabled]
            }
        case "blank":
            return onMain { _ in blank() } ? ["ok": true] : ["error": "Dine has no window"]
        case "clipboard":  // after Dine's own copy: iOS asks before another app's is read
            return ["ok": true, "text": onMain { _ in UIPasteboard.general.string } ?? ""]
        case "stay":  // iOS suspends Dine about a second after it leaves the screen
            return onMain { _ in stayAwake() } ? ["ok": true] : ["ok": false, "error": "iOS gives no background task"]
        case "hello":
            onMain { _ in HelloView.logNative() }
            return ["ok": true]
        case "probe":
            _ = onMain { _ in ProbeChecks.run() }
            return ["ok": true]
        case "art":
            return art(rest)
        case "reports":
            return ["ok": true, "reports": reports()]
        case "throw":
            return dine_atl_throw() == 0 ? ["ok": true] : ["error": "there is no VM yet"]
        case "dump":
            let running = onMain { navigator in
                rest.isEmpty ? navigator.devCurrentApp : navigator.devApps.first { bundled($0.apk) == rest }?.handle
            }
            guard let app = running else { return ["error": rest.isEmpty ? "no app runs" : "\(rest) doesn't run"] }
            if let problem = dine_atl_dump(app) {
                return ["error": "dump: \(String(cString: problem))"]
            }
            return ["ok": true]
        default:
            return ["error": "unknown verb \"\(verb.prefix(32))\""]
        }
    }

    @MainActor private static func blank() -> Bool {
        guard let scene = UIApplication.shared.appsWindow?.windowScene else { return false }
        let window = UIWindow(windowScene: scene)
        window.windowLevel = UIWindow.Level(3000)  // above Dine's own windows
        window.rootViewController = BlackController()
        window.isHidden = false
        black = window
        UIApplication.shared.isIdleTimerDisabled = true
        return true
    }

    /// Seconds an app's end may take here: one that takes longer leaves something behind.
    private static let resetLimit = 10.0

    private static func reset() -> [String: Any] {
        guard let prefix = testPrefix else { return ["error": "reset: only with DINE_TEST_PREFIX, else it is a person's own data"] }
        onMain { navigator in navigator.devCloseAll() }
        let deadline = Date().addingTimeInterval(resetLimit)
        while true {
            let left = onMain { navigator in
                navigator.devApps.map(\.name) + navigator.devEnding.map(bundled)
                    + (navigator.devSettled && !navigator.devCovered ? [] : ["the launcher isn't back"])
            }
            if left.isEmpty { break }
            if Date() > deadline { return ["error": "after \(Int(resetLimit)) s: \(left.joined(separator: ", "))"] }
            usleep(50_000)
        }
        onMain { navigator in
            navigator.devForgetStopped()
            navigator.windows.devClear()
            navigator.windows.devOverride(language: nil, textSize: nil)
        }
        do {
            for part in ["data", "reports"] {
                let directory = prefix.appendingPathComponent(part)
                guard FileManager.default.fileExists(atPath: directory.path) else { continue }
                for item in try FileManager.default.contentsOfDirectory(at: directory, includingPropertiesForKeys: nil) {
                    try FileManager.default.removeItem(at: item)
                }
            }
        } catch {
            return ["error": "reset: \(error)"]
        }
        guard dine_atl_reset_permissions(prefix.path) == 0 else {
            return ["error": "reset: the permissions: \(String(cString: strerror(errno)))"]
        }
        return ["ok": true, "footprint": Int(dine_footprint())]
    }

    /// `start` runs an activity of the APK, `instrument` an Instrumentation of it; the rules are the same.
    /// `covered`: a container was still over the launcher as it started.
    private static func start(_ rest: Substring, instrumented: Bool) -> [String: Any] {
        let request = (try? JSONSerialization.jsonObject(with: Data(rest.utf8))) as? [String: Any]
        let runner = instrumented ? request?["runner"] as? String : nil
        guard let request, let apk = request["apk"] as? String, !instrumented || runner != nil else {
            return ["error": instrumented
                ? "usage: instrument {\"apk\": \"dev/app-code/x.apk\", \"runner\": …, \"title\": …}"
                : "usage: start {\"apk\": \"dev/x.apk\", \"activity\": …, \"title\": …}"]
        }
        let activity = request["activity"] as? String
        let title = request["title"] as? String ?? (apk as NSString).lastPathComponent
        return onMain { navigator in
            if let front = navigator.devApps.first(where: { $0.front }), bundled(front.apk) != apk {
                return ["error": "\(bundled(front.apk)) is in front: minimize it first"]
            }
            let covered = navigator.devCovered
            guard startBundledApk(navigator, apk, activity: activity, title: title, runner: runner) else {
                return ["error": "\(apk) didn't start: see Dine's atl: line"]
            }
            return ["ok": true, "covered": covered]
        }
    }

    /// The VM's output from byte `from`: at most 64 KB that end at a newline, or 64 KB of a longer line.
    private static func output(_ rest: Substring) -> [String: Any] {
        guard let request = try? JSONSerialization.jsonObject(with: Data(rest.utf8)) as? [String: Any],
              let from = request["from"] as? Int, from >= 0
        else {
            return ["error": "usage: output {\"from\": 0}"]
        }
        let limit = 64 << 10
        var data = Data()
        if let file = FileHandle(forReadingAtPath: String(cString: dine_output_path())) {
            defer { try? file.close() }
            do {
                try file.seek(toOffset: UInt64(from))
                data = try file.read(upToCount: limit) ?? Data()
            } catch {
                return ["error": "output: \(error)"]
            }
        }
        if let end = data.lastIndex(of: UInt8(ascii: "\n")) {
            data = data[...end]
        } else if data.count < limit {
            data = Data()
        }
        return ["ok": true, "text": String(decoding: data, as: UTF8.self), "next": from + data.count,
                "footprint": Int(dine_footprint())]
    }

    /// One event of `DineWindows` with the request's values; its Wait, Close and Quit only log. `report` is a report's
    /// text, `path` one's file. `override` sets the language and the text size (UIContentSizeCategory's raw value) of
    /// the windows after it, or without them the phone's.
    private static func window(_ rest: Substring) -> [String: Any] {
        guard let request = try? JSONSerialization.jsonObject(with: Data(rest.utf8)) as? [String: Any],
              let event = request["event"] as? String
        else {
            return ["error": "usage: window {\"event\": \"failed\", \"app\": …, \"name\": …, \"code\": \"A01\", \"report\": …, \"path\": …, \"front\": …}"]
        }
        let id = request["app"] as? String ?? ""
        let front = request["front"] as? Bool ?? true
        var path = request["path"] as? String
        if let report = request["report"] as? String {
            let file = FileManager.default.temporaryDirectory.appendingPathComponent("window-report.txt")
            do {
                try report.write(to: file, atomically: true, encoding: .utf8)
            } catch {
                return ["error": "window: \(error)"]
            }
            path = file.path
        }
        let codes = (0..<ATL_FAILURE_CODES.rawValue).map { atl_failure_code(rawValue: $0) }
        let code = codes.first { String(cString: atl_failure_id($0)) == request["code"] as? String }
        let language = request["language"] as? String, textSize = request["textSize"] as? String
        let starting = request["starting"] as? Bool ?? false
        let app = DineWindows.App(id: id, name: request["name"] as? String ?? id)
        func answer(_ what: String) -> @MainActor () -> Void {
            { log.notice("control: window \(what, privacy: .public) \(id, privacy: .public)") }
        }
        let wait = answer("wait"), close = answer("close"), quit = answer("quit")
        return onMain { navigator in
            let windows = navigator.windows
            switch event {
            case "failed":
                guard let code else { return ["error": "window: failed needs a code of failure.h"] }
                windows.failed(app, code, report: path, inFront: front)
            case "outside": windows.failedOutsideApps(report: path)
            case "hung": windows.hung(app, starting: starting, inFront: front, wait: wait, close: close)
            case "answered": windows.answered(id)
            case "stuck": windows.vmStuck(quit: quit)
            case "vm-answered": windows.vmAnswered()
            case "override":
                windows.devOverride(language: language, textSize: textSize.map { UIContentSizeCategory(rawValue: $0) })
            default: return ["error": "window: unknown event \"\(event)\""]
            }
            return ["ok": true]
        }
    }

    /// The failure reports ATL wrote there (`atl_failure_report`), the oldest first: their names begin with the time.
    private static func reports() -> [[String: String]] {
        guard let prefix = dinePrefix() else { return [] }
        return ((try? FileManager.default.contentsOfDirectory(at: prefix.appendingPathComponent("reports"),
                                                              includingPropertiesForKeys: nil)) ?? [])
        .sorted { $0.lastPathComponent < $1.lastPathComponent }
        .compactMap { file in
            (try? Data(contentsOf: file)).map { ["name": file.lastPathComponent, "text": String(decoding: $0, as: UTF8.self)] }
        }
    }

    /// A runtime-suite jar in the process's one VM, as the art screen's buttons run one.
    private static func art(_ rest: Substring) -> [String: Any] {
        guard let request = try? JSONSerialization.jsonObject(with: Data(rest.utf8)) as? [String: Any],
              let jar = request["jar"] as? String, let main = request["main"] as? String,
              let tags = request["log_tags"] as? String
        else {
            return ["error": "usage: art {\"jar\": \"dev/x.jar\", \"main\": \"Main\", \"log_tags\": \"*:f\"}"]
        }
        guard let root = Bundle.main.path(forResource: "art", ofType: nil),
              let caches = FileManager.default.urls(for: .cachesDirectory, in: .userDomainMask).first
        else {
            return ["error": "art: the boot jars or the caches dir are missing"]
        }
        let path = Bundle.main.bundleURL.appendingPathComponent(jar).path
        guard FileManager.default.fileExists(atPath: path) else { return ["error": "\(jar) isn't in the bundle"] }
        guard dine_art_run(root, caches.path, path, main, tags) == 0 else {
            return ["error": "\(jar) didn't start: see Dine's art: line"]
        }
        return ["ok": true]
    }

    /// An APK's path in the bundle, as `start` takes it.
    private static func bundled(_ path: String) -> String {
        let root = Bundle.main.bundleURL.path + "/"
        return path.hasPrefix(root) ? String(path.dropFirst(root.count)) : path
    }

    /// A running app's own tile brings it back.
    private static func restore(_ apk: String) -> [String: Any] {
        onMain { navigator in
            guard let app = navigator.devApps.first(where: { bundled($0.apk) == apk }) else { return ["error": "\(apk) doesn't run"] }
            if let front = navigator.devApps.first(where: { $0.front }), front.apk != app.apk {
                return ["error": "\(bundled(front.apk)) is in front: minimize it first"]
            }
            startBundledApk(navigator, apk, activity: nil, title: app.name)
            return ["ok": true]
        }
    }

    /// The apps list's "back to app", once the list shows as a person would see it.
    private static func restore() -> [String: Any] {
        onMain { navigator in navigator.openAppsList() }
        let deadline = Date().addingTimeInterval(5)
        while !onMain({ navigator in navigator.devAppsListShown }) {
            if Date() > deadline { return ["error": "the apps list didn't show within 5 s"] }
            usleep(50_000)
        }
        onMain { navigator in navigator.backToApp() }
        return ["ok": true]
    }

    /// Navigator's state goes back to this thread as it is: a pointer or a reply isn't Sendable.
    private struct Unchecked<T>: @unchecked Sendable {
        let value: T
    }

    /// Dine runs on in the back, for as long as iOS lets a background task.
    @MainActor private static func stayAwake() -> Bool {
        guard awake == .invalid else { return true }
        awake = UIApplication.shared.beginBackgroundTask(withName: "dine control") {
            UIApplication.shared.endBackgroundTask(awake)
            awake = .invalid
        }
        return awake != .invalid
    }

    private static func onMain<T>(_ body: @MainActor (Navigator) -> T) -> T {
        DispatchQueue.main.sync { MainActor.assumeIsolated { Unchecked(value: body(navigator!)) } }.value
    }
}
#endif
