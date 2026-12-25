<!-- SPDX-License-Identifier: MIT -->
# Brief: a lane's interface spec (dirty side)

You write `notes/GPL-purge/rewrite/<LANE>.md` in `/static/projects/mine/dine`: what the authors of one lane of
`parallel-run.md` need to know about its files that nothing else in their room tells them. The lane's files are the rows
of `lanes.tsv`; their paths are under `dine-atl/`. An author writes each file whole and never sees any part of the old one.

You may read the old files and anything else in the checkout. You edit nothing but your spec. No builds, no git writes, no
`git log`, `git show` or `git blame` on dine-atl: upstream's history is out of bounds. Start no agents.

## What the room holds

- The rest of our tree, with its callers, tests and notes. AOSP: `out/aosp/<release>` for 4.4.4, 5.1.1, 6.0.1, 7.1.2,
  8.1.0, 10 (`android-security-10.0.0_r75`), 11, 13, 15, 16 and 17 (`android-17.0.0_r2`), and `base-3d916f71`.
- A skeleton of each of your files (`tools/cleanroom/skeleton.py`): for Java, every public and protected member and every
  other member a file outside the lane uses, with its signature and constant value; for a C header, the prototypes, types
  and macros a file outside the lane uses. A macro with parameters shows its name and parameters only. A C source starts
  empty.

So the spec repeats no member list and no signature the skeleton has. It says what they mean to their callers.

## Per file

A heading with the path in backticks, then only the parts that have something to say:

- **What.** One line: what the file is for.
- **AOSP.** The counterpart's path when it is not the obvious one, and the newest release that serves as the model when
  17's can't (it needs a service, a native or a class we lack: name it). For a C file, the AOSP native file or the public
  NDK header that defines the interface. "none" when it is ours alone.
- **Contracts.** What callers rely on beyond AOSP's documented behaviour, or against it: results, side effects, order of
  calls, null and error cases, ownership of handles and references, who frees what, when an exception is thrown or left
  pending. Name the caller (file, function or method) or the test that relies on each.
- **Natives.** For Java: which C file defines them when it isn't obvious, and which builds (gtk, headless, iOS) lack them.
  For C: external names the skeleton doesn't show, since a C source starts empty: functions and globals that other files
  declare themselves (`extern` in a `.c`), with type and meaning, symbols apps look up in `libandroid`, and the meaning
  of every handle that crosses JNI. Name the lane on the other side.
- **Threads.** Which thread calls it, which one it must not block, what is per app (one process holds several apps).
- **Macros.** For a macro with parameters: what it evaluates to, whether it evaluates an argument once, its type.
- **Tests.** The suites and test names that cover it, and expected failures that name it.
- **Open entries.** The open tickets of `notes/bug-tracker.md` and `notes/general-todo.md` that cite the file, in the form
  `:=ns::ID=:`, each with what it means for the author: AOSP's behaviour fixes it, the author must not repeat the defect,
  or it stays open. Say where AOSP's behaviour is safe to take and where it isn't.
- **Current state, not required.** What the old build does that nobody relies on, when an author would otherwise wonder.
  Leave it out when AOSP answers the question.

A file that follows AOSP with nothing to add gets a row in one table, `| File | Model | Notes |`, not a section. Every
file of the lane is in the spec once, by its full path.

## Seams

The spec opens with 2 to 5 lines about the lane and a list of what other lanes use of it. What the skeleton declares and a
file outside the lane uses is frozen: the author keeps names, types and meaning, and puts wanted changes on the seam list
of the result file.

For each seam file named in your task, write a section `## Seam: <path>`, last in the spec, that stands on its own: the
meaning of each declared function, type and macro, ownership and lifetime of what it takes and returns, threads, NULL
handling, and what the lanes that use it rely on. Read their callers first. A script copies the section word for word into
the specs of those lanes, so it says "the owner" and "the users", names lanes by number, and refers to no other section.

## What must never be in the spec

- Code of the old file: statements, expressions, bodies, comments, log or error texts (a text a test or a caller matches
  is a contract: name the test), line numbers.
- Private names of the old file: fields, helpers, locals, static C functions, GObject types nobody outside uses. If
  the skeleton lacks a name and no file outside the lane has it, it does not belong in the spec.
- The old file's structure or algorithm: order of members, which helpers call which, the data structures it keeps. Say
  "keeps one per app", not the map and its key.
- An inventory of the old file: which functions it has, lacks, stubs or gets wrong, which host or AOSP call it makes. Say
  what the new file must offer and who needs it. The skeleton and the callers show the rest.
- An old comment in other words. A reason comes from a caller, a test, a platform's documentation or our notes.
- Upstream: its name for a thing, what it does or lacks, how our tree differs from it.

When a behaviour can't be stated without internals, state less: the author follows AOSP, and the tests decide.

## Truth

Every claim comes from the code you read, named by its caller or test. Mark what you infer without a caller or a run as
"unchecked". The fact sheet your task names is made by a script: it lists callers from the class files, natives, builds,
tests and tickets by name match. Trust its caller lists, check its ticket and test matches by reading them. "No other file
uses it" holds for our tree only: apps call every public member.

State facts in short plain sentences, wrapped at 120 columns. No history, no praise, no long dashes.

End your answer with the path, the number of files covered against the lane's rows, what you could not determine, and
questions that only the user can answer.
