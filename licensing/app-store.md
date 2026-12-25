<!-- SPDX-License-Identifier: MIT -->
# Licensing and the App Store for a packaged app

Findings on one future option, a **packaged app**: an iOS app that
bundles a single Android app with Dine's runtime (ART + ATL), submitted to the App Store. The
generic runner (any APK, imported or downloaded) is a different case; `../notes/meta.md` ("Distribution")
covers it. The table of licenses is of 2026-12-25. Nobody with legal training has reviewed this, and claims marked "from
memory" weren't checked against a source.

## Verdict

- **Review guidelines:** probably passes. The interpreter and the bytecode both ship inside the
  binary, the same shape as React Native with Hermes bytecode or a Lua-scripted game.
- **Licensing:** upstream ATL's GPLv3 code is rewritten or replaced by AOSP's, and dine-atl is MIT
  since 2026-12-25 (`reimplementation-logs/gpl-purge-1/`). libcore's OpenJDK part is GPLv2 with
  the Classpath exception. App Review doesn't check licenses, but a copyright holder's complaint
  gets the app removed.

## App Store Review Guidelines

Text read from https://developer.apple.com/app-store/review/guidelines/ on 2026-10-20.

| Guideline | For a packaged app |
|---|---|
| 2.5.2: no downloading or executing code "which introduces or changes features" | Bundled dex is fine. A dex update that changes features breaks it; a bug-fix update falls under the Developer Program License Agreement's interpreted-code clause, which CodePush and Expo Updates rely on (from memory). |
| 4.7, 4.7.2, 3.2.2 | Don't apply: 4.7 covers software not embedded in the binary, 3.2.2 an in-app store. |
| 2.5.1: public APIs only | Dine's Swift and `native/` use no `MAP_JIT` and declare no entitlements. The private APIs are in the UI agent, uidrive's `libuidrive.dylib` (among them app accessibility, IOHID event synthesis, UIKit's private window and event methods, `UIAlertAction`'s `handler` through KVC; all looked up at run time), which only dev builds bundle. ATL's `uikit` backend wasn't checked. The heap reservation above 4 GB needs no `extended-virtual-addressing` (`../notes/art-findings.md`, "Phone probe"). |
| 2.1, and the intro of section 4 (Design): "degraded experience" | ART runs only the C++ interpreter (no JIT, no AOT), so a heavy app is sluggish, and reviewers reject on that. Depends on the app. |
| 2.3.10: no names, icons or imagery of other mobile platforms | No Android name, robot icon or Play references in the app or its metadata. A packaged app drops the launcher, the apps list and the Recent apps action. Back on an edge swipe is fine; Material styling is fine (Google's own iOS apps use it). |
| 2.5.6: web browsing must use WebKit | An Android `WebView` must map to `WKWebView`. |
| 5.2.1: submitter owns or licensed the IP | Only your own app, or one you have a license for. |
| 4.2.6: template and app generation services | Porting other people's apps as a service falls here: the content owner must submit the app. |

Not a guideline but an upload check: Apple's required-reason APIs need a `PrivacyInfo.xcprivacy`
declaring them, or the upload is rejected with ITMS-91053. `llvm-nm -u` on the built Dine binary
shows the file timestamp category (`stat`, `fstat`, `lstat`) and the disk space category
(`statvfs`, `fstatvfs`).

## Licenses of what Dine ships

| Shipped in Dine | Component | License | For the App Store |
|---|---|---|---|
| `libtranslation_layer_main.a`; `api-impl.jar`, `ghax.jar`, `gstub.jar`, `framework-res.apk` | dine-atl | our code, written new or in clean rooms; AOSP parts under Apache 2.0, parts of Skia BSD 3-Clause, `strftime` parts under Berkeley's notice; the rest MIT | notice |
| `libjavacrypto.a`, `conscrypt-hostdex.jar` | Conscrypt 2.10.0 (`1f4f0db6`) | Apache 2.0; its `NOTICE` names parts of Netty and Apache Harmony, both Apache 2.0 (`dine-art/external/conscrypt/licenses/`) | notice |
| the same `libjavacrypto.a`: `cert_verify_proc_blocklist.inc` | Chromium | BSD 3-Clause (the text is in Chromium's `LICENSE`, not in Conscrypt's tree) | notice |
| `libcrypto.a`, `libssl.a` | BoringSSL `0.20261105.0` (`3dc4b638`), with fiat-crypto (`third_party/fiat`) | Apache 2.0, both | notice |
| `libopenjdk.a`, `libopenjdkjvm.a`, `core-oj-hostdex.jar` | OpenJDK code in libcore and ART | GPLv2 + Classpath exception | low enforcement risk |
| `libart*.a`, `libdexfile.a`, `libandroidfw.a` and the other AOSP libs; `core-libart-hostdex.jar` (mostly, not checked file by file); `okhttp`, `apache-xml`, `apachehttp` jars | ART, AOSP | Apache 2.0 | notice |
| `bouncycastle-hostdex.jar` | Bouncy Castle | Bouncy Castle License (MIT-style) | notice |
| `libgraphene-1.0.a` | graphene | MIT | notice |
| `stb_vorbis.c`, compiled into `libtranslation_layer_main.a` (dine-atl's `subprojects/stb.wrap`) | stb_vorbis | MIT or public domain (the Unlicense), the user's choice | nothing (public domain) |
| `libfdlibm.a` | fdlibm | Sun notice (`dine-art/external/fdlibm/NOTICE`) | notice |
| ICU4J 58.2 in `core-libart-hostdex.jar`, with zone data of `icu-data` | ICU | ICU License (`dine-art/external/icu/NOTICE`); the zone data Unicode License v3 (`LICENSE.icu-data`) | notice |
| `libicu*.a` | ICU | Unicode License v3, plus the third-party licenses appended to its `LICENSE` | notice |
| `liblz4.a` | lz4 (`lib/` only) | BSD 2-Clause | notice |
| `liblzma.a` | xz | 0BSD | nothing |

- **In BoringSSL's tree but not linked:** its TLS test runner (Go's BSD license), googletest, benchmark and the
  Wycheproof vectors. `poly1305_arm_asm.S` is public domain and only for 32-bit ARM. Read 2026-12-25; SHA-256 of
  the license files: BoringSSL's `LICENSE` `827c8d8f…cd97f`, Conscrypt's `LICENSE` `eebc1e08…6e0c` and `NOTICE`
  `378a858f…8dbd`.
- **Why GPL conflicts:** the App Store's Usage Rules limit devices, encrypt the binary with
  FairPlay and bar redistribution. GPLv3 §10 forbids adding restrictions, so shipping there
  breaks the license. Under §8 the license then ends, subject to §8's reinstatement when the
  violation is cured; distributing without it is copyright infringement. This is the FSF's
  position.
- **Precedent (from memory):** VLC was removed from the App Store in 2011 (GPLv2) after one of
  its developers complained. It returned in 2013 after VideoLAN relicensed libVLC to LGPL with its
  contributors' consent.
- GPLv3 §6 "Installation Information" doesn't apply: it covers object code conveyed along with
  the transfer of a User Product, and an App Store download isn't one.
- **OpenJDK code:** the Classpath exception covers code that links against it; the code itself
  stays GPLv2, so the same "no further restrictions" conflict holds in principle. The holders are
  Oracle and Google (AOSP's changes). The risk is low only as a judgement about enforcement:
  OpenJDK-based apps (Gluon) are on the App Store (from memory).

## ATL's code

Upstream ATL is under the GPLv3, and each of its 32 contributors owns what they wrote: only all of them together could
grant an exception for all of it. So the fork replaced it. `reimplementation-logs/gpl-purge-1/result/inventory.md` has how each file was replaced, the
lines that still equal upstream's and why they stayed, and what is open.

- The history of dine-atl keeps upstream's code, under the GPLv3.
- AOSP code comes from AOSP, not from ATL: upstream's edits inside AOSP files were theirs. `dine-atl/licensing/AOSP.md`
  lists what is ported and how files are marked. Apache 2.0 §4(b) asks us to mark the files we changed, and §4(d) to
  keep the NOTICE attributions.
- Never translate or copy upstream's code into the fork: `../notes/decisions.md` has how its later commits are taken.

## Notices in a packaged app

Every row marked "notice" above is owed. OpenJDK's code owes its license text and its source; a bundle has
the text and a link to the dine-art commit that `ios build-art` built. A release build stops when that commit is unknown, had uncommitted
changes or isn't pushed. The boot jars come from the Linux build, so run `linux build art` first. Keep published commits reachable.

- Apache 2.0 for a binary: §4(a) give recipients a copy of the license; §4(d) include the
  attributions from the NOTICE files. One place §4(d) allows is "a NOTICE text file distributed
  as part of the Derivative Works", so a text file inside the `.app` meets the letter.
- ICU's notice is its whole `LICENSE` file, appended third-party licenses included.
- Where it goes: `licenses/Notices.txt` in every bundle that carries the libraries. `tools/libexec/build-ios-assets.sh`
  joins it from the texts that `apps/Dine/notices.list` names; a missing text stops the build.
- Visible without in-app UI: a `Settings.bundle` with an Acknowledgements page, shown in the iOS
  Settings app under the app. It is a resource folder, so xtool can bundle it. Or an "Open source
  licenses" row on the packaged app's about screen.
- Many Android apps have their own licenses screen (Google's `oss-licenses-plugin`); it runs
  through the layer like any other screen.

## Options for an App Store build

1. **dine-atl:** a lawyer's reading would be the next step.
2. **OpenJDK code:** keep it.

## Not checked

- How many of the Java files in dine-atl without an AOSP header are AOSP's with the header stripped (505 such files when it was counted, before the rewrite).
- ATL's `uikit` backend, for private APIs.
- The last 14,000 or so characters of the App Store Review Guidelines page, which shows no update date.
- A private-API scan of the linked binary beyond the grep and the required-reason symbols.
- Uploading without a Mac, and the Xcode license.
