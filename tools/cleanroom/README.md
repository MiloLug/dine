<!-- SPDX-License-Identifier: MIT -->
# Clean-room runs

How to replace files of dine, dine-atl or dine-art by code whose author never saw the old text, or to write new code whose author never saw a known
implementation of it. This file is the method; `briefs/` has the prompt of each role; every script's docstring has its full usage.

**Nothing about any run's old code goes into this folder:** every room shows it to its author. Data of a run belongs in `notes/<run>/`, what only the dirty side may
read in `out/cleanroom/<run>/` (gitignored).

## When

| Situation | Do |
|---|---|
| AOSP has the file under Apache-2.0 | take AOSP's file; `aosp_swap.py` does it for Java. No room |
| Our file holds a few lines of somebody else's | a room with the file given with gaps, or a join agent (`briefs/join.md`) |
| A file, or a group of them, is somebody else's | a lane in a room |
| A feature that another project has, which nobody here may copy | a lane of new code: spec from behaviour and public documents |

Who has read the old code can't write its replacement, a session's subagents that inherit its context included. Everything below serves that rule.

## Roles

| Role | Side | Runs as | Brief |
|---|---|---|---|
| MAIN: holds the user's answers, commits | dirty | the user's session | |
| Integrator: rooms, merging, suites, feedback | dirty | `claude --model opus --effort high` in its own tab; for a small run MAIN does it | `integrator.md` |
| Spec writer, one per lane | dirty | agent, opus | `spec-writer.md` |
| Spec reviewer, never the writer | dirty | fresh agent, opus | `spec-review.md` |
| Author, one per lane | clean | `lanes.py author`: `claude -p`, opus, medium effort, in the room | `author.md` |
| Old/new reviewer | dirty | `reviewer` agent | `old-new-review.md` |
| Equal-lines reader | dirty | fresh agent | `equal-lines-review.md` |
| Reader of our own files | dirty | fresh agents, a batch of files each | `derived-review.md` |
| Join agent | clean | fresh `general-purpose` agent, never a fork | `join.md` |

MAIN starts an integrator from the checkout's root in a new terminal tab, with the blanks filled:

```sh
claude --model opus --effort high --permission-mode auto -n <RUN>-integrator \
  "Read tools/cleanroom/briefs/integrator.md and carry it out for the run <RUN>, lanes <LANES>. MAIN is the session <name of MAIN's session>."
```

In a brief `<LANE>` and `<RUN>` are blanks (`derived-review.md` also has `<BATCH>`). The hook lets a session commit only when the user asked for it there: that is why one session makes all commits.

An author may see other lanes' old files. It may not see its own lane's, and it gets no word about them.

**Safe feedback** is all that a dirty session may tell an author: contracts of the spec, facts of AOSP, a platform, a library or a public protocol, test names and their
output, line numbers of the author's own files. Never old or upstream text, private names, structure, order, or what the old build did when nobody looked inside.

## Starting a run

1. **The user's answers.** Ask before anything starts: what counts as done; who may commit, in which words; which equal lines may be accepted by rule; Android's
   behaviour against today's; what happens to a stuck lane; how many rooms; what becomes of rooms and transcripts. Write them down word for word
   in `out/cleanroom/<run>/state.md`, the run's state file.
2. **The run's folder** `notes/<run>/`:

   | File | Holds |
   |---|---|
   | `run.toml` | makes the run active; keys below |
   | `lanes.tsv` | columns `lane` and `path`, tab separated; paths relative to the lane's repo. Not needed for lanes of new code |
   | `rewrite/<lane>.md` | the lane's spec |
   | the plan | tasks, decisions, results; its namespace gets a row in `notes/README.md` |

   The active run is the one folder that matches `notes/*/run.toml`; none or two is an error. `python3 tools/cleanroom/lanetable.py` prints what the scripts read there.

   ```toml
   range = "<sha>..<sha>"              # upstream commits of dine-atl whose lines count as old; required for a lane of new code

   [lanes.X]                           # only for a lane that needs one of these, or has no old files
   repo = "dine-atl"                   # or "dine", "dine-art"
   absent = ["notes/some-plan.md"]     # files of the checkout that the room lacks
   hidden = ["third_party/x/linker"]   # folders of the shared ones that are empty in the room
   withheld = ["out/linux/prefix/lib/x.so"]  # copied build outputs that hold the lane's old code
   web = ["boringssl.googlesource.com"]      # hosts beyond the default list; whole hosts only

   [[rules]]                           # for cut_lanes.py, the first match wins
   lane = "X"
   pattern = "src/shared/"

   [seams]                             # for seams.py
   "src/shared/blend.h" = {owner = "X", users = ["Y"]}
   ```

   Paths are relative to the checkout, except those of `lanes.tsv`, `[[rules]]` and `[seams]`: relative to the lane's repo.
