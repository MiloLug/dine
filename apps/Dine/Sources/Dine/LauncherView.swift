// SPDX-License-Identifier: MIT
import CArtBridge
import OSLog
import SwiftUI

private let log = Logger(subsystem: "dev.dine.Dine", category: "launcher")

struct LauncherView: View {
    @ObservedObject var library: AppLibrary
    @EnvironmentObject private var navigator: Navigator

    @State private var showAdd = false
    @State private var newName = ""
    @State private var confirmReset = false

    private let columns = Array(repeating: GridItem(.flexible()), count: 4)

    var body: some View {
        NavigationStack(path: $navigator.path) {
            ScrollView {
                LazyVGrid(columns: columns, spacing: 24) {
                    ForEach(library.apps) { app in
                        AppIconView(name: app.name)
                    }
                }
                .padding()
            }
            .overlay {
                if library.apps.isEmpty {
                    ContentUnavailableView(
                        "No Apps", systemImage: "square.grid.2x2",
                        description: Text("Tap + to add one."))
                }
            }
            .navigationTitle("Apps")
            #if DEBUG
            .devScreens()
            #endif
            .toolbar {
                ToolbarItem(placement: .topBarTrailing) {
                    Button {
                        newName = ""
                        showAdd = true
                    } label: {
                        Image(systemName: "plus")
                    }
                    .accessibilityLabel("Add App")
                }
                // Temporary (:=general-todo::DINE-18=:): until a per-app permissions screen in the app info replaces it.
                // Not beside Add App: with the dev build's leading buttons the top bar overflows.
                ToolbarItem(placement: .bottomBar) {
                    Menu {
                        Button("Reset app permissions", role: .destructive) { confirmReset = true }
                    } label: {
                        Image(systemName: "ellipsis.circle")
                    }
                    .accessibilityLabel("More")
                }
            }
            .onAppear { navigator.attachLauncher() }
            .alert("Add App", isPresented: $showAdd) {
                TextField("Name", text: $newName)
                Button("Cancel", role: .cancel) {}
                Button("Add") { library.add(name: newName) }
                    .disabled(newName.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
            }
            .confirmationDialog("Reset app permissions?", isPresented: $confirmReset, titleVisibility: .visible) {
                Button("Reset", role: .destructive) { resetPermissions() }
                Button("Cancel", role: .cancel) {}
            } message: {
                Text("Every app asks again for the permissions you answered. iOS's own answers for Dine stay.")
            }
        }
    }

    // Temporary (:=general-todo::DINE-18=:)
    private func resetPermissions() {
        guard let prefix = dinePrefix() else {
            log.error("permissions: no Application Support dir")
            return
        }
        if dine_atl_reset_permissions(prefix.path) != 0 {
            log.error("permissions: reset failed: \(String(cString: strerror(errno)), privacy: .public)")
        } else {
            log.info("permissions: reset marker left for ATL's next read")
        }
    }
}
