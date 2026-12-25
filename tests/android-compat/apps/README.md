<!-- SPDX-License-Identifier: MIT -->
# App tests

Real APKs from `third_party/apks` (never committed), listed in `apps.toml`: each runs to its log markers
(`onResume`; on headless and on the phone the draw pass's `atl frames` line for an app that keeps
drawing), with no fatal line (`UnsatisfiedLinkError`, a CheckJNI abort; on the phone also the
interpreter suite's iOS faults), and must still run a few seconds after.
`tools/dine test apps` runs them on the headless build, `--gtk` on the gtk one, `--ios` in Dine on
the phone (its dev build bundles them; each app in a fresh Dine, started through Dine's dev
control); `expectations/` holds each build's known failures.
