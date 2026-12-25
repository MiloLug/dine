<!-- SPDX-License-Identifier: MIT -->
# GPL purge 1: the record

Evidence of how upstream ATL's GPL code in dine-atl, and upstream code without a license in dine-art, was replaced from 2026-12-17 to
2026-12-25. It covers every round of that work. Which files were written this way: `result/inventory.md`, "Done in the clean room". Nobody
with legal training has reviewed it.

| Where | What |
|---|---|
| `index.tsv` | one row per author-side session: room, spec, commits, models, times (UTC), subagents, id, SHA-256 |
| `withheld.tsv` | the sessions of the other side, which read upstream's code: not in the archive, only named and hashed. `subagents_sha256` is the hash of a `sha256sum` list of its subagents' files, by name |
| `gpl-purge-log-public.tar.xz` | the logs with personal data taken out (git-lfs) |
| `archive.sha256` | hashes of that archive and of `gpl-purge-log.tar.xz`, the raw logs, which are not published |
| `method/` | how it was done: the serial run (`ATL-clean-18-12-26.md`, `clean-room-run.md`), the parallel run (`parallel-run.md`, `lanes.tsv`: which file was in which lane), the briefs for spec writers and authors |
| `specs/` | what the authors got instead of the old code: `areas.md` and `C2` to `C12` of the serial run, `L0` to `L12`, `A`, `D`, `P11`, `S`, `T`, `W` and `Z` of the parallel one, and those of 2026-12-17. `session-17-12-26-findings-4-5-clean-room.md` is notes of a spec writer, not given to an author as it stands |
| `result/` | `inventory.md` (scope, decisions, what was replaced and what is left), `license-list.md` (what is under which license, with the open risks), `equal-lines.tsv` (each line that still equals upstream's, with its class), and lists of files |
| `GPL-3.0.txt` | the license of upstream ATL's code that the logs, `specs/`, `method/` and `equal-lines.tsv` quote. It covers nothing else here |

Quoted code keeps its own license; the MIT mark on this file doesn't cover it. Upstream ATL's is under the GPL version 3. Other GPL code in the logs,
such as OpenJDK's version 2, keeps the version that its header names, and AOSP's and other libraries' code keeps theirs.

`method/`, `specs/` and `result/` are copies as of 2026-12-25, with the text as it was. Only the home folder in `specs/natives-spec.md` is cut, and
`license-list.md` has a note on top. So they name each other by their old places: `notes/GPL-purge/rewrite/<X>.md`, `../rewrite/<X>.md` and the
other specs are in `specs/`, `notes/GPL-purge/README.md` is `result/inventory.md`, the run's documents and `../done/ATL-clean-18-12-26.md` are in
`method/`, `licensing-future.md` is `licensing/app-store.md`, and dine-atl's `doc/AOSP.md` is its `licensing/AOSP.md`. Codes like `:=GPL-parallel::P2=:` name tasks and
tickets of the project's working notes, which aren't needed here.

The copies also name files that aren't here: `inventory.py` and `lanes.py` (scripts of the working notes), `java-hotspots.tsv`, and the lists and
folders under `out/cleanroom/`, which are on Lia Va's PC only. The archive is made from `out/cleanroom/transcripts/`, with
the changes named below.

## In the archive

| Folder | What |
|---|---|
| `lanes/<lane>/` | the parallel run's rooms: `projects/` (sessions, subagents, saved tool output), `messages/` (what the author was sent and answered), `result.md`, `sets/` (hashes of the old lines the audit looks for) |
| `lanes/{D,P11,S,W,Z}/` | also the room's settings, the list of files it lacked (`left-out.txt`), what the author wrote (`written/`) and `room-base/` |
| `lanes/{A,T,L0..L12}/reconstructed/` | the room's tools, spec and settings, computed later from git, not saved when the room stood; its `README.md` says how |
| `before-the-parallel-run/` | the serial run's room (`dine-clean`) and the four small rooms of 2026-12-17; `isolation/` has the commands that closed three of them, copied out of the withheld sessions `86a9ea27` and `e6d99a0b` |
| `agents-in-the-checkout/` | four clean authors that ran as agents of a withheld session: see below |
| `probes/` | the isolation test of a room, and its control with a hole made on purpose |
| `reports/` | final reports, the license list, the lines that still equal upstream's |
| `SHA256SUMS` | every file above |
| `ORIGINAL-SHA256SUMS` | public archive only: the same list for the raw logs |

In the raw archive the session files are the originals, byte for byte. Only the git copies of five rooms were replaced, by `room-base/<repo>/`: the commit, its file list, and
`blobs/` with the files that no pushed branch of ours has. All 15 trees were rebuilt from these and have the hash that their commit names.

## What the public archive lacks

`anonymize.py` made it from the raw one; the script isn't in git.
- **Replaced:** the user's email address, login and Windows account names, the PC's and the phone's name, the phone's id, the developer team's id,
  account and organization ids, ids of sessions on claude.ai, names of SSH keys, folder names of unrelated projects, passwords of the sandbox's local proxy.
- **Removed, with a mark in place:** lists of the PC's other sessions, screenshots, every run of 400 or more base64 or hex characters (the mark has the SHA-256
  of the removed text), the encrypted signatures of the model's reasoning.
