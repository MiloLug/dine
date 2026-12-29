// SPDX-License-Identifier: MIT
import CArtBridge
import OSLog
import SwiftUI
import UIKit

private let log = Logger(subsystem: "dev.dine.Dine", category: "art")

extension UIApplication {
    /// The window with the launcher and the apps: the key one is Dine's own while that shows.
    var appsWindow: UIWindow? {
        connectedScenes.compactMap { $0 as? UIWindowScene }.flatMap(\.windows).first { $0.windowLevel == .normal }
    }
}

/// Dine's windows above the apps, one at a time: an app has stopped, an app isn't responding, Dine isn't
/// responding. `WindowPolicy` decides which event shows one, `WindowQueue` the order.
@MainActor
final class DineWindows {
    struct App {
        let id: String  // the run's: another run of the app has its own windows
        let name: String
    }

    // seconds; as long as an app's start may take
    private static let stuckLimit = 30

    /// Above ATL's toasts and the system's alerts, below the black window that blanks the phone between tests (3000).
    static let level = UIWindow.Level(2500)

    #if DEBUG
    private static let devBuild = true
    #else
    private static let devBuild = false
    #endif

    private typealias Queue = WindowQueue<Notice>
    private var queue = Queue()
    private var shown: Queue.Key?
    private var window: UIWindow?
    // both read ahead: the stuck window makes no call into ATL
    private var texts: Texts
    private var stuck: (title: String, message: String)
    private var stuckTime: (count: StuckCount, timer: Timer)?  // nil: the VM answers

    init() {
        texts = Texts(language: Bundle.main.preferredLocalizations.first ?? "en")
        stuck = (texts.title(ATL_FAILURE_VM_STUCK, app: ""), texts.message(ATL_FAILURE_VM_STUCK))
        // a window that came while there was no scene to show it in
        NotificationCenter.default.addObserver(forName: UIScene.didActivateNotification, object: nil, queue: .main) { [weak self] _ in
            MainActor.assumeIsolated { self?.update() }
        }
    }

    /// `app` ended with `code`. `report`: its file, nil when it wasn't written. `inFront`: it was on the screen.
    func failed(_ app: App, _ code: atl_failure_code, report: String?, inFront: Bool) {
        guard WindowPolicy.shows(.failed(code), inFront: inFront, devBuild: Self.devBuild) else { return }
        queue.add(.failed(app: app.id), crash(code, app: app.name, report: report))
        update()
    }

    /// D02. Each call after the window's Close opens it again; ATL calls once for the like within a minute.
    func failedOutsideApps(report: String?) {
        guard WindowPolicy.shows(.failed(ATL_FAILURE_OUTSIDE_APPS), inFront: false, devBuild: Self.devBuild) else { return }
        queue.add(.failedOutsideApps, crash(ATL_FAILURE_OUTSIDE_APPS, app: "", report: report))
        update()
    }

    /// D03. Each call after the window's Close opens it again.
    func noVM(report: String?) {
        guard WindowPolicy.shows(.failed(ATL_FAILURE_NO_VM), inFront: false, devBuild: Self.devBuild) else { return }
        queue.add(.noVM, crash(ATL_FAILURE_NO_VM, app: "", report: report))
        update()
    }

    /// `app` doesn't answer, `starting`: its start doesn't end.
    func hung(_ app: App, starting: Bool, inFront: Bool, wait: @escaping @MainActor () -> Void, close: @escaping @MainActor () -> Void) {
        guard WindowPolicy.shows(.hung, inFront: inFront, devBuild: Self.devBuild) else { return }
        let code = starting ? ATL_FAILURE_START_HUNG : ATL_FAILURE_HUNG
        queue.add(.hung(app: app.id), Notice(code: texts.id(code), title: texts.title(code, app: app.name),
                                             message: texts.message(code), report: nil, buttons: [
            .init(label: texts.close, action: close),
            .init(label: texts.wait, action: wait),
        ]))
        update()
    }

