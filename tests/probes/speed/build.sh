#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Builds the speed probe into out/probes/speed: speed.jar and the Linux libdinespeed.so. Dine's dev
# builds bundle the jar (tools/libexec/build-ios-dev.sh) and link the library (native/dev/runtimetests).
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../../.." && pwd)
out=$root/out/probes/speed
prefix=$(realpath -- "${DINE_LINUX_PREFIX:-$root/out/linux/prefix}")
core=$prefix/lib/java/core-all_classes.jar
work=$(mktemp -d)
trap 'rm -rf -- "${work:?}"' EXIT
mkdir -p "$out"
/usr/lib/jvm/java-8-openjdk/bin/javac -g -Xlint:-options -source 1.8 -target 1.8 -bootclasspath "$core" \
  -d "$work" "$here/Speed.java"
"$root/tools/bin/d8" --release --min-api 21 --lib "$core" --output "$out/speed.jar" "$work"/*.class
c++ -std=c++17 -O2 -Wall -Werror -shared -fPIC -I"$root/dine-art/libnativehelper/include/nativehelper" \
  -o "$out/libdinespeed.so" "$here/natives.cc"
