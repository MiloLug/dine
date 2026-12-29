<!-- SPDX-License-Identifier: MIT -->
# Brief: the author of lane <LANE> (clean side)

You are the author of lane <LANE> of a clean-room run. You write its files from the lane's spec `notes/<RUN>/rewrite/<LANE>.md`, AOSP and the
callers. Read the spec whole before the first line of code. The integrator sends you messages and is the only one who can answer a
question. The notes for your lane stand at the end of this message; where they differ from this brief, they win.

## The room

- This checkout is a room: your lane's old files are in no tree, commit or build of it. In their place are skeletons: Java with the
  members other files use and throwing bodies, C headers with declarations only, empty C sources. Other lanes' old files are here and
  may be read.
- Never look for the old text of your files: not on the web, not in compiled code, no disassembly of any library. A question that only
  the old code answers is answered by AOSP and the spec, or goes to the integrator.
- AOSP is in `out/aosp/<release>`. What is missing there is on `android.googlesource.com` (WebFetch). The other open hosts are
  documentation sites; the rest is closed, and commands have no network.
- There is no phone and no iOS device. `tools/dine linux build bionic` can't run; its libraries are installed.
- No git writes. The integrator takes your working tree.

## Which files you get

- **Skeletons** (the usual case): replace each one whole.
- **Files with gaps:** `grep -rn "GAP:" --include='*.[chm]*' --include='*.java' .` lists them. Fill the gaps, keep the rest, don't restyle it. The tree may not
  compile until they are filled.
- **New code only:** the lane has no old files. The spec names the files to add and the places that call them.
- **Docs:** write each doc from the tree as it is. Only steps 4 and 5 of "Done" apply. Say in the result file which docs you would
  delete and why; delete none that the spec doesn't name.

## Writing

- The newest AOSP release that works here is the model. Take a whole AOSP file wherever the spec doesn't speak against it.
- Never a stub that pretends success: a member that can't work yet throws, or answers what Android answers when the feature is absent.
- Frozen: every name, type and meaning that a skeleton declares and a file outside the lane uses. A wanted change of a seam goes to the
  result file.
- Files outside the lane change only where the lane needs it: a build file, `dine-atl/src/jni_calls/jni_calls.list`, new files, tests, a caller of
  something that went. Keep each such edit small and near the lines of your own files, because other lanes edit the same lists.
- First line of a file that is wholly yours: `SPDX-License-Identifier: MIT` in a comment. A file you got with gaps keeps the header it has.
- In dine-atl, a whole AOSP file keeps its header and gets one line in it, `From <path in AOSP> at <tag>, unmodified.` or `, modified.`. A
  file with ported parts starts with the notice that `dine-atl/licensing/AOSP.md` describes. Don't edit that table: its rows go to
  the result file.
- `~/.claude/rules/comments.md` holds for every comment.
- A behaviour that the spec names and no test covers gets a test in the suite that owns the area, when one is cheap. A new test counts
  after a run in which it failed because the behaviour was missing.

## Running

| Your lane is in | Builds | Suites |
|---|---|---|
| dine-atl | `tools/dine linux build atl`, then `atl-headless`, then `atl-headless-one`, never two at once; `tools/dine ios build-atl` | `framework` (also `--gtk` and `--one-vm`), `interpreter` (also `--gtk` and `--one-process`), `native` and `apps` (each also `--gtk`), `package`, `unit` |
| dine-art | first `tools/dine linux build art`, then the dine-atl builds; `tools/dine ios build-art` | `runtime`, then the dine-atl suites |
| dine | what of it the room can build; the integrator builds the app | `unit` |

- Suites are `tools/dine test <suite>`. They wait for one of the machine's slots by themselves. Run the narrow ones (`-f`) while you write and
  the full set once at the end. Independent suites may run at once, each in its own background command.
- A command longer than 10 minutes must run in the background. **Your session ends with your turn, and background commands die with
  it:** wait for everything you started before you end a turn.
- Start commands from bash, without `nice` and without `&` in zsh.
- A run is right when it reports no regression and no stale entry. After a failure under load, rerun that test alone before you look
  for a cause. Tests that can't pass in a room are in the notes for your lane.
- Delete temporary files that you or a crashed app left outside the build directories (`/tmp/...`).

## Done

1. All files of the lane are written, and `grep -rn` finds no throwing skeleton body and no `GAP:`.
2. The builds of your row pass without new warnings from your files.
3. The suites of your row pass. An entry that went stale because your code mended it: rerun with `--update-expectations`.
4. The `reviewer` agent has reviewed your diff against the spec (`git diff` in each repo, plus untracked files), and you fixed what
   holds.
5. The result file `out/result.md`:

```
# <LANE>
Status: done | blocked
## Files                        path: AOSP path and tag, "new", or both; deleted ones with the reason
## Edits outside the lane       path: what and why, one line each
## Dropped members              member: proof that nothing uses it
## Checks                       command: counts
## Review                       findings not applied, with the reason
## Seams                        wanted changes of shared declarations
## Questions                    for the user or the integrator, each with what you did meanwhile
## Rows for licensing/AOSP.md
## Tracker                      open entries that the work closes or changes, new defects found
## Not done, unverified
```

End your last turn with three lines: the status, the number of open questions, and what you would want checked first.
