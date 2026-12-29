// SPDX-License-Identifier: MIT
import CArtBridge
import OSLog
import SwiftUI
import UIKit

private let log = Logger(subsystem: "dev.dine.Dine", category: "art")

/// Back, Home, the app's container and the running apps list (notes/nav-gestures.md) for the apps
/// ATL runs, one container shown at a time. Dine's UI changes first, then ATL hears: Home never
/// waits for Java.
@MainActor
final class Navigator: ObservableObject {
    @Published var path = NavigationPath()

    enum AppState: Equatable {
        case starting, running
        case ending  // none of its code answers any more, its window is gone
        case stopped(code: String, report: String?, status: Int32)  // after a failure; the report file's path
    }

    /// A run of an app in Dine's VM, or one that failed there. While a run ends the app's next one can be there already.
    private struct RunningApp {
        let id: String  // the run's
        let name: String
        let apk: String
        let handle: OpaquePointer  // ATL's (dine_atl_app_new), which nav calls take
        var surface: (view: AppSurfaceView, size: CGSize)  // its window, at its current size
        var state = AppState.starting
        var keepScreenOn = false  // the app asks; it applies while its container shows
        var exclusion = EdgeExclusion()  // its shown activity's
        var safeArea = UIEdgeInsets.zero  // its container's
        var ime: Float = 0  // the keyboard's overlap with its window, while it is in front
        var statusTop: Float = 0  // the status bar's height while its window runs under it
        var insetsSent: [Float] = []
        var wasInFront = false  // when it began to end
        var closed = false  // by the user

        var isLive: Bool { state == .starting || state == .running }
        var isStopped: Bool { if case .stopped = state { true } else { false } }
    }

    /// There is no VM and won't be: no app can run.
    private struct NoVM {
        let report: String?
    }

    private var apps: [RunningApp] = []
    private var runs = 0
    private var current: OpaquePointer?  // the app the container, Back and Home act on; never one that ends or has ended
    private var container: AppContainerController?
    private var appsList: AppsListController?
    private var listReturnsToApp = false
    private var listener = atl_embedded_listener()
    private var vmOpened = false
    private var noVM: NoVM?

    private var currentIndex: Int? { apps.firstIndex { $0.handle == current } }
    private var app: String? { currentIndex.map { apps[$0].name } }
    private var handle: OpaquePointer? { currentIndex.map { apps[$0].handle } }
    private var surface: (view: AppSurfaceView, size: CGSize)? { currentIndex.map { apps[$0].surface } }
    private var keepScreenOn: Bool { currentIndex.map { apps[$0].keepScreenOn } ?? false }
    var exclusion: EdgeExclusion { currentIndex.map { apps[$0].exclusion } ?? EdgeExclusion() }
    private var launcherEdges: EdgeGestureRecognizer?
    private var watchesStyle = false
    let windows = DineWindows()

    #if DEBUG
    // the dev control's (Dev/DevControl.swift)
    var devCurrentApp: OpaquePointer? { handle }
    var devApps: [(id: String, apk: String, name: String, handle: OpaquePointer, front: Bool)] {
        apps.filter { $0.isLive && !atl_app_has_ended($0.handle) }.map { ($0.id, $0.apk, $0.name, $0.handle, $0.handle == current && container != nil) }
    }
    /// Those whose end has begun and isn't over.
    var devEnding: [String] { apps.filter { $0.state == .ending || $0.isLive && atl_app_has_ended($0.handle) }.map(\.apk) }
    /// Those that failed: the list's stopped entries.
    var devStopped: [(apk: String, name: String, code: String)] {
        apps.compactMap { if case .stopped(let code, _, _) = $0.state { ($0.apk, $0.name, code) } else { nil } }
    }
    var devAppsListShown: Bool {
        appsList.map { $0.viewIfLoaded?.window != nil && $0.transitionCoordinator == nil } ?? false
    }
    /// UIKit drops touches and keys while a present or dismiss runs, and a container's present can
    /// wait for another transition to end.
    var devSettled: Bool {
        func moving(_ controller: UIViewController) -> Bool {
            controller.transitionCoordinator != nil || controller.children.contains(where: moving)
                || controller.presentedViewController.map(moving) == true
        }
        if let root = rootController, moving(root) { return false }
        return container.map { $0.viewIfLoaded?.window != nil } ?? true
    }

    /// The way back to the launcher with no app: each run ends as the user's close does it.
    func devCloseAll() {
        for app in apps where app.isLive { close(app.handle) }
        if let list = appsList {
            appsList = nil
            list.dismiss(animated: true)
        }
        if !path.isEmpty { dismissToRoot("reset") }
    }

