#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Build the Linux ATL stack into a local prefix (no sudo). ART and ATL come from our forks (the
# dine-art and dine-atl submodules), bionic_translation and libopensles from third_party/ clones.
#
# Usage: tools/dine linux build [stage...]   stages, in build order: bionic art opensles atl
# atl-headless atl-headless-one (default: all); atl-java, only by name: the headless build's jars and
# jni_calls
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
source "$ROOT/env.sh"   # meson comes from the .venv
SRC="$ROOT/third_party"
PREFIX="${DINE_LINUX_PREFIX:-$ROOT/out/linux/prefix}"
BUILD="$ROOT/out/linux/build"
JOBS="${JOBS:-$(nproc)}"

export JAVA_HOME="${JAVA_HOME:-/usr/lib/jvm/java-8-openjdk}"
export PATH="$JAVA_HOME/bin:$PREFIX/bin:$PATH"
export PKG_CONFIG_PATH="$PREFIX/lib/pkgconfig:$PREFIX/share/pkgconfig${PKG_CONFIG_PATH:+:$PKG_CONFIG_PATH}"
export LD_LIBRARY_PATH="$PREFIX/lib:$PREFIX/lib/art${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
# art_standalone's make links -ldl_bio etc. without pkg-config; let gcc find the local prefix.
export LIBRARY_PATH="$PREFIX/lib${LIBRARY_PATH:+:$LIBRARY_PATH}"
export CPATH="$PREFIX/include${CPATH:+:$CPATH}"

# Only init an empty checkout: `submodule update` would detach a working one from its `dine` branch.
submodule() {
  [[ -n "$(ls -A "$ROOT/$1" 2>/dev/null)" ]] || git -C "$ROOT" submodule update --init "$1"
}

meson_stage() {
  local src=$1 name; name=$(basename "$src"); shift
  echo "==> $name"
  if [[ ! -f "$BUILD/$name/build.ninja" ]]; then
    meson subprojects download --sourcedir "$src" >/dev/null 2>&1 || true
    meson setup "$BUILD/$name" "$src" --prefix="$PREFIX" --libdir=lib \
      --buildtype=debugoptimized "$@"
  fi
  meson compile -C "$BUILD/$name" -j "$JOBS"
  meson install -C "$BUILD/$name" --quiet
}

atl_headless_setup() {
  local name=$1 dir="$BUILD/$1"; shift
  # every run: an option added since the dir's setup would take its default, the desktop build's
  local options=(-Dhost=cli -Dloop=poll -Dui=headless -Dgfx=record -Ddevice=none -Dsystem=none -Dshell=none -Dmedia=none "$@")
  echo "==> $name"
  if [[ ! -f "$dir/build.ninja" ]]; then
    meson setup "$dir" "$ROOT/dine-atl" --prefix="$PREFIX" --libdir=lib --buildtype=debugoptimized \
      "${options[@]}"
  else
    meson configure "$dir" "${options[@]}"
  fi
}

# Not installed: it runs from its build dir with RUN_FROM_BUILDDIR. Runs after `atl`, never beside
# it: both builds write dine-atl/src/api-impl-jni/generated_headers.
atl_headless_stage() {
  atl_headless_setup dine-atl-headless -Dprocess_mode=per-process
  meson compile -C "$BUILD/dine-atl-headless" -j "$JOBS"
  # not built by default: the framework tests' --instrument runner
  meson compile -C "$BUILD/dine-atl-headless" -j "$JOBS" test_runner.jar
}

# The jars, the JNI headers and jni_calls, without the C that needs them.
atl_java_stage() {
  atl_headless_setup dine-atl-headless -Dprocess_mode=per-process
  meson compile -C "$BUILD/dine-atl-headless" -j "$JOBS" api-impl.jar gstub.jar ghax.jar test_runner.jar jni_calls
}

# The headless build for several apps in one process. It compiles no Java: the jars and jni_calls are
# the headless build's, linked where RUN_FROM_BUILDDIR reads them.
atl_headless_one_stage() {
  local java="$BUILD/dine-atl-headless" dir="$BUILD/dine-atl-headless-one" f
  atl_java_stage
  atl_headless_setup dine-atl-headless-one -Dprocess_mode=one-process -Djni_calls_dir="$java"
  mkdir -p "$dir/res/framework-res"
  for f in {api-impl,gstub,ghax,test_runner}.jar res/framework-res/framework-res.apk; do
    ln -sfr "$java/$f" "$dir/$f"
  done
  meson compile -C "$dir" -j "$JOBS"
}

art_stage() {
  echo "==> dine-art"
  submodule dine-art
  "$ROOT/tools/libexec/build-boringssl.sh" linux
  make -C "$ROOT/dine-art" -j "$JOBS" ____PREFIX="$PREFIX" ____LIBDIR=lib
  make -C "$ROOT/dine-art" ____PREFIX="$PREFIX" ____LIBDIR=lib install
}

stages=("$@")
[[ ${#stages[@]} -eq 0 ]] && stages=(bionic art opensles atl atl-headless atl-headless-one)

for s in "${stages[@]}"; do
  case $s in
    bionic)   meson_stage "$SRC/bionic_translation" ;;
    art)      art_stage ;;
    opensles) meson_stage "$SRC/libopensles-standalone" ;;
    atl)      submodule dine-atl; meson_stage "$ROOT/dine-atl"
              # not built by default: the --instrument runner of the framework tests' --gtk runs
              meson compile -C "$BUILD/dine-atl" -j "$JOBS" test_runner.jar ;;
    atl-headless) submodule dine-atl; atl_headless_stage ;;
    atl-headless-one) submodule dine-atl; atl_headless_one_stage ;;
    atl-java) atl_java_stage ;;
    *) echo "unknown stage: $s" >&2; exit 1 ;;
  esac
done

echo "done -> $PREFIX"
