<!-- SPDX-License-Identifier: MIT -->
# Brief: independent reading of equal lines (dirty side)

Authors who never saw the old code rewrote files of our forks. What is left are lines of the new files that equal a line upstream wrote. You judge
whether they carry anything over. Read-only, except for your output file. No git writes, no builds, no agents.

A line is acceptable when it is forced: AOSP's own text; a public API signature; an NDK, GL, GTK or JNI call that can hardly be written otherwise;
GObject boilerplate; a name the project froze by decision; a one-statement idiom. It isn't acceptable when several such lines together carry over an
upstream-specific sequence of logic, a structure or a comment.

Your task names the input: either the lines of one lane (`python3 tools/cleanroom/similarity.py --lane <LANE>`), or the lines of the whole repo that `equal_lines.py` classed, with
the export of the new tree. The old text of a path is `git -C <repo> show <commit before the rewrite>:<path>`. The classes come from a script. Nobody
tells you what was concluded about them.

1. Judge every line of the classes that name no forced source (`ours`, `other`, `rest`, library calls) in its context: compare the function around it with
   the old file's function of the same purpose.
2. From each other class take a sample of about 25 lines spread over files, chosen by you, and check that the class is right. For AOSP text open the
   AOSP file and check that the line there is the same thing and no chance match of a generic line.
3. For the files with the most lines, whatever the class, put old and new side by side. Say for each whether the equal lines form runs of three or
   more consecutive lines of logic, and whether order, structure or comments follow the old file beyond what frozen names, AOSP or the
   library force. For a whole repo, `python3 tools/cleanroom/runs.py <REV>` lists the runs.

Write `out/cleanroom/<RUN>/equal-lines.tsv`: file, line or range, verdict (`forced`, `frozen name`, `chance`, `derived`, `unsure`), reason in one short sentence. One row
per file of step 3.

Report in at most 50 lines: counts per verdict; every "derived" and "unsure" with file:line and what exactly was carried over; every line whose class
is wrong; what you didn't get to.
