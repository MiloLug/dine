> Copy of the list the user approved on 2026-12-25. The three patches it names weren't used: the same change was made with another layout, `licensing/` in each repo.

# Which file is under which license: for your approval

Commits: dine `ac4a592`, dine-atl `6127cd3a`, dine-art `e9c730ba`. No lawyer has read this.

"Ours" means one of two things. **Written in your normal sessions,** by you or by Claude, and committed under your name; those sessions could read
upstream's code. Or **written anew** by Claude sessions in a closed folder. Such an author could not read the files that it replaced. It could read other old
files of the project that weren't replaced yet, and the newer code around them.

## What you decide

**May `dine-atl/LICENSE.txt` change from the GPL version 3 to MIT?** Everything else is done and committed.

- **If yes:** a visitor of dine-atl sees MIT as its license. The README says from which commit it holds, and that older commits stay
  under the GPL. The change lies ready as three patches in this folder (`out/cleanroom/p12/`), one per repo. Run these in the folder
  `/static/projects/mine/dine`:
  `git -C dine-atl apply $PWD/out/cleanroom/p12/license-atl.patch`, the same for `dine-art` with `license-art.patch`, and
  `git apply out/cleanroom/p12/license-dine.patch` in dine itself, whose notes and list of notices follow. dine-art gets one sentence: from
  which commit your code there is MIT.
- **If no, or later:** nothing breaks. The README says today that new code is MIT and that the GPL's text still holds for the fork as a whole.
- **Before you say yes,** read "Open risks" below.

## All files, in groups

| Repo | Files | How many | License | How we know |
|---|---|---|---|---|
| dine | ours; each says MIT in its first lines | 268 | MIT | only your commits, or written anew |
| dine | ours, in formats without comments (JSON, lists, images) | 46 | MIT | only your commits |
| dine | one icon of Microsoft's Fluent set | 1 | MIT, Microsoft's | named in the app's `Icons.txt` |
| dine-atl | ours; each says MIT in its first lines: 669 tests, 476 others | 1145 | MIT | written anew, or only your commits. Of the second kind, readers compared the 270 source files with the old code; the tests they didn't |
| dine-atl | Android's own code (AOSP), and files that mix it with ours | 2125 | Apache 2.0; our lines in them MIT; parts of Skia BSD | the header of each file; `doc/AOSP.md` lists what came from where |
| dine-atl | Android's resources: XML without a header, images | 1564 | Apache 2.0 | equal to AOSP's files, or named in `doc/AOSP.md` |
| dine-atl | made by the build, test data, license texts, links | 190 | none needed, or MIT | generated from the files above, or only your commits |
| dine-art | ours; each says MIT in its first lines | 64 | MIT | written anew, or only your commits |
| dine-art | Android, OpenJDK and the libraries in `external/` | all others | Apache 2.0, GPL version 2 with the Classpath exception, and others: as each header or `NOTICE` says. Your lines in them are MIT | your commits changed 207 of them, upstream's authors 4,571: see "Open risks" |

Two license texts and two links to the other repos aren't in the rows of dine. Every single file, with its group, is in `spdx/plan.tsv` in this folder.

## Lines that still equal the old code

In the code and build files of dine-atl: **1,579 lines in 216 files**. Before the work there were 23,640 in 837. (Not counted: tests, files that the build
makes, and Android's resources, whose manifest has 140 such lines, all of them AOSP's. The docs have four, signs of the text format.)

What they are: 412 are also in a file of Android itself; 378 declare a function or a value whose name is fixed; 266 are other single statements;
the rest is `#include` lines, brackets and single calls of system libraries. A script compared every file. A reader who had written none of it judged the 673 places
that a script can't: 531 it called forced or chance. The other 142 were written anew or put in another order, except one place, which is named below. After that, a script and I
looked at those places again, not the reader.

| Written in | Files | Equal lines |
|---|---|---|
| the first rewrite, 18 to 23 December | 32 | 403 |
| the second rewrite, 24 and 25 December | 181 | 1164 |
| written by neither, single lines in our own files | 3 | 12 |

Accepted although more than one line in a row is the same:

- `src/api-impl-jni/app/android_app_NotificationManager.c`: three calls, in the order in which the function gets its values. This is
  the one place that the reader was unsure about and that stayed.
- `src/api-impl/android/widget/ProgressBar.java`: three declarations, in the order of their first use.
- `src/backends/shell/desktop-linux/open.c` (5 lines) and `src/shared/region.c` (4 lines): a new author, who couldn't see the old
  text, wrote the same small function again.

