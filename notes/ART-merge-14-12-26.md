<!-- SPDX-License-Identifier: MIT -->
# Port upstream art_standalone `db133867` and `381138f5` into dine-art

**Won't be run** (decided 2026-12-23): upstream's commits state no license. :=GPL-parallel::P10=: builds the
time-zone behaviour clean instead, from a spec made of this note.

Plan from 2026-12-14, not run.

## Context
`upstream/master` of art_standalone moved from `7ead96be` (last merge `2d03190c`, 2026-11-09) to
`381138f5`, which adds two commits. `upstream/d8` is unchanged at `6cca99b3`. Our fork has no delta
on the 5 files these commits touch, and they apply cleanly.
- `db133867` backports AOSP's `MethodHandles.checkUnprivilegedlookupClass` exemptions. It has no
  effect on our build: d8 builds the boot jars with 0 call sites and 0 method handles, and ART
  creates the bootstrap `Lookup` without its constructor (`method_handles_lookup.cc:32-42`).
- `381138f5` makes `java.util.TimeZone.getTimeZone` wrap `android.icu.util.TimeZone`, through a new
  class `IcuTimeZone`.
  - `getAvailableIDs` and `TimeZoneNames.forLocale` now come from ICU, and the `/etc/timezone`
    value is trimmed.
  - ICU4J's `zoneinfo64.res` (tz `2019a`) is already in `core-libart-hostdex.jar` on Linux and
    iOS. Today no tzdata ships, so every zone is GMT (a probe on the installed `dalvikvm` confirmed
    this: `America/New_York` and the default both come out as `GMT`).
  - After the port, zone IDs resolve.
  - On a host whose `/etc/timezone` names a zone, the Linux default becomes that zone.
  - On iOS nothing supplies the default zone (unverified on the phone).
- `IcuTimeZone` has no `equals` or `hashCode`, while `Calendar.equals` compares zones
  (`Calendar.java:2694`, `clone` at :3296) and so does `DateFormat.equals` (:764). So once zones
  resolve, a calendar would not equal its own clone. The user chose to add `equals`/`hashCode` with
  the port.

## Task, in the user's words
1. "check upstreams for art - let's merge them into our state"
2. "check PRs too if you think there's anything useful"
3. "Then let's add zones on iOS to todos and fix for Linux now"
4. "okay wait... Let's add all zones to the todo with a mention of the upstream commit, don't fix them now if it's not just re-implementing upstream changes"
5. "in the end let's just save the plan to notes/ART-merge-14-12-26.md"

## Decisions
- IcuTimeZone equality: "Add equals/hashCode now".
- Where the zone todo goes: "Rewrite tracker ART-3 (Recommended)" (:=bug-tracker::ART-3=:).
- Port style: "Hand port (Recommended)".
- Committing (dine-art port, superproject notes and submodule SHA): to ask after the gates.

## Approach
- Hand port, per CLAUDE.md and `notes/decisions.md` (written rule since `769dbe6`):
  `git -C dine-art cherry-pick -n db133867 381138f5`. The result stays staged.
- Keep upstream's text as it is: the 5 unused imports in `TimeZone.java`, its `ATL-changed:`
  comment and `IcuTimeZone`'s javadoc.
- Our addition is `equals`/`hashCode` in `IcuTimeZone`, after `ZoneInfo`'s (`ZoneInfo.java:636-656`):
  - `equals`: `obj instanceof IcuTimeZone && getID().equals(other.getID()) && hasSameRules(other)`.
  - `hashCode`: from `getID()` and `getRawOffset()`. This is consistent, because ICU's
    `hasSameRules` compares the raw offset.
  - A one-line comment above `hashCode` says why it avoids `icuZone.hashCode()`: that hash
    includes ICU's own ID, which goes stale after `setID`.
- A new authored runtime test, `dine-0011-timezone`, guards both the port and the addition. It uses
  only explicit zones, so its output doesn't depend on the host. It goes on the `[ios]` list so the
  phone checks that ICU4J's resources load.
- Zone work beyond the port goes into a rewrite of :=bug-tracker::ART-3=:, citing `381138f5`.

## Rejected
- Upstream MR 56 (`GetBestOatFile` framework-res guard): our `GetBestOatFile` returns `nullptr`
  first (`oat_file_assistant.cc:206-210`).
- MR 49 (cacerts path set at install time): its default path is the same and exists on Arch, iOS
  uses the OS trust store (`platformTrust`), and it conflicts with our `Makefile` install section.
