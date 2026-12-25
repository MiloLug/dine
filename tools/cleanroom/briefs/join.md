<!-- SPDX-License-Identifier: MIT -->
# Brief: a join between finished lanes (clean side)

For edits that two lanes need at both ends. The integrator has seen old code and can't write them. Setup by the integrator:

1. A bare directory outside every checkout (`mktemp -d`), with only the files to edit and the headers they need, in their paths. Each is a file that a
   clean author wrote, our own, or AOSP's. No git repo in it, no notes, no file that still holds upstream's lines.
2. A `TASK.md` in it, as below. It has contracts only: no old text, names or structure.
3. A fresh `general-purpose` agent, never a fork: a fork has seen what you have seen. Its prompt is the last block.
4. Afterwards read its transcript: every path it opened is under that directory. Copy the files back with a new mtime, build, and have
   `reviewer` read the diff.

This arrangement rests on the agent keeping to its prompt; no namespace stops it. Bigger work gets a room and a lane of its own.

`TASK.md`:

```
# Joining edits

This directory holds a few files of <what they belong to, in one line>. They were written by several authors at the same time; <n> small joins
between them are missing. Work only in this directory: read nothing outside it, search no history and no other checkout, use no web. Nothing can be
built here; the compile happens elsewhere, so check names and signatures against the headers. Keep each file's style. A comment says only what
the code can't show, in one or two lines.

1. `<path>`: <what is missing, by contract: when it is called, what it answers, on which thread, what ends it>.

Report: per file what you changed, in one or two lines, and what you couldn't check.
```

The prompt:

```
Carry out <directory>/TASK.md. Everything you need is in that directory; use absolute paths. Don't read, grep or list anything outside it (no other
checkout, no git history, no web, no notes, no memory files): this is a clean-room arrangement, and a look at any other source tree makes the work
unusable. Don't build. Don't start other agents. No plan mode and no verdict line: the task is settled. End with the report that the task file asks for.
```