3. **Lanes.** For a whole repo: `inventory.py --out O/inventory` counts the lines per file (`O` as in "One lane"), `cut_lanes.py O/inventory/dine-atl-files.tsv` turns that and `[[rules]]` into `lanes.tsv` (dine-atl only). Files whose equal lines were accepted before have to go out of the TSV first. Cut along the public Android API and keep Java with its C. Headers
   that every lane includes form the first lane; what lanes couldn't change in shared declarations, the last. 700 to 1,400 old lines per lane fit one author.
4. **Login token.** `claude setup-token`, stored as `CLAUDE_CODE_OAUTH_TOKEN=...` in `~/CLAUDE-TOKEN.env`. Never print that file.
5. **Baseline.** Build everything, run every suite (Linux and phone) on the commit the run starts from, and write the counts into the plan. "No regression" means against these. Keep the four
   old jars of `out/linux/build/dine-atl/src/` for `apidiff.py`.
6. **Prove the room**, below.
7. **Trial.** Take 2 lanes to their commits first, then open more. 6 rooms at once worked with one integrator; go down to 4 when suites time out.

**Commit before `create`.** A room starts from a commit: `--rev` (default `HEAD`) for dine, `HEAD` of both forks. A spec, an edit of `tools/cleanroom/` or a finished lane that isn't committed isn't
in the room.

## Proving the room

Do this at the start of a run, after an update of Claude Code, and after a change of the namespace, the settings or the guard:

```sh
cd tools/cleanroom
./lanes.py create probe1 && ./lanes.py create probe2     # the probe looks into a second room
./probe.py probe1                                        # PASS: nothing got through
./probe.py probe1 --control                              # PASS: a hole was opened, read, and flagged by the audit
./lanes.py destroy probe1 --yes && ./lanes.py destroy probe2 --yes
```

Then the same probe on the first lane's room. Stop the run when a canary is read. A room is a `bwrap` mount namespace mounted at this checkout's path: the rest of the disk, other rooms, transcripts and
history don't exist inside. `lanes.py`'s `namespace` lists all it can reach. Room and state lie in `../dine-rooms/<lane>` and `../dine-rooms/.state/<lane>`.

## Specs

1. `facts.py LANE` writes the fact sheet of a dine-atl lane; the spec writer gets its brief and that path.
2. A seam is a file of one lane that others include. `seams.py` copies the owner's section into the users' specs; `--check` compares.
3. A fresh agent reviews each spec (`spec-review.md`). The findings go back to the writer or are applied by a dirty session.
4. `spec_check.py LANE` and `fingerprints.py --lane LANE SPEC` after every edit. Then commit.
5. `near_copies.py` looks for near copies of the lanes' files in the folders that rooms share: a hit goes into `hidden`. Search `notes/`, `docs/` and the forks' docs for text that tells how the old code works: such a file goes into `absent`.

What an agent finds out about the old files that no spec may say goes into `out/cleanroom/<run>/dirty-notes.md`, by lane. The old/new reviewer needs it.

## One lane

Run from the checkout's root; `T` stands for `tools/cleanroom`, `O` for `out/cleanroom/<run>`.

1. **Create.** `T/lanes.py create LANE`. It refuses when the room would show an old line, a private name or a compiled copy. Look at each hit: reword the note, or list it in `absent` or `withheld`. `--accept NAME` is
   for a name that means something else at that place.
2. **Message.** Notes for the lane into a file: which lanes run beside it, tests that can't pass in a room, facts that changed since the spec. `bash T/brief.sh LANE NOTES > O/LANE.msg1`, then
   `T/fingerprints.py --lane LANE O/LANE.msg1`.