- MR 53 (IPv4 fallback): both targets have IPv6, upstream hasn't reviewed it, and it risks connects
  with v4-mapped sockaddrs on an AF_INET socket.
- A real `merge --no-ff`: the user chose a hand port.
- Linux `/etc/localtime`/`TZ`, the iOS default zone and newer zone data: the user sent these to
  the todo (:=bug-tracker::ART-3=:).

## State
- Frame HEADs (2026-12-14):
  - superproject `ed5918e1fad92d62bc63827b70d3f953431de34a`
  - dine-art `85da4ad60142d525d2361b9264547deaaba1856c` (`dine`)
  - dine-atl `527df9a47aaa7876fd51813a307d7394f28d9fc3`
  - Before running, check `git log <HEAD>..HEAD` in each repo and fold in what changed.
- `upstream/master` = `381138f574985b593eaaa64ad5660cfc4040d4b4`.

## Steps
1. **Baseline**, on the current install, before any build. Linux and iOS may run in parallel, as
   background tasks.
   - Linux gate (`notes/decisions.md`, "Linux gate after an upstream port"):
     - `tools/dine test interpreter` and `--gtk`
     - `tools/dine test native` and `--gtk`
     - `tools/dine test runtime`
     - `tools/dine test framework` with `--gtk` and with `--one-vm`
     - `tools/dine test apps` and `--gtk`
     - `tools/dine test package`
   - iOS: `tools/dine ios run` (dev), then `tools/dine test smoke` and `tools/dine test runtime --ios`.
   - Record pass, fail and regression counts and the run times of each suite. A failure here is
     pre-existing.
   - Source edits from steps 2-3 may happen meanwhile. No build runs until the baseline ends.
2. **Port** (load skill `merge-branch`):
   - `git -C dine-art cherry-pick -n db133867 381138f5`
   - `git -C dine-art diff --cached --stat` shows exactly the 5 files.
3. **Our edits.**
   - `dine-art/libcore/ojluni/src/main/java/java/util/IcuTimeZone.java`: `equals`/`hashCode`, as in
     Approach.
   - `dine-art/tests/runtime/authored/dine-0011-timezone/` with `src/Main.java`, `expected.txt` and
     `info.txt`. At fixed instants it prints:
     - the ID and `getOffset` of `America/New_York` in January and July (`-18000000`, `-14400000`);
     - the raw offset of `Asia/Tokyo`;
     - that an unknown ID (`Mars/Base`) gives `GMT`;
     - whether `getAvailableIDs()` contains `Europe/Madrid`;
     - `tz.equals(tz.clone())` and whether the hashes are equal;
     - two `getTimeZone("Europe/Madrid")` calls being equal, and NY not equal to Madrid;
     - `Calendar` in NY: `cal.equals(cal.clone())`;
     - `SimpleDateFormat` in NY: equal to its clone, and a format of `yyyy-MM-dd HH:mm XXX`
       (`Locale.US`) at a fixed instant.
     - The test ends its output with a newline and starts no threads (runtime README, "On the phone").
   - `dine-art/tests/runtime/corpus.toml` `[ios]`: add `dine-0011-timezone`.
   - The other copies of the `[ios]` list (grep `0010`):
     - `dine-art/tests/runtime/README.md` "On the phone": add 0011;
     - `apps/Dine/Sources/Dine/Dev/ArtView.swift`: add
       `Button("run timezone") { run("dine-0011-timezone") }`.
   - Control on the pre-port jars, after the baseline `test runtime` and before step 4:
     `tools/dine test runtime -f dine-0011` must fail, because NY gives `GMT`.
4. **Build.**
   - `tools/dine linux build art` installs the jars. ATL needs no rebuild: it compiles against
     `core-all_classes.jar`, which `build.ninja` names only in commands.
   - Then `tools/dine ios build-art`, which copies the jars to `out/ios/share/art`; `ios run`
     doesn't check them.
5. **Linux gate again**: the same suites, each run with `--update-expectations`, which grades and
   records in one run and records nothing while a regression stands.
   - `dine-0011-timezone` gets recorded as a new pass.
   - A new failure caused by the host default zone: a hand-written entry in that suite's
     `expectations/<build>.json` with reason `ART-3`, then `--update-expectations` again. Note it
     in :=bug-tracker::ART-3=:.
   - Any other new failure: stop and report.
   - Compare the run times of apps and interpreter against the baseline. ICU's first load costs
     about 100 ms under `-Xint`.