    func devForgetStopped() {
        apps.removeAll { $0.isStopped }
    }

    /// Whether a container keeps the launcher off the screen, that of an app which has ended included.
    var devCovered: Bool { rootController?.view.window == nil }
    #endif

    init() {
        // the navigator lives as long as the app (DineMain's state object)
        listener.context = Unmanaged.passUnretained(self).toOpaque()
        listener.task_moved = { context, app, front, byHost in
            Navigator.hear(context, app) { $0.taskMoved($1, front: front, byHost: byHost) }
        }
        listener.started = { context, app in Navigator.hear(context, app) { $0.started($1) } }
        listener.ending = { context, app in Navigator.hear(context, app) { $0.ending($1) } }
        listener.failed = { context, app, failure, report in
            let code = failure!.pointee.code, path = report.map { String(cString: $0) }
            Navigator.hear(context, app) { $0.failed($1, code, report: path) }
        }
        listener.ended = { context, app, failure, report, status in
            let code = failure.map { String(cString: atl_failure_id($0.pointee.code)) }, path = report.map { String(cString: $0) }
            Navigator.hear(context, app) { $0.ended($1, status: status, code: code, report: path) }
        }
        listener.hung = { context, app, starting in Navigator.hear(context, app) { $0.hung($1, starting: starting) } }
        listener.answered = { context, app in Navigator.hear(context, app) { $0.answered($1) } }
        listener.vm_stuck = { context in Navigator.hear(context) { navigator, _ in navigator.windows.vmStuck(quit: Navigator.quit) } }
        listener.vm_answered = { context in Navigator.hear(context) { navigator, _ in navigator.windows.vmAnswered() } }
        listener.exclusion_changed = { context, app, exclusion in
            let spans = EdgeExclusion(exclusion!.pointee)
            Navigator.hear(context, app) { navigator, app in
                navigator.update(app) { $0.exclusion = spans }
                log.notice("nav: exclusion left \(spans.left.count) right \(spans.right.count)")
            }
        }
        listener.keep_screen_on = { context, app, on in
            Navigator.hear(context, app) { navigator, app in
                navigator.update(app) { $0.keepScreenOn = on }
                navigator.updateIdleTimer()
                log.notice("nav: keep screen on \(on)")
            }
        }
        NotificationCenter.default.addObserver(forName: UIScene.didActivateNotification, object: nil, queue: .main) { [weak self] _ in
            #if DEBUG
            guard DevControl.opensVM else { return }
            #endif
            // after the turn that lays the window out
            DispatchQueue.main.async { MainActor.assumeIsolated { self?.openVM() } }
        }
        // nobody can answer a hung app's question there
        for (name, onScreen) in [(UIApplication.didEnterBackgroundNotification, false), (UIApplication.willEnterForegroundNotification, true)] {
            NotificationCenter.default.addObserver(forName: name, object: nil, queue: .main) { [weak self] _ in
                MainActor.assumeIsolated {
                    guard let self, let handle = self.handle, self.container != nil else { return }
                    atl_app_on_screen(handle, onScreen)
                }
            }
        }
    }

    /// A callback of ATL's listener, on whatever thread, goes on here. What its pointers point to is valid only during it, but
    /// for `app`, which ATL never frees.
    private nonisolated static func hear(_ context: UnsafeMutableRawPointer?, _ app: OpaquePointer? = nil,
                                         _ event: @escaping @MainActor @Sendable (Navigator, OpaquePointer?) -> Void) {
        let navigator = Unmanaged<Navigator>.fromOpaque(context!).takeUnretainedValue()
        nonisolated(unsafe) let app = app
        DispatchQueue.main.async { MainActor.assumeIsolated { event(navigator, app) } }
    }

    /// Makes the process's one VM, once, so that no app waits for all of it.
    private func openVM() {
        guard !vmOpened, let window = UIApplication.shared.appsWindow else { return }
        vmOpened = true
        #if DEBUG
        DevControl.vmOpens()
        #endif
        var vm = atl_embedded_vm_listener()
        vm.context = listener.context
        vm.failed_outside = { context, report in
            let path = report.map { String(cString: $0) }
            Navigator.hear(context) { navigator, _ in navigator.windows.failedOutsideApps(report: path) }
        }
        vm.no_vm = { context, report in
            let path = report.map { String(cString: $0) }
            Navigator.hear(context) { navigator, _ in
                navigator.noVM = NoVM(report: path)
                navigator.windows.noVM(report: path)
            }
        }
        // `art/` holds the runtime boot jars, `atl/` ATL's jars (xtool.yml)
        let caches = FileManager.default.urls(for: .cachesDirectory, in: .userDomainMask).first
        var screen = Self.appWindow(in: window).atl
        log.notice("nav: the VM's screen \(screen.width)x\(screen.height)")
        dine_atl_open(Bundle.main.path(forResource: "art", ofType: nil), Bundle.main.path(forResource: "atl", ofType: nil),
                      dinePrefix()?.path, caches?.path, &screen, &vm)
    }

