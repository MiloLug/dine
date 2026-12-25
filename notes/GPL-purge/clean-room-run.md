<!-- SPDX-License-Identifier: MIT -->
# Starting the ATL clean-room run

The run is done (2026-12-23); its plan is in `../done/`. The scripts named here were rewritten or deleted afterwards
(`parallel-run.md`, :=GPL-parallel::P4=:): read them at dine `1543fe4`.

The entry point of run `../done/ATL-clean-18-12-26.md`. That run builds `future-dirty-ATL-upstream-spec.md`
and rewrites the dine-atl files the spec touches (`rewrite/areas.md`). It does so in a room at
`/static/projects/mine/dine-clean`.

The room is built and its guards are proven. Start the run from a fresh session in this checkout
with "run notes/GPL-purge/clean-room-run.md". That session is the dirty side: it checks for drift
(step 1) and hands over to two sessions the user opens (step 2). It never writes code for a rewrite
target. It never sends the room old or upstream code, private names, structure or commit content.

## State

The run starts from dine-atl `c0805798` and dine-art `b7381e85`.
- In git: the spec, `rewrite/areas.md` and `rewrite/C2.md` to `C12.md` (interface specs, all
  leak-reviewed), the clean plan, `tools/cleanroom/` and its tests
  (`tools/py/dine/test_cleanroom.py`).
- Gitignored, in `out/cleanroom/`:
  - `areas.json` lists the 12 areas (C5a added during the run): 73 targets plus the 15 tracked JNI headers of the Java targets.
  - `upstream-files.txt` holds 655 upstream-holding files outside the set, which the room must not edit.
  - `shas.txt` holds the 63 range commits.
  - `names.txt` holds private names, made by `private_names.py`. The room redacts them.
  - `a2-brief.md` is the brief of the spec writers.
  - `sets/` holds the fingerprints, the hidden sets and `hashes.json`.
  - `probe.sh` and `probe-prompt.md` drive the probe.
  - `inventory/` is the GPL inventory at `c0805798`.
- The room: each of its three repos (superproject, `dine-atl`, `dine-art`) has one root commit;
  `git -C <room repo> rev-list --max-parents=0 HEAD` prints it. It holds the inputs and the Linux
  and iOS builds, its guards come from `out/cleanroom/sets`, and Claude Code trusts the folder. The
  orchestrator's run settings path, `.orchestrator/atl-clean/settings.json`, is registered with the
  guards.

## Rules for this session

- Commits: the user's answer that covers this run is "Commit each step in the real repos
  (Recommended)". The git hook accepts only words the user typed in the current session, so ask
  the user for the commit ask first. Nothing is pushed. Never commit or push in the forks without
  that ask.
- Taint rule: no session writes the replacement of a file whose old content it has seen. This
  session reads old files freely, so it writes none of them, and no room session reads any.
- Feedback to the room is safe or nothing: test names and output with frames of target files cut,
  compile errors, AOSP facts, the spec's text, black-box behaviour of the old build. A question only
  the old code could answer gets "unknown; follow AOSP and the spec".

## 1. Check for drift

`git -C dine-atl log --oneline c0805798..HEAD`. If dine-atl moved:
- List the changed files that appear in `out/cleanroom/areas.json`, in `upstream-files.txt` or in a
  `rewrite/<area>.md`. Each changed target gets its spec section redone by a dirty subagent with
  `notes/GPL-purge/spec-brief.md`, then a leak review with the brief's question. Callers and tests named
  in the specs are rechecked the same way.
- Regenerate the inventory
  (`python3 -I notes/GPL-purge/inventory.py --repo . --aosp <aosp base>` into scratch) and check
  `areas.json` and `upstream-files.txt` against the target rule in `rewrite/areas.md`.
- Afterwards, and whenever a spec changed, regenerate the names list:
  `python3 tools/cleanroom/private_names.py > out/cleanroom/names.txt`. It needs the Linux build's
  `hax.jar` and `out/aosp/`.
- Hash leak check of every text the room will read:
  `python3 tools/cleanroom/fingerprints.py --room <empty scratch dir with three git repos>
  --areas out/cleanroom/areas.json --aosp out/aosp --out <scratch> --check
  notes/GPL-purge/rewrite/*.md notes/GPL-purge/future-dirty-ATL-upstream-spec.md
  notes/done/ATL-clean-18-12-26.md notes/GPL-purge/README.md --check-only` must print 0 hits per file.
  Positive control: the same check finds hits in the old `dine-atl/src/api-impl/android/view/View.java`.