    /// The app answers again, or is gone: its question goes.
    func answered(_ app: String) {
        queue.remove(.hung(app: app))
        update()
    }

    /// `quit` runs at Quit, or once the window had no answer for a limit. A limit after Wait it opens again.
    func vmStuck(quit: @escaping @MainActor () -> Void) {
        guard WindowPolicy.shows(.vmStuck, inFront: false, devBuild: Self.devBuild) else { return }
        stuckTime?.timer.invalidate()
        let timer = Timer(timeInterval: 1, repeats: true) { [weak self] _ in
            MainActor.assumeIsolated { self?.stuckTick(quit: quit) }
        }
        RunLoop.main.add(timer, forMode: .common)
        var limit = Self.stuckLimit
        #if DEBUG
        if let seconds = getenv("DINE_STUCK_LIMIT") { limit = Int(atoi(seconds)) }
        #endif
        stuckTime = (StuckCount(limit: limit), timer)
        showStuck(quit: quit)
    }

    func vmAnswered() {
        stuckTime?.timer.invalidate()
        stuckTime = nil
        queue.remove(.vmStuck)
        update()
    }

    private func showStuck(quit: @escaping @MainActor () -> Void) {
        queue.add(.vmStuck, Notice(code: texts.stuckID, title: stuck.title, message: stuck.message, report: nil, buttons: [
            .init(label: texts.quit, isDestructive: true) { [weak self] in
                self?.vmAnswered()
                quit()
            },
            .init(label: texts.wait) { [weak self] in self?.stuckTime?.count.restart() },
        ]))
        update()
    }

    private func stuckTick(quit: @escaping @MainActor () -> Void) {
        let counts = UIApplication.shared.applicationState == .active && !Self.isTraced
        switch stuckTime?.count.tick(counts: counts, isOpen: shown == .vmStuck) {
        case .open: showStuck(quit: quit)
        case .quit:
            log.notice("window: D01 unanswered")
            vmAnswered()
            quit()
        case .some(.none), nil: break
        }
    }

    /// A debugger is attached.
    private static var isTraced: Bool {
        var info = kinfo_proc(), size = MemoryLayout<kinfo_proc>.stride
        var name = [CTL_KERN, KERN_PROC, KERN_PROC_PID, getpid()]
        return sysctl(&name, UInt32(name.count), &info, &size, nil, 0) == 0 && info.kp_proc.p_flag & P_TRACED != 0
    }

    /// Another app, or none, is under the window now, or that app changed its bars.
    func appUnderChanged() {
        (window?.rootViewController as? NoticeController)?.updateBars()
    }

    private func crash(_ code: atl_failure_code, app: String, report: String?) -> Notice {
        Notice(code: texts.id(code), title: texts.title(code, app: app), message: texts.message(code),
               report: report.map(Self.read), buttons: [.init(label: texts.close, action: {})])
    }

    /// Read when the failure comes: its file may be one of those that newer reports push out before the window opens.
    private static func read(_ report: String) -> String {
        do {
            return String(decoding: try Data(contentsOf: URL(fileURLWithPath: report)), as: UTF8.self)
        } catch {
            return error.localizedDescription
        }
    }

    private func update() {
        guard queue.open?.key != shown else { return }
        guard let (key, notice) = queue.open else { return hide() }
        guard let window = window ?? makeWindow() else {
            return log.error("window: no scene to show \(notice.code, privacy: .public) in")
        }
        shown = key
        let card = NoticeCard(notice: notice, texts: texts) { [weak self] button in
            guard let self, shown == key else { return }
            answer(key, notice, button)
        } opened: { [weak self] in
            guard let self, shown == key else { return }
            UIAccessibility.post(notification: .screenChanged, argument: nil)
            log.notice("window: open \(notice.code, privacy: .public) \(notice.title, privacy: .public)")
        }
        let root = NoticeController(rootView: card)
        #if DEBUG
        if let devTextSize { root.traitOverrides.preferredContentSizeCategory = devTextSize }
        #endif
        root.view.backgroundColor = .clear
        window.rootViewController = root
        window.makeKeyAndVisible()
    }