    /// The window an app gets in Dine's `window` as it is now: its size in pt, and ATL's values without a view.
    private static func appWindow(in window: UIWindow) -> (size: CGSize, atl: dine_atl_window) {
        // below the status bar to the screen's bottom: the app gets the home indicator as insets
        let safeArea = window.safeAreaLayoutGuide.layoutFrame
        let scale = window.traitCollection.displayScale
        let size = whole(CGSize(width: safeArea.width, height: window.bounds.maxY - safeArea.minY), scale: scale)
        return (size, dine_atl_window(view: nil, width: Int32(size.width * scale), height: Int32(size.height * scale),
                                      density_dpi: Int32((160 * scale).rounded()), night: night(window.traitCollection)))
    }

    /// `start` runs ATL with the app's window; on success the app's container comes up. An `apk`
    /// that runs already comes to the front instead; one that is still ending starts once it has ended.
    func run(_ app: String, apk: String, start: (UnsafePointer<dine_atl_window>, OpaquePointer) -> Int32) {
        openVM()
        if let noVM {
            return windows.noVM(report: noVM.report)
        }
        // asked of ATL too: an end is heard of only on a later turn
        if let running = apps.first(where: { $0.apk == apk && $0.isLive && !atl_app_has_ended($0.handle) }) {
            current = running.handle
            log.notice("nav: \(app, privacy: .public) runs already: front")
            front()
            return
        }
        // not the launcher view's window: it has none while a container covers it
        guard let appsWindow = UIApplication.shared.appsWindow else {
            return log.error("atl: no window to size the app's window from")
        }
        let view = AppSurfaceView()
        var (size, window) = Self.appWindow(in: appsWindow)
        window.view = Unmanaged.passUnretained(view).toOpaque()
        if !watchesStyle {
            // on the window: the launcher's view leaves it under a full-screen container
            watchesStyle = true
            appsWindow.registerForTraitChanges([UITraitUserInterfaceStyle.self]) { [weak self] (window: UIWindow, _: UITraitCollection) in
                self?.styleChanged(window.traitCollection)
            }
        }
        let handle = dine_atl_app_new(&listener)!
        log.notice("nav: app window \(window.width)x\(window.height)")
        let previous = current
        runs += 1
        apps.append(RunningApp(id: String(runs), name: app, apk: apk, handle: handle, surface: (view, size)))
        current = handle
        sendInsets(safeArea: appsWindow.safeAreaInsets)
        let started = withUnsafePointer(to: window) { start($0, handle) }
        guard started == 0 else {
            apps.removeAll { $0.handle == handle }
            current = previous
            return
        }
        apps.removeAll { $0.apk == apk && $0.isStopped }
        dismissContainer("exit")  // of a run whose end is still to be heard of
        showContainer()
    }

    func back() {
        guard let handle else { return }
        _ = atl_nav_back(handle)
    }

    func home() {
        guard container != nil else { return }
        dismissToRoot("home")
        if let handle {
            atl_nav_home(handle)
        }
    }

    /// The user closes the app: whatever ends it then, no window tells of it and no entry stays.
    func close(_ app: OpaquePointer) {
        update(app) { $0.closed = true }
        atl_app_close(app)
    }

    /// From the app it moves the app to the back; dismissing the list brings it back.
    func openAppsList() {
        guard appsList == nil else { return }
        listReturnsToApp = container != nil
        if listReturnsToApp, let handle {
            atl_nav_home(handle)
        }
        let list = AppsListController(navigator: self, appRuns: app != nil)
        appsList = list
        dismissContainer("list") { [self] in
            afterTransitions { [self] in
                guard appsList === list else { return }
                rootController?.present(list, animated: true)
                log.notice("nav: apps list shown")
            }
        }
    }

    func perform(_ action: NavAction) {
        switch action {
        case .back: back()
        case .home: home()
        case .appsList: openAppsList()
        case .none: break
        }
    }

