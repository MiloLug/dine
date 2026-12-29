// SPDX-License-Identifier: MIT
#if DEBUG
import SwiftUI

/// Runs a bundled APK through ATL in the app container, a second one beside the first in ATL's VM;
/// the apps' output goes to the log (category `output`). None starts after an art screen's run, whose VM is the
/// process's only one.
struct AtlView: View {
    @EnvironmentObject private var navigator: Navigator

    // dense: the UI agent's walk reaches only the tiles on the screen, and dine-ui taps activities and isolation (:=general-todo::TOOL-15=:)
    private let columns = Array(repeating: GridItem(.flexible()), count: 5)

    var body: some View {
        ScrollView {
            LazyVGrid(columns: columns, spacing: 8) {
                tile("demo_app", activity: "com/example/demo_application/MainActivity")
                tile("isolation", activity: "dev/dine/isolation/MainActivity")
                tile("dialogs", activity: "dev/dine/dialogs/MainActivity")
                tile("dialogs", activity: "dev/dine/dialogs/KeepActivity", title: "dialogs keep")
                tile("dialogs", activity: "dev/dine/dialogs/ContentActivity", title: "dialogs content")
                tile("dialogs", activity: "dev/dine/dialogs/StackActivity", title: "dialogs stack")
                tile("dialogs", activity: "dev/dine/dialogs/ViewActivity", title: "dialogs view")
                tile("dialogs", activity: "dev/dine/dialogs/ChoiceActivity", title: "dialogs choice")
                tile("dialogs", activity: "dev/dine/dialogs/ProgressActivity", title: "dialogs progress")
                tile("dialogs", activity: "dev/dine/dialogs/AlertsActivity", title: "dialogs alerts")
                tile("dialogs", activity: "dev/dine/dialogs/LateActivity", title: "dialogs late")
                tile("dialogs", activity: "dev/dine/dialogs/ModalActivity", title: "dialogs modal")
                tile("activities", activity: "dev/dine/activities/MainActivity")
                tile("screen", activity: "dev/dine/screen/ImmersiveActivity", title: "screen immersive")
                tile("views", activity: "dev/dine/views/MainActivity")
                tile("input", activity: "dev/dine/input/MainActivity")
                tile("controls", activity: "dev/dine/controls/ControlsActivity")
                tile("text", activity: "dev/dine/text/TextActivity")
                tile("graphics", activity: "dev/dine/graphics/DrawStayActivity", title: "draw")
                tile("input", activity: "dev/dine/input/ListsActivity", title: "lists")
                tile("graphics", activity: "dev/dine/graphics/FramesActivity", title: "frames")
                tile("graphics", activity: "dev/dine/graphics/PassesActivity", title: "passes")
                tile("screen", activity: "dev/dine/screen/StateActivity", title: "screen state")
                tile("popups", activity: "dev/dine/popups/PopupActivity")
                tile("keyboard", activity: "dev/dine/keyboard/ResizeActivity", title: "keyboard resize")
                tile("keyboard", activity: "dev/dine/keyboard/DialogBottomActivity", title: "keyboard dialog")
                tile("screen", activity: "dev/dine/screen/ConfigActivity", title: "config")
                // the package suite's installer app: installs ext through a session, confirmed from the Application context
                tile("driver", in: "dev/package", activity: "dev/dine/pkg/driver/Main", title: "installer",
                     scenario: "session-app-context:ext")
                tile("org.happysanta.gd_29", activity: "org/happysanta/gd/GDActivity", title: "gravity")
                tile("input", activity: "dev/dine/input/ScrolledActivity", title: "scrolled")
                tile("screen", activity: "dev/dine/screen/MainActivity")
                tile("keyboard", activity: "dev/dine/keyboard/PanActivity", title: "keyboard pan")
                tile("AdaptiveIconDemo", activity: "com/example/adaptiveicondemo/MainActivity", title: "adaptive icon")
                tile("views_widgets_samples_flower_finder", activity: "com/example/recyclersample/flowerList/FlowersListActivity", title: "flowers")
                tile("com.leocardz.multitouch.test_19", activity: "com/leocardz/multitouch/test/MultitouchTest", title: "multitouch")
                tile("com.ashwin.example.accelerometerdemo", activity: "com/ashwin/example/accelerometerdemo/MainActivity", title: "accelerometer")
                tile("OpenStreetMapViewer-release", activity: "org/osmdroid/intro/IntroActivity", title: "osmdroid")
                tile("device", activity: "dev/dine/device/MainActivity")
                tile("device", activity: "dev/dine/device/ByHandActivity", title: "device by hand")
                tile("accounts", activity: "dev/dine/accounts/MainActivity")
                tile("accounts", activity: "dev/dine/accounts/ByHandActivity", title: "accounts by hand")
                tile("sharing", activity: "dev/dine/sharing/MainActivity")
                tile("sharing", activity: "dev/dine/sharing/ByHandActivity", title: "sharing by hand")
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

    private func run(_ apk: String, in directory: String, activity: String, title: String, scenario: String?) {
        startBundledApk(navigator, "\(directory)/\(apk).apk", activity: activity, title: title, scenario: scenario)
    }
}
#endif