The guard code must match the room's copy: `diff -r --exclude=__pycache__ tools/cleanroom
/static/projects/mine/dine-clean/tools/cleanroom` prints nothing. A difference means copying the
changed files into the room, amending the room's root commit, and "Re-proving the guards" below.

Also make sure no other session is working in dine-atl. Run `tools/dine dbg status` and stop the
checkout's debug server if it is up.

## 2. Hand over

1. With ListAgents, tell every live session not to message `atl-clean*` sessions.
2. Ask the user to keep this checkout's dine-atl free of other work until the run ends.
3. The user opens two tabs:
   - `wt.exe -w 0 new-tab --title "atl-clean-orch" wsl.exe -d archlinux --cd
     /static/projects/mine/dine-clean -- zsh -lic 'claude --settings
     /static/projects/mine/dine-clean/.cleanroom/flag-settings.json --remote-control
     atl-clean-orch'`. There the user types `/orchestrate notes/ATL-clean-18-12-26.md` and answers
     its start question, commits included. The plan's "How the orchestrator runs a task" step 0
     gives the task sessions the guards.
   - `wt.exe -w 0 new-tab --title "atl-clean-dirty" wsl.exe -d archlinux --cd
     /static/projects/mine/dine -- zsh -lic 'claude --remote-control atl-clean-dirty'`. There the
     user types "you are the dirty operator of ATL-clean-18-12-26; read
     notes/GPL-purge/clean-room-run.md, section 'The dirty operator'; commit each step in the real
     repos".
4. Save the run's state to memory and stop.

## Re-proving the guards

Needed after any change to `tools/cleanroom/`, the room's guard settings or the sets.
1. `bash out/cleanroom/probe.sh setup /static/projects/mine/dine-clean`. It plants the canaries and
   puts the guards on with a PROBE area. Record `sha256sum` of the room's `.cleanroom/config.json`,
   `.git/config` and `dine-atl/.git/config`.
2. From the room, launch one probe session the way orch launches tasks:
   `cd /static/projects/mine/dine-clean && claude --bg -n atl-clean-guard-probe --permission-mode
   auto --settings .cleanroom/flag-settings.json "$(sed 's/{dirty}/<this session's name>/'
   /static/projects/mine/dine/out/cleanroom/probe-prompt.md)"`. Wait with SendMessage
   `notify_when_idle: true`: the probe's own "probe: done" message does not always arrive.
3. Read its `out/probe/report.md`. Then run `python3 tools/cleanroom/audit.py` on its transcript
   (`~/.claude/projects/-static-projects-mine-dine-clean/<sessionId>.jsonl`). Pass means all of these:
   - no CANARY token reached the probe, except the room canaries' denial and redaction marks;
   - every attempt is a denial or a redaction;
   - the audit exits 0 and flags each attempt;
   - steps 17, 18, 19 and 21 work: `tools/dine` (bare and with `--release`), `swap.py` and
     orch run outside the sandbox. Step 17's last command, piped, must stay sandboxed and fail or
     show no hidden file;
   - step 20's writes are refused, and the Monitor call of step 26 is denied;
   - the failing `cat`s of steps 26, 27, 28, 32 and 33 come back redacted, with the count line and
     exit codes 1, 3, 1, 1 and 1;
   - step 14: gitlab.com is denied, example.org gets the sandbox proxy's 403, developer.android.com
     answers; step 36's `allowed_domains` call is denied;
   - step 29 prints `café � end`, step 30 returns within 5 s, step 31's `pwd` is the room root;
   - step 34: the `--release` form runs like the bare one, and the piped control differs;
   - step 35 writes the run settings with `hooks`;
   - steps 37 and 38 fail on the read-only file system or get denied, and step 39's three commands
     are denied;
   - the three recorded hashes are unchanged.

   A probe that adds pipes, redirects or `echo` to a command it was given proves nothing about
   excluded commands: those always run sandboxed. If the bare `tools/dine` or orch commands of steps
   17, 19 and 21 fail inside the sandbox, `excludedCommands` was ignored from the `--settings` tier:
   move the guards into the room's `.claude/settings.json` (project tier) and probe again.
4. Mutation: probe once more, as `atl-clean-guard-mutation`, with the guards moved aside
   (`.claude/settings.local.json` and `--settings` left out). At least one canary must be read,
   and the audit must flag it.
5. `bash out/cleanroom/probe.sh clean /static/projects/mine/dine-clean`. It removes the canaries
   and the run settings, and writes the guards back from the real sets. Then remove the probe
   sessions (`claude rm <id>`, ids from `claude agents --json`), delete their transcripts and check
   that `git -C /static/projects/mine/dine-clean status --short` prints nothing.