- **Removed without a mark:** Claude Code's own records: copies of requests to the model and of tool calls that the log has anyway, its system prompt, its
  lists of tools, agents and skills.
- Everything else is as it was: messages, commands, their output, edits, times and request ids. JSON is written anew, so spacing may differ.
- `index.tsv` has the hashes of the raw sessions. Whoever has to check a change can ask Lia Va for the raw archive.
- The tree check above works for 12 of the 15 trees: seven files in `room-base/dine/blobs/` of lanes D, P11 and S named the login. `commit.txt` has the
  replaced address, so a commit's own hash can't be computed from it.

## The method, and where it is written down

- Rules and guards: `result/inventory.md` ("Clean room"), `method/clean-room-run.md` (serial run), `method/parallel-run.md` (parallel run).
- What each author was told: `method/author-brief.md`, `specs/`; for the rooms of 2026-12-17 `jni-calls-spec.md`, `java-jar-spec.md`,
  `natives-spec.md` and `ndk-stubs-spec.md` there.
- The room's scripts: `tools/cleanroom/`; those of the serial run are in git at `1543fe4`.

## What it does not prove

- **The session logs cover only the files written by clean authors.** The other files of ours in dine-atl come from normal sessions, written with upstream's code at hand.
  Readers compared 270 of those with it: 9 had derived functions and 10 were unsure, all rewritten since. A script alone compared the tests (526 code files).
  `result/license-list.md`, "Open risks", has more.
- An author in a room couldn't read the files it replaced, but could read other old files of the project. One idea crossed that way (`result/inventory.md`).
- Five authors had no closed room, only an instruction, and their transcripts are the evidence:
  - `jni-calls-room` (2026-12-17). Two messages of another session, about files of ours, reached it by mistake; they name such files, hold no code and don't say how
    the old layer works. Its transcript shows that it opened no file of dine or ATL. The user accepted the result as clean room on that day.
  - The four in `agents-in-the-checkout/`, with task texts from sessions that knew the old code. One joined the edits of several lanes in a folder with
    clean files only; the folder is deleted, the task text is in its transcript. Three fixed defects in the checkout itself, where the old code is in
    git's history.
- The other three rooms of 2026-12-17 hid listed folders only (dine, transcripts, plans, scratch files). The network and an alias of the whole disk,
  `/mnt/wslg/distro`, stayed reachable. Their transcripts name neither the alias nor a host of upstream's code in a tool call.
- Authors got feedback while they worked from sessions that had read upstream's code: test results and reviews, meant to hold nothing of the old text. What was
  sent is in `messages/` and in the session files.
- Such sessions also changed delivered files in places: they merged lanes, corrected an include, and changed a test's constants and imports.
- The audits flagged lines (`output-hit`, `written-hit` in `messages/*.audit`). Our own sessions judged them to be AOSP's lines or common calls; nobody independent did.
- In the serial run the old files lay in the room, unreadable and with their lines cut from tool output. Ways past that cut were found and closed while it
  ran; others were known and accepted (`method/clean-room-run.md`, "Gaps the probe leaves open" and "The dirty operator"). Its room, its per-area checks and its orchestrator's files are deleted.
- The rooms of lanes A, T and L0 to L12 are deleted, and no copy of their file lists was saved.
- The sessions that wrote the specs, placed the files and reviewed them had read upstream's code.
- The models' training data may contain upstream's code.
- The hashes were made on 2026-12-25 by us. They show that the logs haven't changed since they were published, not when the logs were written.

## Checking

```sh
sha256sum --ignore-missing -c archive.sha256
tar xf gpl-purge-log-public.tar.xz && cd gpl-purge-log && sha256sum --quiet -c SHA256SUMS
```

`xz` needs about 800 MB of memory for it. A session of `withheld.tsv` may have grown since: compare the hash of its first `bytes` bytes.