    /// The running apps list from the launcher's hosting view, by edge swipe or "Recent apps", only
    /// while nothing is pushed or presented: pushed screens keep iOS's own left-edge pop.
    func attachLauncher() {
        let navigator = self
        guard launcherEdges == nil, let view = rootController?.view else { return }
        launcherEdges = EdgeGestureRecognizer(on: view, allows: { action in
            action == .appsList && navigator.path.isEmpty && navigator.container == nil && navigator.appsList == nil
        }, perform: { navigator.perform($0) })
        view.accessibilityCustomActions = [
            UIAccessibilityCustomAction(name: "Recent apps") { _ in
                MainActor.assumeIsolated {
                    guard navigator.path.isEmpty, navigator.container == nil, navigator.appsList == nil else { return false }
                    navigator.openAppsList()
                    return true
                }
            },
        ]
    }

    func backToApp() {
        guard let list = appsList else { return }
        appsList = nil
        list.dismiss(animated: true) { [self] in front() }
    }

    func appsListSwipedAway() {
        appsList = nil
        if listReturnsToApp {
            front()
        }
    }

    /// How long a start shows nothing, in seconds: usual ones take less, and a spinner would only flash.
    private static let startUnseen = 0.5

    private var rootController: UIViewController? {
        UIApplication.shared.appsWindow?.rootViewController
    }

    private func front() {
        guard app != nil, let handle else { return }
        atl_nav_front(handle)
        showContainer()
    }

    /// UIKit drops a present or dismiss asked for while another one animates.
    private func afterTransitions(_ body: @escaping () -> Void) {
        var controller = rootController
        while let current = controller {
            if let coordinator = current.transitionCoordinator {
                coordinator.animate(alongsideTransition: nil) { [self] _ in afterTransitions(body) }
                return
            }
            controller = current.presentedViewController
        }
        body()
    }

    private func showContainer() {
        guard let app, let surface, container == nil else { return }
        let controller = AppContainerController(surface: surface.view, size: surface.size, navigator: self)
        controller.title = app
        container = controller
        if currentIndex.map({ apps[$0].state }) == .starting {
            DispatchQueue.main.asyncAfter(deadline: .now() + Self.startUnseen) { [weak controller] in
                guard let controller, self.container === controller, self.currentIndex.map({ self.apps[$0].state }) == .starting else { return }
                controller.showsStart = true
            }
        }
        updateIdleTimer()
        log.notice("nav: container shown \(app, privacy: .public)")
        afterTransitions { [self] in
            guard container === controller else { return } // dismissed before it could show
            rootController?.present(controller, animated: true)
            windows.appUnderChanged()
        }
    }

    private func dismissContainer(_ reason: String, then: (() -> Void)? = nil) {
        guard let controller = container else {
            then?()
            return
        }
        container = nil
        keyboardChanged(overlap: 0) // the keyboard stays with the app in front
        updateIdleTimer()
        afterTransitions {
            // once it is off the screen: until then it takes an escape meant for what is under it
            let gone = {
                log.notice("nav: container dismissed \(reason, privacy: .public)")
                self.windows.appUnderChanged()
                then?()
            }
            // also takes down an alert ATL presented on it
            guard let presenter = controller.presentingViewController else {
                gone()
                return
            }
            presenter.dismiss(animated: true, completion: gone)
        }
    }

    /// The pop follows the dismissal: UIKit drops a navigation change made while one runs (an alert
    /// over the container), and the path would claim a root that doesn't show.
    private func dismissToRoot(_ reason: String) {
        dismissContainer(reason) { [self] in
            afterTransitions { [self] in
                var unanimated = Transaction()
                unanimated.disablesAnimations = true
                withTransaction(unanimated) { path = NavigationPath() }
                log.notice("nav: launcher root")
            }
        }
    }

    /// A window size in pt that is whole px, as ATL's window is.
    static func whole(_ size: CGSize, scale: CGFloat) -> CGSize {
        CGSize(width: (size.width * scale).rounded(.down) / scale, height: (size.height * scale).rounded(.down) / scale)
    }

    private static func night(_ traits: UITraitCollection) -> Int32 {
        switch traits.userInterfaceStyle {
        case .dark: 0x20  // Configuration.UI_MODE_NIGHT_YES
        case .light: 0x10
        default: 0
        }
    }

    // every running app, also those in the back
    private func styleChanged(_ traits: UITraitCollection) {
        let night = Self.night(traits)
        for app in apps {
            atl_nav_set_night(app.handle, night)
        }
        log.notice("nav: night \(night)")
    }

