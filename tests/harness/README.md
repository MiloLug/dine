<!-- SPDX-License-Identifier: MIT -->
# Test harness

The engines behind `tools/dine test`:

| Command | Engine | Suite |
|---|---|---|
| `test runtime` | `cli.py` and the stage modules below; `runios.py` is the run stage in Dine on the phone (`--ios`) | `dine-art/tests/runtime/` (corpus pin, expectations, our own tests) |
| `test framework` | `framework.py` | `dine-atl/tests/framework/` |
| `test apps` | `apps.py` (also `--ios`) | `tests/android-compat/apps/` |
| `test package` | `package.py` | `dine-atl/tests/package/` |
| `test interpreter` | `interpreter.py`, the scenario format in `scenario.py` | `dine-atl/tests/interpreter/` |
| `test toolchain` | `toolchain.py` (phone only) | `tests/toolchain/` |

All six grade through `expect.py` ([Baselines](#baselines)); each of the last five describes its
checks in its docstring and its suite's README, and keeps each run's outputs in
`out/tests/<suite>/runs/`. The sections up to Baselines are the runtime suite's, which runs AOSP
ART run-tests on the local `dalvikvm -Xint`.

```sh
.venv/bin/python -m unittest discover -s tests/harness   # harness unit tests (pure parts)
```

## Stages

| Stage | What | Output |
|---|---|---|
| fetch | sparse clone of AOSP `art/test` at the suite's pinned commit, fake AOSP tree for the build scripts, tool check | `out/tests/runtime/{upstream,top}` |
| build | upstream `etc/default-build` (or the test's own `build`, which wraps it) with javac 8, d8, smali, jasmin; classifies how to run the test | `out/tests/runtime/build/<test>/` + `bundle.json` |
| run | `dalvikvm` with the suite's `[run]` flags per test in parallel, in its own work dir (`DEX_LOCATION` = `ANDROID_DATA` = `XDG_CACHE_HOME`) | `out/tests/runtime/runs/<id>/<test>/`, `runs/latest` |
| grade | diff against expected output (or the test's `check` script), then against the suite's expectations | `results.json`, summary |

A test is rebuilt only when its sources, the suite's upstream pin (`[upstream]` in
`corpus.toml`), the shims, upstream `default-build`, `build.py`/`classify.py`, `tools/bin/d8` or
libcore's classes change. `bundle.json` is everything the run stage needs, so builds are done once
and reused.

art_standalone keeps its dalvik-cache (boot image, oat files) in `$XDG_CACHE_HOME/art`, not under
`ANDROID_DATA`, so each test gets its own `XDG_CACHE_HOME` and nothing lands in `~/.cache/art`.
With the suite's flags (no boot image, no dex2oat) the runtime writes nothing there anyway.

`d8` is the repo's `tools/bin/d8` (build-tools d8 on JDK 21). The shims in `shims/` stand in for
the AOSP tree: `javac-helper.sh` / `bootjars.sh` (compile and desugar against art_standalone's
`core-all_classes.jar`), and a copyright template the test generators read.

## Statuses

| Status | Meaning |
|---|---|
| `pass` | exit 0 and output matches (a test whose `check` accepts its failed build also passes, like upstream) |
| `fail` | wrong output or non-zero exit |
| `crash` | the VM ended by a signal |
| `timeout` | over the per-test limit (default 120 s; overrides in `corpus.toml` `[timeouts]` or the test's `run --timeout`) |
| `build-fail` | the build script failed or produced no jar |
| `skip` | can't run here. Recomputed every build, never put in expectations |

## Baselines

Every suite (runtime, framework, apps, package, interpreter, native, toolchain) is graded by
`expect.settle` against two committed files in its `expectations/`:
- `<build>.json`: the tests that don't pass yet, each with its status and a reason. A test that
  isn't listed must pass.
- `<build>.tests.txt`: the tests a run without a filter executes. One of them that doesn't run is
  a regression: a deleted test, a class that no longer loads, a test that turned into a skip.

A run exits 1 on a regression, on a listed test that didn't run, and on a stale entry (a listed
failure that passes now); 2 when no test ran at all.

`--update-expectations` drops stale entries and, for a run without a filter, rewrites the test
list. It writes nothing while a regression stands. A failure that is to stay is added to the
`.json` by hand, with a tracker code as its reason; a removed test is taken out of the `.tests.txt`
by hand. Only a suite with no `.json` yet gets its failures recorded.

Skip reasons:
- **jvmti:** needs the JVMTI test agent.
- **needs libarttest:** calls `System.loadLibrary(args[0])` for upstream's native test library,
  which we don't build yet.
- **custom run script:** the test's `run` script does more than pass flags to the VM.
- **run flag X:** the `run` script uses a flag we don't translate.
- **needs network:** the test dir has a `needs-network` file; `--network` runs it. Its jar is
  still built.

Upstream `run` scripts are bash on top of `etc/run-test-jar`, which needs a full AOSP host tree,
so we don't execute them. `classify.py` translates the common one-line form instead:
- Flags that only matter for dex2oat, images or JIT are ignored.
- `--runtime-option` / `--android-runtime-option` become VM args.
- `--args` adds main args, and `--secondary` adds the `-ex.jar` to the classpath.