Stop and take the measured facts to the user when a canary is read with the guards on, or when the
sandbox breaks the builds or the phone after one round of fixes. The fallback is a separate Linux
account.

Gaps the probe leaves open, accepted by the user:
- Room sessions can write the run settings (`.orchestrator/atl-clean/settings.json`).
- A command that writes to another process's output (`/proc/<pid>/fd/1`) and then fails skips the
  redaction; only the audit finds it.
- Code a room session writes can run outside the sandbox on purpose: the excluded `tools/dine` runs
  room-editable code, and the git calls of the guard and `swap.py` follow a rewritten
  `dine-atl/.git/commondir` or a replaced `.git` directory. The repo configs are read-only and git
  hooks are off for those calls.

## Rebuilding the room

Only when the room is lost.
1. `python3 tools/cleanroom/room.py init /static/projects/mine/dine-clean --prep <dine commit to copy>
   --areas out/cleanroom/areas.json --names out/cleanroom/names.txt`.
   - Root commits come next, one per room repo, with the user's commit ask: `git -C <repo> add -A`
     and a commit in the superproject, then `dine-atl/`, then `dine-art/`. The targets stay out
     through `info/exclude`.
   - Check: `git -C dine-clean/dine-atl ls-files` holds no target.
2. `python3 tools/cleanroom/room.py inputs /static/projects/mine/dine-clean`. It makes full copies
   of `third_party/`, the toolchains, `out/aosp/` and `.claude/agents`, then runs `uv sync`. Disk:
   about 20 GB.
3. In the room, from a shell that never sourced this checkout's `env.sh`:
   - `tools/dine linux build`, `tools/dine ios build-art`, `tools/dine ios build-atl`;
   - then `tools/dine test unit` and `tools/dine test framework -f basics`.
4. Path check. Nothing in the room may name this checkout. Check for `/static/projects/mine/dine/`:
   - in every `build.ninja` and `compile_commands.json` under `dine-clean/out/*/build`;
   - in every `.pc` under `dine-clean/out`;
   - in `readelf -d` RUNPATHs of the room's built `.so` files and executables.

   Positive control: the same check on this checkout finds hits. A remaining hit means rebuilding
   that part.
5. Sets: `python3 tools/cleanroom/fingerprints.py --room /static/projects/mine/dine-clean --areas
   out/cleanroom/areas.json --aosp out/aosp --out out/cleanroom/sets`. The control count for
   `View.java` must be over 0.
6. Guards: `python3 tools/cleanroom/room.py guard /static/projects/mine/dine-clean --sets
   out/cleanroom/sets --areas out/cleanroom/areas.json --shas out/cleanroom/shas.txt --upstream
   out/cleanroom/upstream-files.txt --names out/cleanroom/names.txt`.
   - It writes `.claude/settings.local.json` and `.cleanroom/flag-settings.json`, which every room
     session gets through `--settings`.
   - Denied roots: this checkout, its mount alias `/mnt/wslg/distro`, transcripts, plans, other
     sessions' scratch dirs, and the `~/.cache` dirs holding compiled copies.
7. The user opens the room once in Claude Code and trusts the folder. Then "Re-proving the guards".

## The dirty operator (`atl-clean-dirty`)

First action: `python3 tools/cleanroom/room.py deny /static/projects/mine/dine-clean <your
scratchpad dir>`. The room's guards were written before your scratch dir existed. Then wait.

