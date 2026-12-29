#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Build the dev build's bundle payload from its sources and stage it in out/ios/dev (bundled as
# dev/): uidrive's agent dylib, ATL's test APKs, the third-party APKs AtlView has tiles for, the
# runtime suite's authored jars, the speed probe's jar, ART's junit boot jars, and the package
# suite's installer app with the APK it installs (dev/package/), and the app-code suite's test APKs
# (dev/app-code/) with ATL's test runner. Needs the Linux builds, whose jars the APKs compile against.
# DINE_RELEASE=1 leaves it empty.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
source "$ROOT/env.sh"   # the jars' build wants dalvikvm on PATH
DEV="$ROOT/out/ios/dev"
HARNESS="$ROOT/tests/harness"

rm -rf "$DEV"
mkdir -p "$DEV"
[[ ${DINE_RELEASE:-} == 1 ]] && exit 0

# uidrive's agent, injected by `ios launch`
source "$ROOT/tools/libexec/ios-cmake.sh"
agent=$(python -m uidrive agent-src)   # an assignment, so set -e stops on a failed lookup
ios_cmake "$agent" "$ROOT/out/ios/build/uidrive"
install -m755 "$ROOT/out/ios/build/uidrive/libuidrive.dylib" "$DEV/"

list=$(python3 -c 'import sys, tomllib
print(*(a["apk"] for a in tomllib.load(open(sys.argv[1], "rb")).values()), sep="\n")' "$ROOT/tests/android-compat/apps/apps.toml")   # an assignment, so set -e stops on a failure
mapfile -t real <<<"$list"
real=("${real[@]/#/$ROOT/third_party/apks/}" "$ROOT"/third_party/apks/{demo_app,OpenStreetMapViewer-release}.apk)
for f in "${real[@]}"; do
  [[ -f $f ]] || { echo "missing $f: docs/first-run.md lists the APKs" >&2; exit 1; }
done
apks=()
for name in dialogs popups keyboard text controls views input screen graphics activities sharing media device background threads isolation \
            isolation-initializers accounts crashes crashes-native crashes-report hangs exits bystander; do
  apk="$ROOT/out/tests/apks/$name.apk"
  copies=0
  [[ $name != isolation-initializers ]] || copies=2
  [[ $name != crashes ]] || copies=23   # crashes.py's `twenty`: a package each, as a VM starts one once (:=multi-app::MA4=:)
  python3 "$HARNESS/apk.py" "$ROOT/dine-atl/tests/app-ui/apks/$name" "$apk" --atl "$ROOT/out/linux/build/dine-atl" --copies "$copies"
  apks+=("$apk")
  for ((i = 1; i <= copies; i++)); do apks+=("${apk%.apk}-$i.apk"); done
done
apks+=("$ROOT/dine-atl/tests/app-ui/apks/broken.apk")
shopt -s nullglob
jars=("$ROOT"/out/ios/share/art-junit/*.jar)
[[ ${#jars[@]} -gt 0 ]] || { echo "no junit jars in out/ios/share/art-junit: run tools/dine ios build-art" >&2; exit 1; }
# both builds are the suites' own; the runtime one rebuilds only what changed, of corpus.toml's [ios] list
python3 "$HARNESS" build --ios
mapfile -t tests < <(python3 -c 'import sys, tomllib; print(*tomllib.load(open(sys.argv[1], "rb"))["ios"]["tests"], sep="\n")' \
  "$ROOT/dine-art/tests/runtime/corpus.toml")
for test in "${tests[@]}"; do
  bundle="$ROOT/out/tests/runtime/build/$test/bundle.json"
  # it keeps its exit status 0 over a test whose build failed
  grep -q '"status": "ok"' "$bundle" || { echo "$test didn't build: see ${bundle%/*}/build-output.txt" >&2; exit 1; }
  jars+=("${bundle%/*}/$test.jar")
  ex="${bundle%/*}/$test-ex.jar"
  if [[ -f $ex ]]; then jars+=("$ex"); fi
done
"$ROOT/tests/probes/speed/build.sh"
jars+=("$ROOT/out/probes/speed/speed.jar")
python3 "$HARNESS/package.py" --build
package=("$ROOT"/out/tests/package/apks/{driver,ext}.apk)
python3 "$HARNESS/appcode.py" --build
install -m644 -t "$DEV" "${real[@]}" "${apks[@]}" "${jars[@]}"
install -m644 -D -t "$DEV/package" "${package[@]}"
cp -r "$ROOT/out/tests/app-code/apks-ios" "$DEV/app-code"
install -m644 "$ROOT/out/linux/build/dine-atl/test_runner.jar" "$DEV/test_runner.jar"
