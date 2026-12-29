<!-- SPDX-License-Identifier: MIT -->
# Speed probe

What a change to ART, libcore or ATL costs: interpreter loops, locks, a few libcore calls, global
references, garbage collection, app starts, and scrolling a list. Measure before the change and after it, then compare
the two result files.

```sh
source env.sh
tools/dine ios run                               # the phone runs the bundled jar: install first
python tests/probes/speed/speed.py phone         # 5 min; the phone alone, nothing else on it
python tests/probes/speed/speed.py reads         # the phone alone too: defaults read by apps' threads
python tests/probes/speed/speed.py starts        # 3 min; timed by the phone's own log times
python tests/probes/speed/speed.py scroll        # about 6 min (estimated); the phone alone
python tests/probes/speed/speed.py counts        # Linux, under callgrind; 2.5 min at DINE_JOBS=10
python tests/probes/speed/speed.py linux         # Linux times, a hint unless the PC is idle
python tests/probes/speed/speed.py compare out/probes/speed/results/{before,after}.json
```

Each measure prints the median, least and greatest of five runs and writes them to
`out/probes/speed/results/`. Each run is a fresh VM (a fresh Dine on the phone). `compare` exits with
1 when a median moved by more than the wider of the two spreads (greatest minus least), or when a row
is in one file only.

| Row | Per |
|---|---|
| `while`, `do-if` | loop turn: a backward `goto`, a backward `if-ne` with no `goto` |
| `synchronized`, `reentrant-lock` | enter and leave, no contention |
| `get-property`, `get-locale` | `System.getProperty`, `Locale.getDefault` |
| `get-… no app`, `… the VM's`, `… its own` | `reads`: a default read by a thread of no app, of a run that set nothing, of a run that set its own |
| `global-ref` | `NewGlobalRef` and `DeleteGlobalRef` at the table's end, 1000 live before it |
| `global-ref-1000` | the same, but the oldest of the 1000 goes and the new one fills its hole |
| `allocate` | a node and its 128-byte array, 32768 nodes in a ring, each keeping the one it replaced |
| `gc …` | the collections under `allocate`; the pauses are ART's own figures for 20 explicit GCs while another thread allocates |

- On the phone, `instructions` and `cycles` are those of the thread that runs the load
  (`thread_selfcounts`), without the GC thread's, except `scroll`'s `process …`: judge a change by them. The times also hold the
  phone's lower clock speed once it is warm and any time off the CPU, so loads are short and each VM
  waits 30 s first. `gc longest pause us` is one value of 20 and jumps.
- WSL2 has no CPU counters, so `counts` takes the difference of two callgrind runs. `allocate` there
  includes the GC thread, whose work depends on timing: read its allocations, not its instructions.
- Dine's VM and `counts` run with CheckJNI, except the rows that say `(no CheckJNI)`.
- `starts` measures three things apart, each in a fresh Dine: the VM's creation (`vm made`, from `atl vm start` to
  `atl vm ready`), the start of each app that the apps suite expects to pass with the VM there (from Dine's `atl app
  start` line to `onResume` and to the first layout), and the start of a second app beside the first one. In a
  file with `vm created` in place of `vm made` the times count from the tap, with the VM's creation in them.
- `scroll` starts `ScrollSpeedActivity` of the `widgets` test APK, a list that scrolls itself by the same
  step in each of 1200 frames after a warm-up. The next step waits for the draw pass of the one before,
  so a slower build does the same work. Per frame:
  - `app thread …`: the app's main thread, which runs the interpreter. Its instructions judge a change to
    ART, libcore or ATL's Java.
  - `process …`: all of Dine, with UIKit's thread and the garbage collector. They judge the whole. What
    iOS does to put Dine's layers on the screen isn't in it.
  - `between passes ms`: the median. The iPhone 13's display runs at 60 Hz, so it is about 16.7 ms at
    best and only gets worse.
  - `late frames per 1000`: passes that came more than 1.5 display periods after the one before.

  It doesn't cover the way of a real touch into the app.
- :=multi-app::MA4=: and :=multi-app::B1=: together may cost at most 5 % on the phone in starts, heavy
  code and scrolling (the user). Judge it by both builds measured in turn with the same rest before every
  round.
- The phone's state moves `starts` more than most changes do: one build gave 584 ms right after 20
  minutes of suites and 550 ms after 12 minutes of rest (mean of the medians up to `onResume`,
  2026-12-28). Compare two builds in turn, more than one round each, with the same rest before every
  round, never with an old file; a difference below about 6 % between single rounds proves nothing.

## Numbers after MA3

iPhone 13, 2026-12-28. Starts and heavy code on dine-art 1fb00e14, dine-atl 5470bf4c, dine 134e81f; scrolling on
dine-atl be0eb574, dine 5b784c8. The stage's last commits came after them and weren't measured (the user's decision),
so they are a hint of the size and no baseline: :=multi-app::MA4=: takes one at its start.

| Measure | Value |
|---|---|
| first app in a fresh Dine, tap to `onResume`, to the first layout | 290 ms, 320 ms (mean of the medians of 11 apps, two rounds) |
| `phone`, instructions against before MA3 | loops -1 to -2 %, `synchronized` +1.5 %, `reentrant-lock` +0.4 %, `get-locale` +6.7 % (67) |
| `phone`, collections against before MA3 | 11 % more of them, each 18 % shorter |
| `scroll`, app thread per frame | 1.54 M instructions (a trial of four rounds without rest) |
| `scroll`, process per frame | 3.42 M instructions (the same trial) |
| `scroll`, between passes | 16.66 ms (the same trial) |