3. **Author.** `T/lanes.py author LANE O/LANE.msg1`, as a background command: it ends with the author's turn. Then read `../dine-rooms/LANE/out/result.md`. A session that died goes on with `resume` and a message that says so.
4. **Audit.** `T/audit.py --lane LANE`, exit 0 when there is no leak. `--show` prints the lines behind a hit with the call that showed them. A line that stands in AOSP or that the author wrote first is no leak.
5. **Equal lines.** `T/similarity.py --lane LANE`; see "Equal lines".
6. **Place.** Read "Seams" and "Edits outside the lane" of the result file, then `T/place.py LANE`, which marks files of other lanes. `T/place.py LANE --apply` copies into the checkout.
7. **Build.** `tools/dine linux build atl`, then `atl-headless`, then `atl-headless-one`, then `tools/dine ios build-atl` (after `linux build art` and `ios build-art` for a lane of dine-art). `T/apidiff.py OLD.jar NEW.jar --lane LANE`
   names public members that are gone.
8. **At the same time:** `bash T/gate.sh O/gate-LANE`, and the old/new review (`old-new-review.md`).
9. **Second turn.** Findings go to the author as safe feedback: `T/fingerprints.py` on the message, save the author's files ("Second turns and conflicts"), then `T/lanes.py resume LANE MESSAGE_FILE`. Number the points, say which are a must, give the wanted behaviour and the new file's lines, ask for
   a test that failed without the fix, and name the builds and suites to repeat. Repeat steps 4 and 5, take the turn's changes as that section says, then 7 and 8.
10. **Phone.** `bash T/phone.sh O/phone-LANE`. Two to four lanes may share the gate and the phone pass.
11. **Commit** (MAIN): the lane in its fork, with its rows in `dine-atl/licensing/AOSP.md`; then dine with the submodule's new commit, tickets, the plan's result. What another lane's room lacks shows up only in the merged tree, so the gate runs
    on the merged tree before the commit.
12. **Archive, then destroy.** `T/archive.py LANE` keeps all that shows what the author had, was told and wrote, and compares the copy. It refuses a folder that exists: after a leak, rename the first room's archive before the second. Then `T/lanes.py destroy LANE` prints what goes, `--yes` deletes it.

### Variants

- **New code only:** `[lanes.X]` without rows in `lanes.tsv`, with `range` in `run.toml`. No skeletons; the audit looks for the range's lines.
- **Files with gaps:** cut the foreign part out of a copy of the file, mark the place `GAP: <contract>`, put the copies under one folder by their paths from the checkout's root (`dine-atl/src/...`), `lanes.py create LANE --overlay DIR`. The cutting is dirty work, so
  what stays in the file must be ours or AOSP's.
- **Docs:** the author writes from the tree; no builds and suites. Decide with the user which docs to delete.
- **dine-art and dine:** `repo` in `[lanes.X]`. For dine-art, `create` withholds the build outputs of `ART_OUT` by itself. A lane of dine has no upstream: its old lines are searched in `notes`, `docs` and `licensing`,
  `similarity.py` compares it with dine-atl's upstream lines only, so the audit's `written-hit` is what finds a copy of the old dine file. No lane may rewrite `tools/cleanroom/`.
- **Java outside dine-atl's four jars** (`apps/`, tests): `create` stops with "no class of it in the build". Supply such a file with `--overlay`.

### Equal lines

A new file always shares lines with the old one. `similarity.py` sorts them: `generated`, `aosp`, `declaration` and `spec` are accepted. `ours` and `other` need an eye:
- one forced API call, macro or idiom, and the audit shows no leak: accept, and list it in the lane's report;
- logic, or several lines in the old order: back to the author, as a contract;
- unsure: a fresh agent with `equal-lines-review.md`, before anybody asks the user.

A line count doesn't show an order that was carried over. `runs.py` does, at the end of the run.

### Second turns and conflicts

