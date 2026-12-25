#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Build the pinned BoringSSL into <prefix>/boringssl (static libraries, headers): Conscrypt in dine-art links it.
# Usage: tools/libexec/build-boringssl.sh linux|ios   (run by the dine-art builds)
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
source "$ROOT/env.sh"
source "$ROOT/tools/libexec/ios-cmake.sh"

# The commit Conscrypt 2.10.0's CI builds with (tag 0.20261105.0); bump it with the import in dine-art.
PIN=3dc4b63808921e914a3fb1fa61869abc3938781b
SRC="$ROOT/third_party/boringssl"

case ${1:-} in
linux) prefix="${DINE_LINUX_PREFIX:-$ROOT/out/linux/prefix}/boringssl" ;;
ios) prefix="$ROOT/out/ios/boringssl" ;;
*) echo "usage: $0 linux|ios" >&2; exit 2 ;;
esac
stamp="$prefix/commit"

[[ -e $SRC/.git ]] || {
  echo "missing third_party/boringssl; clone it: git clone --branch 0.20261105.0 --depth 1" \
    "https://boringssl.googlesource.com/boringssl third_party/boringssl" >&2
  exit 1
}
head=$(git -C "$SRC" rev-parse HEAD)
if [[ $head != "$PIN" ]]; then
  echo "third_party/boringssl is at $head, not at the pinned $PIN" >&2
  exit 1
fi
if [[ -n $(git -C "$SRC" status --porcelain) ]]; then
  echo "third_party/boringssl has local changes" >&2
  exit 1
fi
[[ -f $stamp && $(<"$stamp") == "$PIN" ]] && exit

echo "==> boringssl ($1)"
build="$ROOT/out/$1/build/boringssl"
args=(-DBUILD_TESTING=OFF -DBUILD_SHARED_LIBS=OFF)
if [[ $1 == ios ]]; then
  # the bssl tool's install rule has no bundle destination
  DINE_IOS_BUILD_TYPE=Release ios_cmake "$SRC" "$build" "${args[@]}" -DCMAKE_MACOSX_BUNDLE=OFF
else
  cmake -S "$SRC" -B "$build" -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_POSITION_INDEPENDENT_CODE=ON "${args[@]}"
  cmake --build "$build" --target crypto ssl
fi
mkdir -p "$prefix/lib" "$prefix/include"
cp "$build/libcrypto.a" "$build/libssl.a" "$prefix/lib/"
cp -R "$SRC/include/openssl" "$prefix/include/"
echo "$PIN" >"$stamp"