    private func update(_ app: OpaquePointer?, _ change: (inout RunningApp) -> Void) {
        guard let i = apps.firstIndex(where: { $0.handle == app }) else { return }
        change(&apps[i])
    }

    private func taskMoved(_ app: OpaquePointer?, front: Bool, byHost: Bool) {
        // Dine's own moves updated the UI already: a late echo must not undo what the user did since
        guard app == current, !byHost, !front else { return }
        dismissToRoot("back")
    }

    private func started(_ app: OpaquePointer?) {
        update(app) { if $0.state == .starting { $0.state = .running } }
        if app == current {
            container?.showsStart = false
        }
    }

    private func ending(_ app: OpaquePointer?) {
        guard let index = apps.firstIndex(where: { $0.handle == app }) else { return }
        log.notice("nav: app ending \(self.apps[index].name, privacy: .public)")
        apps[index].state = .ending
        apps[index].wasInFront = app == current && container != nil
        windows.answered(apps[index].id)
        guard app == current else { return }
        current = nil
        dismissContainer("exit")
    }

    private func failed(_ app: OpaquePointer?, _ code: atl_failure_code, report: String?) {
        guard let failed = apps.first(where: { $0.handle == app }), !failed.closed else { return }
        windows.failed(.init(id: failed.id, name: failed.name), code, report: report, inFront: failed.wasInFront)
    }

    private func hung(_ app: OpaquePointer?, starting: Bool) {
        guard let app, let hung = apps.first(where: { $0.handle == app }), hung.isLive else { return }
        windows.hung(.init(id: hung.id, name: hung.name), starting: starting, inFront: app == current && container != nil,
                     wait: { atl_app_wait(app) }, close: { [self] in close(app) })
    }

    private func answered(_ app: OpaquePointer?) {
        guard let app = apps.first(where: { $0.handle == app }) else { return }
        windows.answered(app.id)
    }

    /// Not `exit`: the VM's threads still run, and its static objects would be destroyed under them.
    private static func quit() {
        log.notice("nav: Dine quits: the VM is stuck")
        _exit(0)
    }

    /// After `ending`. An app that failed stays in the list as stopped, unless the user closed it or started it again.
    private func ended(_ app: OpaquePointer?, status: Int32, code: String?, report: String?) {
        guard let index = apps.firstIndex(where: { $0.handle == app }) else { return }
        log.notice("nav: app ended \(self.apps[index].name, privacy: .public) \(status)")
        let apk = apps[index].apk
        if let code, !apps[index].closed, !apps[(index + 1)...].contains(where: { $0.apk == apk }) {
            apps[index].state = .stopped(code: code, report: report, status: status)
        } else {
            apps.remove(at: index)
        }
    }

    private func updateIdleTimer() {
        UIApplication.shared.isIdleTimerDisabled = keepScreenOn && container != nil
    }

    /// The keyboard's overlap with the shown app's window, pt.
    func keyboardChanged(overlap: CGFloat) {
        guard let index = currentIndex else { return }
        apps[index].ime = Float(overlap)
        sendInsets(index)
    }

    func sendInsets(safeArea: UIEdgeInsets) {
        guard let index = currentIndex else { return }
        apps[index].safeArea = safeArea
        sendInsets(index)
    }

    /// The app's window moved under the status bar or back: its size first, then its insets, so
    /// its next layout has both.
    func windowChanged(_ surface: AppSurfaceView, size: CGSize, statusTop: CGFloat) {
        guard let index = apps.firstIndex(where: { $0.surface.view === surface }) else { return }
        if apps[index].surface.size != size {
            apps[index].surface.size = size
            atl_nav_set_window_size(apps[index].handle, Float(size.width), Float(size.height))
            log.notice("nav: window size \(Int(size.width.rounded()))x\(Int(size.height.rounded()))")
        }
        apps[index].statusTop = Float(statusTop)
        sendInsets(index)
    }

