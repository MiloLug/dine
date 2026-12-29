<!-- SPDX-License-Identifier: MIT -->
# Memory probe

What apps that ended leave in malloc. It opens the crashes test APK again and again beside the
bystander test APK, in one VM; each run is closed and collected before the next starts.

```sh
source env.sh
python tests/probes/memory/memory.py linux       # by call stack; needs tools/dine linux build
python tests/probes/memory/memory.py phone       # bytes in use after each run; needs tools/dine ios run and the debug server
```

`-n` is the number of runs, 24 by default. The first four aren't counted: shared
code that they were the first to use stays loaded for good.

- **linux** runs the headless build for several apps in one process twice, with 4 runs and with `-n`, under
  jemalloc's heap profiler, and prints the growth between the two by call stack, in bytes per run. jemalloc
  comes from the system and has to be built with `--enable-prof`, as Arch's is. One allocation in 4 KB is noted
  and the rest scaled up; stacks with fewer than three such notes are summed in the last line, since they can be chance.
- **phone** reads the bytes that Dine's malloc has handed out through lldb and prints them after each run, then
  the slope of the line through them.

A number is what one more run adds. It isn't a loss by itself. Look at who owns it:

- **Lost**: never freed, and nobody uses it once the app has ended. The goal is zero (:=multi-app::MA4=:).
- **Kept**: a cache that is used again, such as an APK's resource tables or a package's record in the registry.
  It may stay if it can be freed at any time.

Every run is of the same package, so what is kept per package isn't in the number. The Java heap isn't either.