- **Before every `resume`** save what the author has: `cp -a ../dine-rooms/LANE/dine-atl O/LANE.turn1` (`turn2` before the third turn, never into a folder that exists; the lane's repo, and any other it changed).
- After the turn, `diff -rq -x .git -x generated_headers O/LANE.turn1 ../dine-rooms/LANE/dine-atl` lists what the turn changed. Only in the room: copy it here. Only in the saved copy: delete it here. Different:
  `git merge-file <file here> <saved file> <room's file>`, which writes into the file here and keeps joins and other lanes' edits. A binary file is copied.
- Don't use `merge.py` or `place.py --apply` for this: their base is the room's first commit, so an edit that the later turn took back would stay, and joins in the lane's own files would go.
- `merge.py` is for a first placing into a checkout that changed since `create`: it merges edits both sides made and lists by entry, where `place.py` leaves a file with conflicts out.
- Conflicts stay marked in the file. In code of a clean author they are resolved by that author or a join agent, in lists by the integrator.
- A room edits another lane's file by the base of its own room. Name the files to leave out: `merge.py LANE EXCLUDE_FILE`, one path per line.

### A leak in the audit

`output-hit`: a tool showed the author an old line. Find out where it came from, close it (`absent`, `hidden`, the note), commit, and destroy the room after archiving it. A fresh author starts; the old author's files aren't used. `written-hit` without an earlier sight is
the equal-lines case. `unguarded-input` and `foreign-message` mean that the guard or the run's isolation failed: prove the room again.

## State and limits

- MAIN keeps `out/cleanroom/<run>/state.md`, each integrator `<name>-state.md` beside it: the user's words, phase and message files per lane, open questions, decisions taken for the user, accepted lines, owed checks. It is written for a stranger who has nothing else.
- Tell other sessions not to message an author. `claude -p` sessions can't be reached from outside, and only the integrator resumes them.
- At a usage limit wait for the reset. The room and the session id survive: `resume` goes on.
- Agents asked to attack security code may be stopped by the model's safeguards. Ask for a correctness review against written requirements.

## Closing a run

1. Commit, then `T/inventory.py --out O/inventory` (it reads commits, needs about 1.2 GB and the network), `T/equal_lines.py O/inventory dine-atl` and `T/runs.py HEAD`, in this order: each reads the one before. A fresh agent
   reads what is left (`equal-lines-review.md`).
2. Our own files: `screen.py` and `derived-review.md` for files that our commits added while they cut upstream's. Leave out files that came from a room.
3. Rebuild everything from nothing, the whole gate, the phone pass, a release build with its bundle check.
4. `SPDX-License-Identifier: MIT` on files wholly ours, notices, `licensing/`, both forks' READMEs. A change of a license text waits for the user.
5. Archive and destroy every room. Transcripts under `~/.claude/projects` are deleted after 30 days and `out/` is on this PC only: keep a copy of both elsewhere.
6. The log, when the user wants one. `log.toml` in the run's folder names the reports, lanes, agents and withheld sessions (docstring of `log_build.py`). `T/log_build.py STAGE`, `T/log_anonymize.py STAGE/<run>-log DST`, then
   `T/log_index.py STAGE DST`: files at the top of the log folder aren't copied by the second, and the third writes its tables there. Read the session names in `withheld.tsv` by hand. `log_anonymize.py` needs `out/cleanroom/private-patterns.toml` (gitignored), refuses to run without it, and exits 1 when a private pattern is left in `DST`. A log quotes old code: `create` removes
   `licensing/reimplementation-logs/` from each room.
7. Trackers, the plan to `notes/done/`, its row in `notes/README.md`. **Last,** delete `run.toml`: the scripts above read it, and while it stands the run is active.

## Scripts

| Script | Does |
|---|---|
| `lanetable.py [LANE]` | the active run, its lanes; with a lane its repo, options and files |
| `lanes.py create, run, author, resume, scan, destroy` | rooms and their author sessions |
| `probe.py ROOM [--control]` | proves that a room is closed |
| `guard.py`, `cleanroom.py`, `room.py`, `classfile.py`, `compiled.py` | parts of the above: web rules, line matching, the copied tree, class files, compiled copies |
| `slots.py run [--all] -- COMMAND` | suite slots for the whole machine |
| `skeleton.py --lane LANE --out DIR` | what other files use of the lane's files, without bodies |
| `private_names.py --lane LANE` | names of the old files that a room must not show |
| `facts.py LANE` | fact sheet for the spec writer; dine-atl only |
| `spec_check.py [LANE...]` | old lines, private names, old wording, unknown tickets and files in specs |
| `fingerprints.py --lane LANE FILE...` | old lines in a text that an author will read |
| `seams.py [--check]` | copies `## Seam:` sections into the users' specs |
| `near_copies.py` | near copies of the lanes' files in the shared folders; takes minutes |
| `fetch_aosp.py PROJECT TAG PATH...` | AOSP files into `out/aosp` |
| `brief.sh LANE NOTES_FILE` | the author's first message, to stdout |
| `audit.py --lane LANE [--show]` | leaks and unguarded calls in a room's transcripts |
| `similarity.py --lane LANE [FILE...]` | the new files' lines that upstream also has, by class |
| `place.py LANE [--apply]` | lists what a room changed; takes the first turn into the checkout |
| `merge.py LANE [EXCLUDE_FILE]` | a first placing into a checkout that changed since `create` |
| `apidiff.py OLD.jar NEW.jar --lane LANE` | public members that are gone |
| `gate.sh DIR [no-runtime]`, `phone.sh DIR [no-install]` | the whole Linux gate, the phone pass; exit codes in `DIR/summary` |
| `stats.py LANE` | an author's time, tokens, slot waits, cost |
| `archive.py LANE` | keeps the evidence of a room in `out/cleanroom/<run>/<lane>/` |
| `aosp_swap.py plan, apply, undo, rows` | replaces Java files by AOSP's own where they fit |
| `inventory.py --out DIR` | who wrote the lines of every file of dine-atl; GPL headers in dine-art |
| `cut_lanes.py INVENTORY_TSV` | `lanes.tsv` from the inventory and `[[rules]]` |
| `equal_lines.py DIR TREE` | after a run: equal lines by class |
| `runs.py REV` | after a run: equal lines in a row or in upstream's order |
| `screen.py LIST OUT` | share of each function's token runs that upstream also has |
| `log_build.py`, `log_index.py`, `log_anonymize.py` | the public log of a run |

## Traps

**Room**
- Never run the host's git on a room's own `.git`: its author can write the config, which names programs. Use the copy in `../dine-rooms/.state/<lane>/git/`; the docstring of `lanes.py` has the command.
- Uncommitted edits of `tools/cleanroom/` don't reach a room that exists: it uses the copy made at `create`.
- `lanes.py scan` also counts what the author built: compare the files' times with the start of the session.
- The CLI's sandbox leaves empty `.claude` directories; in a folder of tests one counts as a test. Don't copy them.
- A room tracks what the real repo ignores (meson's downloads), which hides a missing `.gitignore` line from an author.
- `HIDDEN`, `SHARED`, `ROOM_EDITS` in `lanes.py` and `room.py` are facts about the repos. `create` stops when a text of `ROOM_EDITS` changed: adapt the entry.

**Builds**
- Files copied with their old mtime aren't rebuilt, and a whole gate then runs on old code. Use `cp` without `-p`, and look for a changed method in the jar (extract the class, then `javap`).
- Never two Linux ATL builds at once, and no Linux build during a phone pass. After any Linux ATL build run `tools/dine ios build-atl`; after `linux build art`, all ATL builds.
- Two lanes add to the same `meson.build`, `jni_calls.list` and expectation lists. `merge.py` merges the lists by entry.

**Suites**
- Start them from bash: zsh runs `&` jobs at nice 5, which a priority test sees.
- In the checkout suites don't wait for a slot by themselves; `gate.sh` takes slots. `slots.py run --all -- COMMAND` waits for all of them.
- `framework -f` takes suite names, no classes. `--update-expectations` adds no new tests in a filtered run.
- Two sides of a contract that both changed fail only in the merged tree.

**Phone**
- `ios run` or an app start removes a black window. `test runtime --ios` refuses while the debug server is attached: `tools/dine dbg detach`.
- After a release build run the dev `ios build-atl` before the next dev `ios run`.

## Numbers

From the lanes of the finished run (`notes/done/parallel-run.md`), 651 to 1,438 old lines each: 2 or 3 author turns, 88 to 239 minutes of author time and $15 to $49 at API prices per lane, 8 to 21 minutes per 100 old lines. A phone pass took about 18 minutes.
A room takes about 1 GB, the folders all rooms share about 20 GB. The machine has 3 suite slots.

## Known limits

- A model may have old code in its training data. Nobody can control that; the similarity check is the only answer.
- An author sees the other lanes' old files, which may use the same style and helpers.
- Web rules open whole hosts, so a host with a mirror of the old code (`github.com`) stays closed.
- The audit finds lines, unwrapped from the usual tool output. Encoded or re-split text passes it.
- A join agent is held by its prompt only.
- **Not run as they stand here:** the scripts were changed after the finished run so that run data comes from `run.toml`. Unit tests cover the changes; no real room, no probe and no full log was made with them. The probe rooms above are the first real use.