    /// notes/nav-gestures.md, pt as dp; at its top only the status bar while the window runs under it
    private func sendInsets(_ index: Int) {
        let handle = apps[index].handle
        let safeArea = apps[index].safeArea, ime = apps[index].ime, statusTop = apps[index].statusTop
        let settings = NavigationSettings.current
        func strip(_ edge: String, _ width: CGFloat) -> Float {
            let bound = ["inward", "down"].contains { (settings.bindings["\(edge).\($0)"] ?? .none) != .none }
            return bound ? Float(width) : 0
        }
        let left = strip("left", settings.stripWidth.left), right = strip("right", settings.stripWidth.right)
        let bottom = Float(safeArea.bottom)
        guard apps[index].insetsSent != [left, right, bottom, ime, statusTop] else { return }
        apps[index].insetsSent = [left, right, bottom, ime, statusTop]
        var insets = atl_window_insets()
        insets.system_gestures = atl_edges(left: left, top: 0, right: right, bottom: bottom)
        insets.mandatory_gestures = atl_edges(left: 0, top: 0, right: 0, bottom: bottom)
        insets.navigation_bars = atl_edges(left: 0, top: 0, right: 0, bottom: bottom)
        insets.status_bars = atl_edges(left: 0, top: statusTop, right: 0, bottom: 0)
        insets.ime = atl_edges(left: 0, top: 0, right: 0, bottom: ime)
        atl_nav_set_insets(handle, &insets)
    }
}

/// ATL's window, with the frame its shown activity asks for (ATLSurface): the status bar's color
/// (nil: Dine's own), whether it is light, the status bar hidden, the window under it, the home
/// indicator hidden, and immersive edges.
final class AppSurfaceView: UIView, ATLSurface {
    private(set) var frameColor: UIColor?
    private(set) var lightFrame = false
    private(set) var fullscreen = false
    private(set) var coverTop = false
    private(set) var hideNavigation = false
    private(set) var immersive = false
    private(set) var dim: CGFloat = 0
    var frameChanged: (@MainActor () -> Void)?
    // the view holds them through every container that shows it
    private lazy var windowWidth = widthAnchor.constraint(equalToConstant: 0)
    private lazy var windowHeight = heightAnchor.constraint(equalToConstant: 0)

    func setWindowSize(_ size: CGSize) {
        windowWidth.constant = size.width
        windowHeight.constant = size.height
        NSLayoutConstraint.activate([windowWidth, windowHeight])
    }

    #if DEBUG
    private var laidOut = CGSize.zero

    // the phone checks fail on it: UIKit logs nothing for two required sizes that conflict
    override func layoutSubviews() {
        super.layoutSubviews()
        guard bounds.size != laidOut else { return }
        laidOut = bounds.size
        let sizes = constraints.filter { $0.isActive && $0.firstItem === self && $0.secondItem == nil }.count
        log.notice("nav: surface \(Int(self.laidOut.width.rounded()))x\(Int(self.laidOut.height.rounded())) size constraints \(sizes)")
    }
    #endif

    func atlFrameChanged(_ color: UIColor?, light: Bool, fullscreen: Bool, coverTop: Bool, hideNavigation: Bool, immersive: Bool) {
        frameColor = color
        lightFrame = light
        self.fullscreen = fullscreen
        self.coverTop = coverTop
        self.hideNavigation = hideNavigation
        self.immersive = immersive
        frameChanged?()
    }

    func atlDimChanged(_ amount: CGFloat) {
        dim = amount
        frameChanged?()
    }
}

/// The Android app's screen, presented over the launcher: ATL's window at the top left of the
/// safe area, or at the screen's top while it runs under the status bar, and its frame color
/// behind the status bar.
final class AppContainerController: UIViewController {
    private let surface: AppSurfaceView
    private let statusBar = UIView()
    private let statusDim: UIView = { // a dialog's dim over the status bar
        let dim = UIView()
        dim.alpha = 0
        return dim
    }()
    private let size: CGSize
    private unowned let navigator: Navigator
    private var edges: EdgeGestureRecognizer?
    private var surfaceTop: NSLayoutConstraint?
    private var coversTop = false
    private lazy var spinner = UIActivityIndicatorView(style: .large)

    /// A spinner over the app's window, which is empty while the app starts.
    var showsStart = false {
        didSet {
            if showsStart != oldValue, isViewLoaded { updateSpinner() }
        }
    }

    private func updateSpinner() {
        guard showsStart else { return spinner.removeFromSuperview() }
        spinner.isUserInteractionEnabled = false
        spinner.accessibilityLabel = "Starting \(title ?? "")"
        spinner.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(spinner)
        NSLayoutConstraint.activate([
            spinner.centerXAnchor.constraint(equalTo: surface.centerXAnchor),
            spinner.centerYAnchor.constraint(equalTo: surface.centerYAnchor),
        ])
        spinner.startAnimating()
        log.notice("nav: spinner shown \(self.title ?? "", privacy: .public)")
    }

    init(surface: AppSurfaceView, size: CGSize, navigator: Navigator) {
        self.surface = surface
        self.size = size
        self.navigator = navigator
        super.init(nibName: nil, bundle: nil)
        modalPresentationStyle = .fullScreen
    }

