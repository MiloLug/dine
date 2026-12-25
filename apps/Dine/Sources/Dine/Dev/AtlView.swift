// SPDX-License-Identifier: MIT
#if DEBUG
import SwiftUI

/// Runs a bundled APK through ATL in the app container, a second one beside the first in ATL's VM;
/// the apps' output goes to the log (category `output`). ATL creates the process's only VM, so it runs
/// before any art screen run.
struct AtlView: View {
    @EnvironmentObject private var navigator: Navigator

    // dense: the UI agent's walk reaches only the tiles on the screen, and the smoke taps nav and looper (:=general-todo::TOOL-15=:)
    private let columns = Array(repeating: GridItem(.flexible()), count: 5)

    var body: some View {
        ScrollView {
            LazyVGrid(columns: columns, spacing: 8) {
                tile("demo_app", activity: "com/example/demo_application/MainActivity")
                tile("looper", activity: "dev/dine/looper/MainActivity")
                tile("dialog", activity: "dev/dine/dialog/MainActivity")
                tile("dialog", activity: "dev/dine/dialog/KeepActivity", title: "dialog keep")
                tile("dialog", activity: "dev/dine/dialog/ContentActivity", title: "dialog content")
                tile("dialog", activity: "dev/dine/dialog/StackActivity", title: "dialog stack")
                tile("dialog", activity: "dev/dine/dialog/ViewActivity", title: "dialog view")
                tile("dialog", activity: "dev/dine/dialog/ChoiceActivity", title: "dialog choice")
                tile("dialog", activity: "dev/dine/dialog/ProgressActivity", title: "dialog progress")
                tile("dialog", activity: "dev/dine/dialog/AlertsActivity", title: "dialog alerts")
                tile("dialog", activity: "dev/dine/dialog/LateActivity", title: "dialog late")
                tile("dialog", activity: "dev/dine/dialog/ModalActivity", title: "dialog modal")
                tile("nav", activity: "dev/dine/nav/MainActivity")
                tile("nav", activity: "dev/dine/nav/ImmersiveActivity", title: "nav immersive")
                tile("views", activity: "dev/dine/views/MainActivity")
                tile("widgets", activity: "dev/dine/widgets/MainActivity")
                tile("widgets", activity: "dev/dine/widgets/ControlsActivity", title: "controls")
                tile("widgets", activity: "dev/dine/widgets/TextActivity", title: "text")
                tile("widgets", activity: "dev/dine/widgets/DrawStayActivity", title: "draw")
                tile("widgets", activity: "dev/dine/widgets/ListsActivity", title: "lists")
                tile("widgets", activity: "dev/dine/widgets/FramesActivity", title: "frames")
                tile("widgets", activity: "dev/dine/widgets/PassesActivity", title: "passes")
                tile("windows", activity: "dev/dine/windows/StateActivity", title: "windows state")
                tile("windows", activity: "dev/dine/windows/PopupActivity", title: "windows popup")
                tile("windows", activity: "dev/dine/windows/ResizeActivity", title: "keyboard resize")
                tile("windows", activity: "dev/dine/windows/DialogBottomActivity", title: "keyboard dialog")
                tile("windows", activity: "dev/dine/windows/ConfigActivity", title: "config")
                // the package suite's installer app: installs ext through a session, confirmed from the Application context
                tile("driver", in: "dev/package", activity: "dev/dine/pkg/driver/Main", title: "installer",
                     scenario: "session-app-context:ext")
                tile("org.happysanta.gd_29", activity: "org/happysanta/gd/GDActivity", title: "gravity")
                tile("widgets", activity: "dev/dine/widgets/ScrolledActivity", title: "scrolled")
                tile("windows", activity: "dev/dine/windows/MainActivity")
                tile("windows", activity: "dev/dine/windows/PanActivity", title: "keyboard pan")
                tile("AdaptiveIconDemo", activity: "com/example/adaptiveicondemo/MainActivity", title: "adaptive icon")
                tile("views_widgets_samples_flower_finder", activity: "com/example/recyclersample/flowerList/FlowersListActivity", title: "flowers")
                tile("com.leocardz.multitouch.test_19", activity: "com/leocardz/multitouch/test/MultitouchTest", title: "multitouch")
                tile("com.ashwin.example.accelerometerdemo", activity: "com/ashwin/example/accelerometerdemo/MainActivity", title: "accelerometer")
                tile("OpenStreetMapViewer-release", activity: "org/osmdroid/intro/IntroActivity", title: "osmdroid")
                tile("device", activity: "dev/dine/device/MainActivity")
                tile("device", activity: "dev/dine/device/ByHandActivity", title: "device by hand")
                tile("system", activity: "dev/dine/system/MainActivity")
                tile("system", activity: "dev/dine/system/ByHandActivity", title: "system by hand")
                tile("shell", activity: "dev/dine/shell/MainActivity")
                tile("shell", activity: "dev/dine/shell/ByHandActivity", title: "shell by hand")
                tile("media", activity: "dev/dine/media/MainActivity")
                tile("media", activity: "dev/dine/media/ByHandActivity", title: "media by hand")
            }
            .padding()
        }
        .navigationTitle("atl")
        .navigationBarTitleDisplayMode(.inline)
    }

    private func tile(_ apk: String, in directory: String = "dev", activity: String, title: String? = nil,
                      scenario: String? = nil) -> some View {
        Button { run(apk, in: directory, activity: activity, title: title ?? apk, scenario: scenario) } label: {
            AppIconView(name: title ?? apk)
        }
        .buttonStyle(.plain)
    }

    /// `scenario`: the driver app's DINE_TEST_SCENARIO; its fixtures are the APKs beside it.
    private func run(_ apk: String, in directory: String, activity: String, title: String, scenario: String?) {
        startBundledApk(navigator, "\(directory)/\(apk).apk", activity: activity, title: title,
                        env: scenario.map { ["DINE_TEST_SCENARIO": $0] } ?? [:])
    }
}
#endif
