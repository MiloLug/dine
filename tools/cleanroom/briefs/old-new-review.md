<!-- SPDX-License-Identifier: MIT -->
# Brief: old/new comparison of lane <LANE> (dirty side)

A clean author who never saw the old files rewrote lane <LANE> from a spec. You find behaviour that the rewrite lost or broke. The suites pass;
your work is what they don't see. Read-only: build nothing, run no suite, edit nothing, because other sessions build and test on this machine.

- OLD: `git -C <repo of the lane> show <base>:<path>`, read with `git show` at that commit only. The base commits are in
  `../dine-rooms/.state/<LANE>/state.json`.
- NEW: the room, `../dine-rooms/<LANE>/<repo>/<path>`. Never run git inside `dine-rooms`: an author can write a room's git config.
- Changed files, with their kind (lane, new, edit): `python3 tools/cleanroom/place.py <LANE>`.
- Spec: `notes/<RUN>/rewrite/<LANE>.md`. The author's result: `../dine-rooms/<LANE>/out/result.md`; its claims are unverified. AOSP: `out/aosp/<release>`.
- Known defects of the old files, where a change is wanted: the lines about <LANE> in `out/cleanroom/<RUN>/dirty-notes.md`.

Look for:
- behaviour that an app or a file outside the lane relies on and that is gone, function by function and macro by macro, for all callers and
  all three builds (gtk, headless, iOS);
- anything that only our code did in the old files: state per app where several apps share one VM and one process, workarounds that a ticket
  or test explains, test hooks and the output that suites and goldens read;
- order of calls, messages delivered late, early, twice or in another order, wakeups and busy loops;
- locks held while calling out, and deadlocks between an app's main thread and the toolkit's;
- exceptions that are thrown now, or no longer thrown, at an app's start;
- JNI local references, pending exceptions, objects leaked or used after free, descriptors leaked or closed twice;
- cost per frame or per call under an interpreter-only VM, and writes to disk on the calling thread;
- new tests: can they fail for the right reason, and are they stable under load.

Also answer, each from the code:
1. Does a file that iOS compiles call or implement something whose signature, meaning or call order this lane changed? Is each native that
   Java declares defined in the builds where it was before?
2. The open questions of the result file: your recommendation, from the code and AOSP.
3. The checkout's `HEAD` may hold lanes that the room doesn't. Does the lane's code call anything there whose signature or meaning differs from the
   room's copy, and do those files call anything that this lane dropped or changed?
4. For each seam the author names: did it work before, and is it broken now?

Android's behaviour wins over the old one, unless an app that starts today would stop starting. Check each finding against the code
before you report it.

Report:
1. Findings by severity (blocker, major, minor), each with file:line of the new code, what happens, and what the old one did.
2. The answers, and what to check by hand.
3. "Safe feedback": the findings the author must fix, worded for a person who must learn nothing of the old files. Only the wanted behaviour, by
   the spec, AOSP, or the documented contract of GTK, GLib, UIKit or another library, and new-file line numbers. No old or upstream text,
   names or structure, and no "the old code did".