    required init?(coder: NSCoder) {
        fatalError("not from a storyboard")
    }

    override func loadView() {
        let navigator = navigator
        view = EscapeView { navigator.back() }
    }

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = .systemBackground
        surface.frameChanged = { [weak self] in self?.matchFrame() }
        matchFrame()
        surface.translatesAutoresizingMaskIntoConstraints = false
        statusBar.translatesAutoresizingMaskIntoConstraints = false
        statusDim.translatesAutoresizingMaskIntoConstraints = false
        statusDim.backgroundColor = .black
        statusDim.isUserInteractionEnabled = false
        view.insertSubview(surface, at: 0)
        view.insertSubview(statusDim, at: 0)
        view.insertSubview(statusBar, at: 0)
        NSLayoutConstraint.activate([
            statusBar.topAnchor.constraint(equalTo: view.topAnchor),
            statusBar.leadingAnchor.constraint(equalTo: view.leadingAnchor),
            statusBar.trailingAnchor.constraint(equalTo: view.trailingAnchor),
            statusBar.bottomAnchor.constraint(equalTo: view.safeAreaLayoutGuide.topAnchor),
            statusDim.topAnchor.constraint(equalTo: statusBar.topAnchor),
            statusDim.leadingAnchor.constraint(equalTo: statusBar.leadingAnchor),
            statusDim.trailingAnchor.constraint(equalTo: statusBar.trailingAnchor),
            statusDim.bottomAnchor.constraint(equalTo: statusBar.bottomAnchor),
            surface.leadingAnchor.constraint(equalTo: view.safeAreaLayoutGuide.leadingAnchor),
        ])
        surface.setWindowSize(size)
        coversTop = surface.coverTop
        pinSurfaceTop()
        if showsStart { updateSpinner() }
        let navigator = navigator, surface = surface
        edges = EdgeGestureRecognizer(on: view, allows: { _ in true }, perform: { navigator.perform($0) },
                                      exclusion: { navigator.exclusion }, windowTop: { surface.frame.minY })
        for name in [UIResponder.keyboardWillChangeFrameNotification, UIResponder.keyboardWillHideNotification] {
            NotificationCenter.default.addObserver(self, selector: #selector(keyboardWillChange(_:)), name: name, object: nil)
        }
        // edge swipes don't work under VoiceOver, and `dbg ui action` drives the UI through these
        view.accessibilityCustomActions = [
            UIAccessibilityCustomAction(name: "Back") { _ in MainActor.assumeIsolated { navigator.back() }; return true },
            UIAccessibilityCustomAction(name: "Home") { _ in MainActor.assumeIsolated { navigator.home() }; return true },
            UIAccessibilityCustomAction(name: "Recent apps") { _ in
                MainActor.assumeIsolated { navigator.openAppsList() }
                return true
            },
        ]
    }

    override var preferredStatusBarStyle: UIStatusBarStyle {
        guard surface.frameColor != nil || surface.coverTop else { return .default }
        return surface.lightFrame ? .darkContent : .lightContent
    }

    override func viewSafeAreaInsetsDidChange() {
        super.viewSafeAreaInsetsDidChange()
        // a dismissed container leaving the window reports zero insets
        if view.window != nil {
            navigator.sendInsets(safeArea: view.safeAreaInsets)
            resizeWindow()
        }
    }

    // immersive: the bottom deferral alone hides the indicator; hiding it too lets the first swipe through (iOS 27)
    override var prefersHomeIndicatorAutoHidden: Bool { surface.hideNavigation && !surface.immersive }

    // immersive: a first swipe at a hidden bar's edge only reveals the system's own
    override var preferredScreenEdgesDeferringSystemGestures: UIRectEdge {
        guard surface.immersive else { return [] }
        var edges: UIRectEdge = []
        if surface.hideNavigation { edges.insert(.bottom) }
        if surface.fullscreen { edges.insert(.top) }
        return edges
    }

    private func pinSurfaceTop() {
        surfaceTop?.isActive = false
        surfaceTop = surface.topAnchor.constraint(equalTo: coversTop ? view.topAnchor : view.safeAreaLayoutGuide.topAnchor)
        surfaceTop?.isActive = true
    }

    // the window's safe area, as run() sizes it: the view's is 0 during the present animation
    private func resizeWindow() {
        guard let window = view.window else { return }
        let safeArea = window.safeAreaInsets
        let top = coversTop ? 0 : safeArea.top
        let size = Navigator.whole(CGSize(width: window.bounds.width - safeArea.left - safeArea.right, height: window.bounds.height - top),
                                   scale: window.traitCollection.displayScale)
        surface.setWindowSize(size)
        navigator.windowChanged(surface, size: size, statusTop: coversTop ? safeArea.top : 0)
    }

