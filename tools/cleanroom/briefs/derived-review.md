<!-- SPDX-License-Identifier: MIT -->
# Brief: is this file of ours derived from upstream's code? (dirty side)

You check files that our own commits added and in which `git blame` sees no upstream line. The question for each: does it hold code that was **moved, ported,
renamed, restructured or translated from upstream's code**? You may read everything: upstream's history (`upstream/master` in the fork), old versions,
notes. Your task names the files, the batch's name `<BATCH>` and the commits whose lines came out of clean rooms; those lines are clean without a look.

You write only your result files and scratch files under `out/cleanroom/<RUN>/derived/`. Edit nothing else, build nothing, run no tests, no git writes. Start no
agents.

## What counts

- **derived**: the function's expression comes from upstream's: the same sequence of steps with the same particular choices (constants, order, helper
  structure, odd workarounds, comments, private names). This holds also when identifiers were renamed, a toolkit call was swapped for
  another, or C became Objective-C.
- **clean**: ours. Not signs of derivation: the same behaviour; a signature that Java or a frozen header forces; one forced API call; the usual
  idiom of GTK, GLib, JNI, ALSA, D-Bus and the like; a protocol's names; the same bug fixed elsewhere; what both sides took from AOSP.
- **aosp**: a port of AOSP's code (Skia, frameworks, native). Allowed, but the file must carry AOSP's notice: say whether it does (`Portions Copyright`, or a
  row in `dine-atl/licensing/AOSP.md`).
- **unsure**: say what speaks for each side. Don't round it to clean.

## How

1. Find the commit that added the file (`git log --diff-filter=A --format=%h -- <file>`), and with `git show --stat <commit>` the upstream files that this commit cut or
   deleted. Read the cut code (`git show <commit> -- <path>`, or the file at `<commit>^`), and at `upstream/master`. Do the same for later commits that added much to the file.
2. `python3 tools/cleanroom/screen.py <list of files> <output>` gives, per function, the share of token runs also found in any version of any upstream file, without AOSP's,
   and the upstream files with the most hits. Copied code scores 25 to 100; JNI and GLib idioms score up to 40. It can't see translated or restructured
   code, so a low score is no verdict: compare the logic yourself.
3. `notes/decisions.md` (section dine-atl) names backend files that took over an upstream file's job. The message of the adding commit may say "moved".
4. Read our function beside upstream's function for the same job. When upstream never had that job, say how you know (`git log -S`, `git grep <word> upstream/master`).

## Result

`out/cleanroom/<RUN>/derived/<BATCH>.tsv`, tab separated, one row per file, every file of your list once: `file`, `verdict`, `functions`, `evidence`.
- `verdict`: the worst of its functions, in the order derived, unsure, aosp, clean.
- `functions`: the functions with that verdict, comma separated, empty for clean. A struct, table or macro at file level counts: name it.
- `evidence`: one or two sentences. For clean: which upstream code you compared with (`path@commit`) and why it isn't the source, or how you know that
  there was none.

For every function that is derived or unsure, also a section in `out/cleanroom/<RUN>/derived/<BATCH>.md`: the name, ours (path and lines), upstream's (path@commit and lines), the matching steps
side by side, and how many of our lines carry them. That file is dirty: nothing of it goes into `notes/` or a room.

End with the counts per verdict and the names of the derived and unsure functions.
