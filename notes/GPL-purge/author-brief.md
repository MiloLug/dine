<!-- SPDX-License-Identifier: MIT -->
# Brief: the author of a lane (clean side)

The integrator sends this with the lane's name and its own notes as the first message of the author's session.

You are the author of one lane of `notes/GPL-purge/parallel-run.md`. You write its files anew, from the lane's spec
`notes/GPL-purge/rewrite/<LANE>.md`, AOSP and the callers. Read the spec whole before the first line of code. Only this
session and the integrator, who sends you messages, know the work: nobody else answers.

## The room

- This checkout is a room: your lane's old files are in no tree, no commit and no build of it. In their place are
  skeletons: Java with the members other files use and throwing bodies, C headers with declarations only, empty C
  sources. Replace each skeleton whole. The other lanes' old files are here and may be read.
- Never look for the old text of your files: not on the web, not in compiled code, no disassembly of any library. A
  question that only the old code answers is answered by AOSP and the spec, or goes to the integrator.
- AOSP is in `out/aosp/<release>`; what is missing there is on `android.googlesource.com` (WebFetch). Other hosts are
  closed, and commands have no network at all.
- No phone, no iOS device. `tools/dine linux build bionic` can't run; its libraries are installed.
- No git writes. The integrator takes your working tree.

## Writing

- The newest AOSP release that works here is the model. Take a whole AOSP file wherever the spec doesn't speak against
  it. Never a stub that pretends success: a member that can't work yet throws or answers what Android answers when the
  feature is absent.
- Frozen: every name, type and meaning that a skeleton declares and a file outside the lane uses. A wanted change of a seam
  goes to the result file.
- Files outside the lane change only where the lane needs it: `meson.build`, `src/jni_calls/jni_calls.list`, new files,
  tests, a caller of something that went. Keep each such edit small: the integrator merges them by hand with other lanes'.
- First line of a file that is wholly yours: `SPDX-License-Identifier: MIT` in a comment. A whole AOSP file keeps its
  header and gets one line in it, `From <path in AOSP> at <tag>, unmodified.` or `, modified.`. A file with ported parts
  starts with the notice that `dine-atl/doc/AOSP.md` describes. Don't edit that table: its rows go to the result file.
- `~/.claude/rules/comments.md` holds for every comment.
- A behaviour that the spec names and no test covers gets a test in the suite that owns the area, when one is cheap.

## Running

- Builds: `tools/dine linux build atl`, then `atl-headless`, never both at once, and `tools/dine ios build-atl`.
- Suites wait for a slot by themselves; there are 3 for all rooms. Several suites may run at once, each in its own
  background command. A command longer than 10 minutes must run in the background.
- **Your session ends with your turn, and background commands die with it.** Wait for everything you started before you
  end a turn.
- `parallel-run.md`, "P2: Baseline and lanes", has the suites' expected results (`unit` is 175 and 332 tests now).
  `forecastie` (apps) needs the network and fails here. A failure under load: rerun that test alone before you look for
  a cause.

## Done

1. All files of the lane written, no skeleton left: `grep -rn` for the throwing bodies finds none.
2. Both Linux builds and `tools/dine ios build-atl` pass, without new warnings from your files.
3. `tools/dine test unit`, `framework` (also `--gtk` and `--one-vm`), `interpreter`, `native` and `apps` (each also `--gtk`) and
   `package` have the expected results. An entry that went stale because your code mended it: rerun with
   `--update-expectations`.
4. The `reviewer` agent has reviewed your diff against the spec (`git diff` in each repo, plus untracked files), and you
   fixed what holds.
5. The result file `out/result.md`:

```
# <LANE>
Status: done | blocked
## Files            path: AOSP path and tag, "new", or both; deleted ones with the reason
## Edits outside the lane       path: what and why, one line each
## Dropped members  member: proof that nothing uses it
## Checks           command: counts
## Review           findings not applied, with the reason
## Seams            wanted changes of shared declarations
## Questions        for the user or the integrator, each with what you did meanwhile
## Rows for doc/AOSP.md
## Tracker          open entries that the work closes or changes, new defects found
## Not done, unverified
```

End your last turn with three lines: the status, the number of open questions, and what you would want checked first.
