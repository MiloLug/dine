#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Installs the dev build and runs the phone suites one after another; each one's exit code is in OUT_DIR/summary.
# Exit 1 when one failed.
[[ $# -ge 1 && $1 != -* ]] || { echo "usage: phone.sh OUT_DIR [no-install]    OUT_DIR: from the checkout's root" >&2; exit 2; }
cd "$(dirname "${BASH_SOURCE[0]}")/../.." || exit 2
out=$1; mkdir -p "$out" || exit 2; : > "$out/summary"
t() { local n=$1; shift; local s=$SECONDS
  "$@" > "$out/$n.log" 2>&1 < /dev/null; local c=$?; echo "$c $n $((SECONDS-s))s" | tee -a "$out/summary"; return $c; }
if [[ ${2:-} != no-install ]]; then t run tools/dine ios run || exit 1; fi
t smoke tools/dine test smoke
t interpreter tools/dine test interpreter --ios
t apps tools/dine test apps --ios
t runtime tools/dine test runtime --ios --network
t toolchain tools/dine test toolchain
! grep -qv '^0 ' "$out/summary"