    private func answer(_ key: Queue.Key, _ notice: Notice, _ button: Notice.Button) {
        log.notice("window: \(notice.code, privacy: .public) answered \(button.label, privacy: .public)")
        queue.remove(key)
        button.action()
        update()
    }

    private func makeWindow() -> UIWindow? {
        guard let scene = UIApplication.shared.appsWindow?.windowScene else { return nil }
        let window = UIWindow(windowScene: scene)
        window.windowLevel = Self.level
        window.accessibilityViewIsModal = true  // VoiceOver stays out of the app under it
        self.window = window
        return window
    }

    private func hide() {
        shown = nil
        window?.isHidden = true
        window = nil
        log.notice("window: none open")
    }

    #if DEBUG
    // the dev control's (Dev/DevControl.swift)
    private var devTextSize: UIContentSizeCategory?

    /// For the windows made from now on; nil: the phone's.
    func devOverride(language: String?, textSize: UIContentSizeCategory?) {
        texts = Texts(language: language ?? Bundle.main.preferredLocalizations.first ?? "en")
        stuck = (texts.title(ATL_FAILURE_VM_STUCK, app: ""), texts.message(ATL_FAILURE_VM_STUCK))
        devTextSize = textSize
    }

    /// Takes down every window, those that wait too, with no button pressed.
    func devClear() {
        stuckTime?.timer.invalidate()
        stuckTime = nil
        queue = Queue()
        update()
    }

    enum DevQuestion {
        case none, waits, answered
    }

    /// Presses Wait or Close of the app's question; one that waits behind another window has no buttons yet.
    func devAnswer(_ app: String, wait: Bool) -> DevQuestion {
        guard let (key, notice) = queue.entries.first(where: { $0.key == .hung(app: app) }) else { return .none }
        guard shown == key else { return .waits }
        answer(key, notice, notice.buttons[wait ? 1 : 0])
        return .answered
    }

    /// Each window's code, title, message, buttons and report, the open one first.
    var devWindows: [[String: Any]] {
        queue.entries.map { _, notice in
            ["code": notice.code, "title": notice.title, "message": notice.message, "report": notice.report ?? "",
             "buttons": notice.buttons.map(\.label)]
        }
    }
    #endif
}

/// ATL's texts of the failures (failure.h) in one language, English or Spanish.
@MainActor
private struct Texts {
    let language: String
    let close, wait, quit, details, copy, copied, stuckID: String

    init(language: String) {
        func label(_ label: atl_failure_label) -> String { String(cString: atl_failure_label(label, language)) }
        self.language = language
        close = label(ATL_LABEL_CLOSE)
        wait = label(ATL_LABEL_WAIT)
        quit = label(ATL_LABEL_QUIT)
        details = label(ATL_LABEL_DETAILS)
        copy = label(ATL_LABEL_COPY)
        copied = label(ATL_LABEL_COPIED)
        stuckID = String(cString: atl_failure_id(ATL_FAILURE_VM_STUCK))
    }

    func id(_ code: atl_failure_code) -> String { String(cString: atl_failure_id(code)) }

    func message(_ code: atl_failure_code) -> String { String(cString: atl_failure_message(code, language)) }

    func title(_ code: atl_failure_code, app: String) -> String {
        withUnsafeTemporaryAllocation(of: CChar.self, capacity: 512) { title in
            atl_failure_title(code, language, app, title.baseAddress!, title.count)
            return String(cString: title.baseAddress!)
        }
    }
}

/// What one window says, and its buttons.
private struct Notice {
    struct Button {
        let label: String
        var isDestructive = false
        let action: @MainActor () -> Void
    }

    let code: String
    let title: String
    let message: String
    let report: String?  // with Details and Copy
    let buttons: [Button]
}