Ten files of ours were unsure for a while: the readers couldn't tell whether an idea in them came from upstream. The parts in question
are all written anew, but the function in `open.c` came out the same: `src/backends/shell/desktop-linux/open.c`, `src/backends/gfx/cairo/painter.c`,
`src/backends/ui/uikit/view.m`, `src/shared/keys.h`, `src/backends/gfx/record/canvas.c`, `src/backends/gfx/record/record.h`,
`src/backends/gfx/coregraphics/text.c`, `src/backends/ui/records/ui.c`, `src/shared/startup.h`, `src/shared/app.h`.

## Open risks

1. **Changes that art_standalone's authors made in Android's files, in dine-art.** They never said under which license. 4,571 files were
   changed after they were added: most in `libcore` (2,187), `art` (1,366) and `external` (660). Nobody counted which of the changed lines are theirs and
   which are a newer version of Android's own text. Most of these files are part of the app or of what builds it. You decided on 23 December that they stay.
2. **Files those authors added without any notice, in dine-art:** 2,475. Nearly all belong to known libraries
   (Bouncy Castle 1,038, libunwind 304, junit 173) or to Android (`libcore/luni` 156, `build/core` 113).
   The makefiles `art/**/Android.mk` are their own, made by a script from Android's build files. The lists of files are
   `inv/out/art-origin.tsv` and `inv/out/art-edited.txt` in this folder.
3. **How the new code was written.** AI sessions wrote it.
   - The authors of the rewritten files couldn't read the files that they replaced, but other old files of the project. One idea is known to have come
     over that way: the drawing code for the phone counted clip levels like the old code did. The author of the drawing code for Linux read it and
     counts the same way. The phone's was rewritten afterwards with another idea; the Linux one stays as it is.
   - The files from your normal sessions were written with upstream's code at hand. Readers found functions derived from it in 9 of 270 source files, and
     were unsure about 10 more. Those parts are rewritten. The 669 tests weren't read this way. A script that finds copies with
     changed names found none in their 526 code files.
   - Upstream's public repo may have been in the training data of all of them. That can't be ruled out.
4. **The history.** Every clone of dine-atl and dine-art still brings upstream's old code, under the GPL in dine-atl. In
   dine-art it is upstream's own code without a stated license, and the old TLS library's Java part under the GPL. Only a new repo without the old commits would end that.
5. **OpenJDK's code in the app** (1,980 files) is under the GPL version 2 with the Classpath exception, which lets the rest have its
   own license. It stays (you decided on 17 December). Apple's store terms may still conflict with it.
6. **From the first copy of the app that you give to somebody else, it has to tell them where to get the source of OpenJDK's code.** It ships the
   license text already, but not that sentence. It is written down as an open task (DINE-22 in `notes/general-todo.md`).
7. **233 tests from OpenJDK in dine-art** are under the GPL without the exception. No build contains them. dine-atl has only your tests.
8. **bionic_translation,** a library for the Linux builds only, states no license for the whole. It is downloaded and in no repo of yours.

## The record, in case you want a legal notice later

Everything is in `out/cleanroom/transcripts/`, on this PC only: that folder is in no repo, so keep a copy of it.

| Work | Kept | Gone for good |
|---|---|---|
| the main rewrite, 24 and 25 December, 14 parts (folders `L0` to `L12` and `A`) | the complete sessions: every message an author got, every file it opened, everything it wrote; our messages; the comparison's word lists; the author's report | a snapshot of the folder that each author started in, the exact version of the tools that made it, and the file with each session's time and cost. For `L0`, the shared helpers, also its task description in the version that the author saw first |
| the check of certificates (folder `T`) | the same, and time and cost | the snapshot and the exact tools |
| the last parts: docs, resources, small parts, time zones (folders `D`, `P11`, `S`, `W`, `Z`) | all of it, the snapshots included | nothing |
| the first rewrite, 17 to 23 December (folder `before-the-parallel-run`) | the complete sessions | the folders the authors worked in |

What is gone can be rebuilt in part: the snapshots from git, by the noted commits, but not what was uncommitted on that day; time and cost from the
sessions, by adding them up. **The sessions alone show what an author saw and wrote.** What they can't prove by themselves is that nothing else
lay in its folder; for that there are the tools as committed, and an automatic check for old code, which can be run again on the kept
sessions of the main rewrite and the last parts.
