#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# The whole Linux gate, 3 suites at a time through the rooms' slots. framework's variants share one APK folder,
# so they run one after another. Exit 1 when a suite failed or none left a line in OUT_DIR/summary.
[[ $# -ge 1 && $1 != -* ]] || { echo "usage: gate.sh OUT_DIR [no-runtime]    OUT_DIR: from the checkout's root" >&2; exit 2; }
cd "$(dirname "${BASH_SOURCE[0]}")/../.." || exit 2
out=$1; mkdir -p "$out" || exit 2; export JOBS=5
t() { local n=$1; shift; local s=$SECONDS
  python3 tools/cleanroom/slots.py run -- tools/dine test "$@" > "$out/$n.log" 2>&1 < /dev/null
  local c=$?; echo "$c $n $((SECONDS-s))s (with waiting)" | tee -a "$out/summary"; }
: > "$out/summary"
(t framework framework; t framework-one-vm framework --one-vm; t framework-gtk framework --gtk) &
(t interpreter-gtk interpreter --gtk; t native-gtk native --gtk) &
(t interpreter interpreter; t native native) &
(t apps-gtk apps --gtk; t apps apps) &
t package package &
[[ ${2:-} == no-runtime ]] || t runtime runtime all --network --timeout 300 &
t unit unit &
wait
[[ -s $out/summary ]] && ! grep -qv '^0 ' "$out/summary"
