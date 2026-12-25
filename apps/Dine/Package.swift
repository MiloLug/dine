// swift-tools-version: 6.0
// SPDX-License-Identifier: MIT

import PackageDescription

// Static libs cross-compiled by `tools/dine ios build-native` land here.
let nativeLibDir = Context.packageDirectory + "/../../out/ios/lib"

// The link driver gets --sysroot, not -isysroot, so clang never reads SDKSettings.json and stamps
// LC_BUILD_VERSION with sdk = minos. iOS then runs the app in compatibility mode (no Liquid
// Glass). Override it; lld keeps the last -platform_version. Keep iosSDK in sync with the Xcode
// SDK and iosMin with env.sh's DINE_IOS_MIN.
let iosMin = "17.4"
let iosSDK = "27.0"

// Not .when(configuration:): the executable xtool links takes these flags in every configuration,
// and a release build has no dev archive.
let devLinkFlags = Context.environment["DINE_RELEASE"] == "1" ? [] : [
    "-Xlinker", "-force_load", "-Xlinker", nativeLibDir + "/libruntimetests.a",
]

let package = Package(
    name: "Dine",
    platforms: [
        .iOS(iosMin),
        .macOS(.v14),
    ],
    products: [
        // An xtool project should contain exactly one library product,
        // representing the main app.
        .library(
            name: "Dine",
            targets: ["Dine"]
        ),
    ],
    targets: [
        .systemLibrary(name: "CArtBridge"),
        // Dev builds only: imported from Sources/Dine/Dev (#if DEBUG), so `-c release` links none.
        .systemLibrary(name: "CArtDev"),
        .systemLibrary(name: "CDineHello"),
        .target(
            name: "Dine",
            dependencies: ["CArtBridge", "CArtDev", "CDineHello"],
            linkerSettings: [.unsafeFlags([
                "-L", nativeLibDir, "-L", nativeLibDir + "/../boringssl/lib",
                "-Xlinker", "-platform_version", "-Xlinker", "ios",
                "-Xlinker", iosMin, "-Xlinker", iosSDK,
                "-Xlinker", "-force_load", "-Xlinker", nativeLibDir + "/libjavacore.a",
                "-Xlinker", "-force_load", "-Xlinker", nativeLibDir + "/libopenjdk.a",
                "-Xlinker", "-force_load", "-Xlinker", nativeLibDir + "/libjavacrypto.a",
                "-Xlinker", "-force_load", "-Xlinker", nativeLibDir + "/libtranslation_layer_main.a",
            ] + devLinkFlags)]
        ),
    ]
)