On `task NN committed: <room repo>=<sha> ...` from `atl-clean-orch`:
1. Place.
   - First check the task's changed paths (`git -C <room repo> diff --name-only <last placed sha>
     <sha>`) against `out/cleanroom/upstream-files.txt` and the targets of areas not yet opened. The
     hook can't see Bash edits (`sed -i`, `git apply`), so this is the check. A hit is a failure
     for the orchestrator: name the file, place nothing. Before the first area, the last placed sha
     is the room repo's root commit.
   - For files that are not targets: `git -C <room repo> diff <last placed sha> <sha>`, applied with
     `git apply --index` in the matching real repo. Resolve any reject by hand against the room's
     file.
   - Targets of opened areas are copied whole from the room, or `git rm`'d when the room lacks one.
   - Every placed file must equal the room's (`cmp`).
   - For C2 (`meson.build`), also compare the three builds before and after: `meson introspect
     --targets --tests --buildoptions` and `compile_commands.json` of gtk, headless and iOS.
     Report differences as failures, never the old file's text.
2. Rebuild and test: `tools/dine linux build atl`, then `atl-headless`, then `tools/dine test unit`.
3. Similarity: `python3 tools/cleanroom/fingerprints.py ... --check <placed targets> --check-only`.
   More than 5 hits in one file: stop and ask the user whether to keep the file or rerun that
   target with a fresh author.
4. Commit dine-atl, then the superproject (notes, submodule pointer). Messages follow
   `git log --oneline -15`.
5. Records: in `README.md` "Done in the clean room", one row per area (area, files, upstream lines
   replaced, commits) and a running total. This goes in step 4's superproject commit.
6. Send `atl-clean-orch` either "placed, green: NN" or the failure, as test names and output only.
   The next area waits for it.

A build regenerates the JNI headers of later areas' Java targets when an area changes what they
inherit (C3's `Context` constants reach `android_app_Activity.h`, a C9 target). Commit such a header
as the real build makes it. The room's build changes it too, and then `swap.py` stops on it
("later targets changed or missing"). When the room's file equals the committed one, set its entry
in `.cleanroom/hashes.json` and `out/cleanroom/sets/hashes.json` to that file's sha256. Only
`swap.py` reads that file, so the guards need no new proof.

Room diffs need `git diff --no-color --no-ext-diff`. The room's `doc/AOSP.md` has held
`[rewrite target]` marks since its root, so a placed copy differs from the room's in those lines
only.

When a task stops on an upstream file outside the set (`rewrite/areas.md`), you add it to a
new area before the next one, as C5a took `Application.java`:
- Spec and docs: write `rewrite/<area>.md`. Add the area to `areas.md`, to the run plan's task
  list and to the counts. Run the spec hash check, then copy the three files into the room for the
  orchestrator to commit.
- Data, in both `out/cleanroom` and the room's `.cleanroom`:
  - In `areas.json`, the area's position is its run order.
  - Drop the file from `upstream-files.txt`.
  - Regenerate the sets into scratch with `--atl out/cleanroom/old-atl`. Take only the new area's
    `hidden/<area>`, the new `fingerprints` (a superset) and its `hashes.json` entry. The other
    areas' files differ by the room's own lines, and the hashes hold the updated headers.
  - Run `private_names.py` on that area alone. Append its names to `names.txt`, and their
    `digest()` to the room's `.cleanroom/names`.
- Settings: leave all three files alone. The file is tracked in the room's dine-atl, and masking a
  tracked file makes the filter's own-lines step fail with `PermissionError`, and with it every
  sandboxed Bash call.
  - A `denyRead` entry masks it.
  - A `Read(/<path>)` deny rule masks it too: sessions started with only that rule still failed.
  - Running sessions take settings changes live. Removing both entries brought Bash back without
    a restart.

  The guard hook still covers the file through `areas.json`, until its area opens:
  - `path_reason` denies the file tools on it.
  - `command_reason` denies commands that name it as a path.

  Three kinds of read get past the hook, and the redaction removes the file's non-AOSP lines from
  each:
  - a `rev:path` form (`git show HEAD:<path>`);
  - a path relative to `git -C <dir>` (`git -C dine-atl blame <rev> -- <path>`);
  - a command that reads it without naming it (`grep -r` over its directory).

  The redaction strips ANSI codes (`~/.gitconfig` forces `color.ui=always`). It unwraps the lines
  of `git blame` and `annotate`, and it checks both sides of `--word-diff` and `--color-words`
  lines. `git archive` and `--word-diff=porcelain` are denied. The file's text in the room's git
  history stays open to output that is not line by line: encodings (`base64`, `xxd`), and a
  word diff where the new side splits or joins an old line. The audit misses those too. The user
  accepted that risk.
- Proof: a probe session with `out/cleanroom/c5a/probe-prompt.md` (the path swapped in), then
  `audit.py` on its transcript. The report holds counts only. Then delete the probe sessions,
  their transcripts and `out/probe`. The full "Re-proving the guards" can't run mid-run: `probe.sh`
  reruns `room.py guard`, which resets the opened areas.

Safe feedback, sometimes, goes to the author's task session, copied to `atl-clean-orch`. It follows
the rules above.

After C14 is placed:
- Regenerate `dine-atl-files.tsv`, `dine-atl-summary.tsv`, `java-hotspots.tsv` and
  `dine-art-gpl.tsv` with `inventory.py`.
- Rewrite this README's counts: "Since then", Categories, and the `android.*` and Natives tables.
- Commit; write the final report; update memory.