6. **Mutation check** (`rules/verify.md`).
   - Save our edit: `git -C dine-art diff -- libcore/ojluni/src/main/java/java/util/IcuTimeZone.java`
     into a patch in the scratchpad.
   - Remove `equals`/`hashCode`, rebuild art, and run `tools/dine test runtime -f dine-0011`. The
     equality lines must fail.
   - Re-apply the patch, rebuild, and rerun `-f dine-0011`, which must pass.
7. **iOS gate.**
   - `tools/dine ios run` (dev), then `tools/dine test smoke` and
     `tools/dine test runtime --ios --update-expectations`.
   - If `dine-0011` fails on the phone, or anything changes against the iOS baseline: stop and
     report. A failure of ICU4J resource loading on iOS throws from `IcuTimeZone.forId`; it doesn't
     fall back.
8. **Zone facts for :=bug-tracker::ART-3=:.** A scratch dex (javac + d8) on the installed
   `dalvikvm -Xint -Xusejit:false -Xnorelocate`, with `ANDROID_DATA` set, prints:
   - `TimeZone.getDefault().getID()` (expect this host's `/etc/timezone` zone);
   - `getTimeZone("Europe/Kyiv").getID()` (expect `GMT`, since `2019a` only has `Europe/Kiev`);
   - `getTimeZone("GMT+5").getID()` (expect `GMT+5`).
   :=bug-tracker::ART-3=: states only what this run shows.
9. **Notes** (superproject).
   - `notes/decisions.md`, dine-art section:
     - "Last merge" stays. Add: "Hand-ported since: `db133867`, `381138f5` (2026-12-14); the
       next port starts after `381138f5`."
     - New entry: `java.util.TimeZone` zones are ICU4J's (`IcuTimeZone`, upstream `381138f5`). Our
       `equals`/`hashCode` there follow `ZoneInfo`'s (ID and rules); keep them when porting
       upstream edits. Its javadoc and `TimeZone.java`'s `ATL-changed:` comment are upstream's
       text: comment sweeps leave them.
   - `notes/bug-tracker.md` :=bug-tracker::ART-3=: rewritten. Title: "Time zones: the default zone is GMT unless
     `/etc/timezone` names one (iOS: unverified); zone rules are ICU4J's 2019a." Body:
     - upstream `381138f5` (ported) resolves zone IDs through ICU4J's `zoneinfo64.res`;
     - Linux: only `TimezoneGetter` (never set) and `/etc/timezone` are read. A systemd host with
       only `/etc/localtime` gets GMT, and `TZ` is not read. The default therefore depends on the
       host, so a test that prints local time needs a pinned zone;
     - iOS: artbridge passes no zone, and whether `/etc/timezone` can be read on the phone is
       unverified;
     - data: ICU4J's is `2019a`, while ICU4C (native) is newer, so the process holds two tz
       versions. IDs added after 2019 give GMT;
     - custom IDs: `getTimeZone("GMT+5").getID()` gives `GMT+5`; the `getTimeZone` contract gives
       `GMT+05:00`;
     - Fix: default-zone sources per platform (Linux `TZ`, `/etc/timezone`, the `/etc/localtime`
       link; iOS NSTimeZone's ID through artbridge) and newer ICU4J zone data.
10. Comment sweep of the touched files, then the flaw check (`reviewer`) on the dine-art and
    superproject diffs. Final report, then ask about commits.

## Checks
- `dine-0011-timezone` on Linux (step 5) and iOS (step 7). It catches zone IDs that don't resolve
  (ICU4J resources not loading, iOS especially) and broken equality for named zones. It fails on
  the pre-port jars (step 3) and without our `equals` (step 6).
- The Linux gate and the iOS smoke and runtime runs, before and after (steps 1, 5 and 7), graded
  against `expectations/`: they catch libcore behaviour the port broke.
- `db133867`: unverified at runtime, since no path in our build reaches the check.

## Review notes
- Plan review (2026-12-14, verdict ship). Its 7 findings are folded into the steps above: the
  ArtView button, the expectation entry for host-zone failures, the iOS baseline and stop rule,
  the :=bug-tracker::ART-3=: wording, the `hashCode` comment, the mutation patch, and single `--update-expectations`
  runs.
- Left: `notes/multi-app-support/findings-runtime.md:34` cites stale `TimeZone.java` lines (already
  off today). It is a dated findings record, so it is not touched.