/// The window's root. The status bar and the home indicator stay as the app under it has them: a change would move its layout.
private final class NoticeController: UIHostingController<NoticeCard> {
    private var under: UIViewController? {
        var top = UIApplication.shared.appsWindow?.rootViewController
        while let presented = top?.presentedViewController, !presented.isBeingDismissed, presented.modalPresentationStyle == .fullScreen {
            top = presented
        }
        return top
    }

    func updateBars() {
        setNeedsStatusBarAppearanceUpdate()
        setNeedsUpdateOfHomeIndicatorAutoHidden()
        setNeedsUpdateOfScreenEdgesDeferringSystemGestures()
    }

    override var preferredStatusBarStyle: UIStatusBarStyle { under?.preferredStatusBarStyle ?? .default }
    override var prefersStatusBarHidden: Bool { under?.prefersStatusBarHidden ?? false }
    override var prefersHomeIndicatorAutoHidden: Bool { under?.prefersHomeIndicatorAutoHidden ?? false }
    override var preferredScreenEdgesDeferringSystemGestures: UIRectEdge { under?.preferredScreenEdgesDeferringSystemGestures ?? [] }
}

private struct FadesIn: ViewModifier {
    @State private var isShown = false

    func body(content: Content) -> some View {
        content.opacity(isShown ? 1 : 0).animation(.default, value: isShown).onAppear { isShown = true }
    }
}

/// Looks as a system alert, which has no room for Details and closes at every button.
private struct NoticeCard: View {
    let notice: Notice
    let texts: Texts
    let answer: @MainActor (Notice.Button) -> Void
    let opened: @MainActor () -> Void

    // a system alert's, measured on iOS 27
    private static let width: CGFloat = 320, corner: CGFloat = 34, inset: CGFloat = 16

    @Environment(\.colorScheme) private var colorScheme
    @Environment(\.dynamicTypeSize) private var textSize
    @State private var isOpen = false
    @State private var takesTouches = false
    @State private var showsDetails = false
    @State private var copied = false

    var body: some View {
        ZStack {
            Color.black.opacity(isOpen ? (colorScheme == .dark ? 0.48 : 0.2) : 0).ignoresSafeArea().accessibilityHidden(true)
            if isOpen { card }
        }
        // a tap meant for the app, or for the window before this one, must not press a button nobody has read
        .allowsHitTesting(takesTouches)
        // the card gets its new size at once: a tap on a button that still moves is lost (:=bug-tracker::DINE-23=:)
        .animation(nil, value: showsDetails)
        .accessibilityElement(children: .contain)
        .accessibilityAddTraits(.isModal)
        .onAppear {
            withAnimation {
                isOpen = true
            } completion: {
                takesTouches = true
                opened()
            }
        }
    }

    private var card: some View {
        VStack(alignment: .leading, spacing: 16) {
            // the buttons keep their room, and below the largest text sizes the report too: the rest scrolls
            ViewThatFits(in: .vertical) {
                upperPart
                ScrollView { upperPart }.scrollIndicatorsFlash(onAppear: true)
            }
            .layoutPriority(1)
            .zIndex(1)  // the buttons' touch margin would take the lower part of the Details row
            if !textSize.isAccessibilitySize { report(scrolls: true) }
            ViewThatFits(in: .horizontal) {
                HStack(spacing: 8) { buttons }
                VStack(spacing: 8) { buttons }
            }
            .fixedSize(horizontal: false, vertical: true)
        }
        .padding(Self.inset)
        .frame(maxWidth: Self.width)
        .background { AlertGlass(corner: Self.corner) }
        .padding(16)
    }

    /// With the report at the largest text sizes: a scroll area of its own would hold two lines of it there.
    private var upperPart: some View {
        VStack(alignment: .leading, spacing: 16) {
            head
            if textSize.isAccessibilitySize { report(scrolls: false) }
        }
    }

    @ViewBuilder private func report(scrolls: Bool) -> some View {
        if let report = notice.report, showsDetails {
            ReportText(label: texts.details, text: report, scrolls: scrolls)
                .clipShape(RoundedRectangle(cornerRadius: Self.corner - Self.inset, style: .continuous))
                .modifier(FadesIn())
        }
    }

