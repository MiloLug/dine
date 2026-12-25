#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Cross-compile dine-art (ART runtime + libcore natives) into static arm64-apple-ios archives in
# out/ios/lib. The boot classpath jars are the Linux build's.
# Usage: tools/dine ios build-art
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
source "$ROOT/env.sh"
JOBS="${JOBS:-$(nproc)}"

# build-ios-assets.sh links this commit as the source of the libraries
stamp="$ROOT/out/ios/share/dine-art.commit"
commit=$(git -C "$ROOT/dine-art" rev-parse HEAD)
[[ -z $(git -C "$ROOT/dine-art" status --porcelain -uno) ]] || commit+=-dirty
rm -f "$stamp"

"$ROOT/tools/libexec/build-ios-deps.sh"

ios=(____TARGET=ios ____IOS_SDK="$DINE_IOS_SDK" ____IOS_MIN="$DINE_IOS_MIN" ____PREFIX="$ROOT/out/ios"
     ____LIBDIR=lib)
make -C "$ROOT/dine-art" -j "$JOBS" "${ios[@]}" ____art_ios_all
make -C "$ROOT/dine-art" "${ios[@]}" install-ios
echo "$commit" > "$stamp"
