<!-- SPDX-License-Identifier: MIT -->
# Toolchain suite

What Dine's iOS toolchain built, checked in Dine on the phone (its dev build): the native C++ library
`native/dev/hello` (`dine_hello()`: libc++, exceptions, a thread-safe static) and accord's asset
catalog (`ProbeChecks` in `apps/Dine/Sources/Dine/Dev/ProbeView.swift`: images, a wide-gamut image,
colors, a data asset, the app icon's layer and plist entry). Both start through Dine's dev control
with no UI step, in one fresh Dine, and are graded from the syslog.

```sh
tools/dine test toolchain                         # after tools/dine ios run; exit 1 = a regression
tools/dine test toolchain -f '^probe:'
tools/dine test toolchain --update-expectations
```

Rows: `hello` (its `Dine native: Hello from C++ (libc++ ok, …` line), one `probe:<kind>:<name>` per
`probe <kind> <name> ok|FAIL` line, and `probe:done` (the `probe done N ok M fail` line, whose counts
equal the rows'). A check that no longer logs leaves its row unrun, which a whole run reports as
MISSING. `expectations/ios-arm64.{json,tests.txt}` follow `tests/harness/README.md` "Baselines".