    private var head: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(notice.title).font(.headline).accessibilityAddTraits(.isHeader)
            Text(notice.message).font(.subheadline).foregroundStyle(.secondary)
            Text(notice.code).font(.footnote).foregroundStyle(.secondary)
            if notice.report != nil {
                DisclosureGroup(isExpanded: $showsDetails) {} label: {
                    // 44 points to touch, without the room for them
                    Text(texts.details).font(.subheadline).contentShape(Rectangle().inset(by: -13))
                }
                .tint(.primary)
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(.horizontal, 14)
        .padding(.top, 6)
        .padding(.bottom, 4)
    }

    @ViewBuilder private var buttons: some View {
        if let report = notice.report {
            button(copied ? texts.copied : texts.copy) {
                UIPasteboard.general.string = report
                copied = true
                UIAccessibility.post(notification: .announcement, argument: texts.copied)
            }
        }
        ForEach(notice.buttons.indices, id: \.self) { index in
            let button = notice.buttons[index]
            self.button(button.label, isDestructive: button.isDestructive) { answer(button) }
        }
    }

    private func button(_ label: String, isDestructive: Bool = false, action: @escaping @MainActor () -> Void) -> some View {
        Button(action: action) {
            ZStack {  // each as wide as the widest: two stand side by side only when both fit in a half
                ForEach(notice.buttons.map(\.label) + (notice.report == nil ? [] : [texts.copy, texts.copied]), id: \.self) {
                    Text($0).frame(height: 0).hidden()
                }
                Text(label).foregroundStyle(isDestructive ? .red : .primary)
            }
            .fontWeight(.medium)
            .multilineTextAlignment(.center)
            .frame(maxWidth: .infinity, minHeight: 34)
        }
        .buttonStyle(.borderedProminent)
        .buttonBorderShape(.capsule)
        .tint(.primary.opacity(0.15))
    }
}

/// For the background: glass around the content itself blends the buttons' fill and the report's away over a bright app.
private struct AlertGlass: View {
    let corner: CGFloat

    var body: some View {
        let shape = RoundedRectangle(cornerRadius: corner, style: .continuous)
        if #available(iOS 26, *) {
            Color.clear.glassEffect(.regular, in: shape)
        } else {
            shape.fill(.regularMaterial)
        }
    }
}

/// UIKit's: SwiftUI's Text lays out a whole report at once.
private struct ReportText: UIViewRepresentable {
    let label: String
    let text: String
    let scrolls: Bool

    func makeUIView(context: Context) -> UITextView {
        let view = UITextView()
        view.isEditable = false
        view.isScrollEnabled = scrolls
        view.adjustsFontForContentSizeCategory = true
        view.backgroundColor = .systemBackground
        let lines = NSMutableParagraphStyle()  // a stack's line: a narrow tab, and a long name breaks inside it
        lines.tabStops = []
        lines.defaultTabInterval = 12
        lines.lineBreakMode = .byCharWrapping
        view.attributedText = NSAttributedString(string: text, attributes: [
            .font: UIFontMetrics(forTextStyle: .caption1).scaledFont(for: .monospacedSystemFont(ofSize: 12, weight: .regular)),
            .foregroundColor: UIColor.label,
            .paragraphStyle: lines,
        ])
        view.accessibilityLabel = label
        return view
    }

    func updateUIView(_ view: UITextView, context: Context) {}

    /// As high as the text, else what there is, at least a few lines; whole when something around it scrolls.
    func sizeThatFits(_ proposal: ProposedViewSize, uiView: UITextView, context: Context) -> CGSize? {
        guard let width = proposal.width else { return nil }
        let offered = scrolls ? max(proposal.height ?? 0, 120) : .infinity
        if scrolls, text.utf8.count > 10_000 { return CGSize(width: width, height: offered) }  // no screen holds it: not laid out to be measured
        return CGSize(width: width, height: min(uiView.sizeThatFits(CGSize(width: width, height: .greatestFiniteMagnitude)).height, offered))
    }
}
