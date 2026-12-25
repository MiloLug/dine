<!-- SPDX-License-Identifier: MIT -->
# Brief: leak and truth review of the spec of lane <LANE> (dirty side)

You review `notes/<RUN>/rewrite/<LANE>.md` in this checkout, an interface spec of a clean-room rewrite. You didn't write it. The rules for it are
`tools/cleanroom/briefs/spec-writer.md`. The author who will read it never sees the old files (`python3 tools/cleanroom/lanetable.py <LANE>` lists them). You may read them, but
run no `git log`, `git show` or `git blame` on dine-atl or dine-art. The author's room has the rest of the tree, `out/aosp` and the skeletons, which
`.venv/bin/python tools/cleanroom/skeleton.py --lane <LANE> --out <scratch dir>` writes for you. Sections for seam files that another lane owns are copied in by a script:
neither their absence nor their presence is a finding.

1. **Leaks.** Compare the spec with each old file. Does a sentence carry the old file's expression: code, comments or their wording, log
   texts no test needs, private names, the way a function is built, which helpers it calls, the data it keeps, its order? Is something
   told that only the old file shows and no caller, test or AOSP file needs, a list of the old file's defects or omissions included? Judge
   by "could the author now write something closer to the old text than the contract demands". Facts about callers, tests and AOSP are fine,
   and so are names the skeleton shows. `python3 tools/cleanroom/spec_check.py <LANE>` finds copied lines, private names and 6-word runs of old comments; it is
   the floor of the review.
2. **Truth and gaps.** Check the contracts against the callers and the old code: wrong or overstated claims, and behaviour that a caller or
   a test relies on and that neither the skeleton, AOSP nor the spec tells. Check every contract on ownership, NULL, threads and
   exceptions, the seam sections word by word, and a sample of at least a third of the table rows.

Mark each finding leak, wrong or gap, with the spec's line and its first words, the evidence, and the replacement text, itself free of
leaks. No style remarks. Say at the end which files you compared with the old text and which you did not.

Write the report to `out/cleanroom/<RUN>/reviews/<LANE>.md` (gitignored; the one file you may write in this checkout outside a scratch dir). Defects of the old
files that no spec may name go to `out/cleanroom/<RUN>/dirty-notes.md`, under a heading with the lane's name, for the integrator. Your answer is short: the
verdict, the number of findings per kind, the majors in one line each, defects of existing code outside the lane's files, and
questions only the user can answer.