    // the end frame's overlap with the app's window: its IME inset
    @objc private func keyboardWillChange(_ note: Notification) {
        guard let screen = view.window?.screen, let end = note.userInfo?[UIResponder.keyboardFrameEndUserInfoKey] as? CGRect else { return }
        let keyboard = surface.convert(end, from: screen.coordinateSpace)
        let overlap = note.name == UIResponder.keyboardWillHideNotification ? 0 : surface.bounds.maxY - keyboard.minY
        navigator.keyboardChanged(overlap: min(max(overlap, 0), surface.bounds.height))
    }

    // fullscreen: Android's default cutout mode keeps the window below the notch, the strip black
    override var prefersStatusBarHidden: Bool { surface.fullscreen }

    private func matchFrame() {
        if coversTop != surface.coverTop, surfaceTop != nil {
            coversTop = surface.coverTop
            pinSurfaceTop()
            resizeWindow()
        }
        setNeedsUpdateOfHomeIndicatorAutoHidden()
        setNeedsUpdateOfScreenEdgesDeferringSystemGestures()
        statusBar.backgroundColor = surface.fullscreen ? .black : surface.frameColor
        if statusDim.alpha != surface.dim {
            statusDim.alpha = surface.dim
            log.notice("nav: status dim \(Double(self.surface.dim), format: .fixed(precision: 2), privacy: .public)")
        }
        setNeedsStatusBarAppearanceUpdate()
        navigator.windows.appUnderChanged()
        log.notice("nav: frame fullscreen \(self.surface.fullscreen) cover \(self.surface.coverTop) hide navigation \(self.surface.hideNavigation) immersive \(self.surface.immersive)")
    }
}

/// Accessibility escape (VoiceOver's scrub, `dbg ui back`) on a view: escape searches up through
/// accessibility containers, which skip view controllers.
final class EscapeView: UIView {
    private let escape: () -> Void

    init(escape: @escaping () -> Void) {
        self.escape = escape
        super.init(frame: .zero)
    }

    required init?(coder: NSCoder) {
        fatalError("not from a storyboard")
    }

    override func accessibilityPerformEscape() -> Bool {
        escape()
        return true
    }
}

/// The running apps list: a placeholder until :=atl-port::M8a=: builds it.
final class AppsListController: UIViewController, UIAdaptivePresentationControllerDelegate {
    private unowned let navigator: Navigator
    private let appRuns: Bool

    init(navigator: Navigator, appRuns: Bool) {
        self.navigator = navigator
        self.appRuns = appRuns
        super.init(nibName: nil, bundle: nil)
        modalPresentationStyle = .pageSheet
    }

    required init?(coder: NSCoder) {
        fatalError("not from a storyboard")
    }

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = .systemOrange
        presentationController?.delegate = self

        let label = UILabel()
        label.text = "Running apps\nunder construction"
        label.numberOfLines = 0
        label.textAlignment = .center
        label.font = .preferredFont(forTextStyle: .title2)

        let button = UIButton(configuration: .filled(), primaryAction: UIAction(title: "back to app") { [unowned self] _ in
            navigator.backToApp()
        })
        button.isEnabled = appRuns

        let stack = UIStackView(arrangedSubviews: [label, button])
        stack.axis = .vertical
        stack.spacing = 24
        stack.alignment = .center
        stack.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(stack)
        NSLayoutConstraint.activate([
            stack.centerXAnchor.constraint(equalTo: view.centerXAnchor),
            stack.centerYAnchor.constraint(equalTo: view.centerYAnchor),
        ])
    }

    func presentationControllerDidDismiss(_ presentationController: UIPresentationController) {
        navigator.appsListSwipedAway()
    }
}

extension EdgeExclusion {
    init(_ exclusion: atl_gesture_exclusion) {
        var exclusion = exclusion
        func spans<T>(_ tuple: inout T, _ count: Int32) -> [ClosedRange<CGFloat>] {
            withUnsafeBytes(of: &tuple) { bytes in
                bytes.bindMemory(to: atl_span.self).prefix(Int(count)).map { CGFloat($0.top)...CGFloat($0.bottom) }
            }
        }
        left = spans(&exclusion.left, exclusion.left_count)
        right = spans(&exclusion.right, exclusion.right_count)
    }
}
