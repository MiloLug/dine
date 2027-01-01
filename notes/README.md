<!-- SPDX-License-Identifier: MIT -->
# Notes

How the notes cite stages, tickets, plan tasks and platform-feature items. `CLAUDE.md` says which
note covers what.

## IDs

A reference is `:=ns::ID=:`: the namespace, then the ID as its definition spells it. Examples:
`:=bug-tracker::ATL-3=:`, `:=atl-port::M7c=:`, `:=M7c::T4=:`, `:=platform-features::18=:`.

| Namespace | Active file | Done file | IDs |
|---|---|---|---|
| `bug-tracker` | `notes/bug-tracker.md` | `notes/done/bug-tracker.md` | `ART-n`, `ATL-n`, `DINE-n`, `TOOL-n`: defects |
| `general-todo` | `notes/general-todo.md` | `notes/done/general-todo.md` | `ART-n`, `ATL-n`, `DINE-n`, `TOOL-n`: other work |
| `atl-port` | `notes/atl-port.md` | `notes/done/atl-port.md` | stages `M0` to `M9`, `Pre-M4` |
| `multi-app` | `notes/multi-app-support/todo.md` | `notes/done/multi-app.md` | stages `MA0` to `MA9`, `B1` |
| `new-test-suite` | none | `notes/done/new-test-suite.md` | stages `TS1` to `TS5` |
| `platform-features` | `notes/platform-features.md` | `notes/done/platform-features.md` | items `1` to `22` |
| `M7a`, `M7b`, `M7c`, `M7d`, `M7e` | none | `notes/done/M7a.md`, `notes/done/M7b.md`, `notes/done/M7c.md`, `notes/done/M7d.md`, `notes/done/M7e.md` | the stage plan's tasks `T0` to `T11` (:=atl-port::M7e=:: to `T16`) |
| `M8a` | `notes/M8a.md` | none | the stage plan's tasks `T0` to `T22`, of `M8a1` and `M8a2` together |
| `MA3` | none | `notes/done/MA3.md` | the stage plan's tasks `T1` to `T27` |
| `GPL-parallel` | none | `notes/done/parallel-run.md` | the parallel clean-room run's tasks `P2` to `P12` |
| `ATL-clean-18-12-26` | none | `notes/done/ATL-clean-18-12-26.md` | the run's tasks `C1` to `C14`, `C5a` |

A definition is a heading: `### ATL-3`, `#### M7a: …`, `## MA0: …`, `## TS1: …`, `### T4: …`,
`### 18. …`. Two kinds have none of their own: `TS2a` and `TS2b` are parts of the `TS2` section, and
`MA2` is `MA2a` and `MA2b`. To find one, grep the namespace's two files:

```sh
grep -nE '^#{2,5} ATL-3([.:]| |$)' notes/bug-tracker.md notes/done/bug-tracker.md
```

## Writing them

- Every mention of an ID is a reference; ticket codes take a namespace too, though their numbers
  never collide.
- A ticket keeps its code when it moves between `bug-tracker` and `general-todo`; its mentions
  take the other namespace. A ticket a stage takes stays in its tracker with an Owner line.
- A stage plan's tasks take the stage as namespace: `:=M7d::T2=:` in the plan of :=atl-port::M7d=:.
  A new plan adds its row to the table above.
- Ranges and lists are spelled out: `:=atl-port::M7a=: to :=atl-port::M7e=:`, never `M7a-e`. A
  range of tickets stays within one namespace; codes from both trackers are listed one by one.
- Tokens are apart by a space or `, `, never glued (`=::=`). Punctuation may follow one:
  `:=atl-port::M7a=:'s`, `:=atl-port::M8=::`.
- Code comments use the same form. Every character of it is literal in regular expressions,
  shells, format strings, Markdown and doc comments, so `grep` needs no `-F`.
- Left bare: test strings and expectation reasons (tests match them), the user's quoted words, the
  overhaul's areas and audit rows (`overhaul A6`, `A6-21`, `M6b3c-13`), and commit messages.

## Done work

`notes/done/` holds what is done, in the namespace it had:
- A fixed or done ticket moves to `notes/done/bug-tracker.md` or `notes/done/general-todo.md`,
  keeps its heading and shrinks to one line: title, date, commit. A discarded one moves there
  whole. New codes count these too (`notes/bug-tracker.md`, "Codes").
- A done stage's section moves to the done file of its namespace; its row in the Stages table
  stays, with its state. First each open item of the section without an ID (an "Open:" or "Not
  done" line, a `[ ]` task) gets a code in `notes/bug-tracker.md` or
  `notes/general-todo.md`, or goes into the section of an open stage that will do it.
- A stage's plan file moves whole to `notes/done/<stage>.md` once the stage is done. Its paths are
  those of its run.
- A built platform-features item moves to `notes/done/platform-features.md`, under its slot.

`notes/steps.md` and the Stages tables keep their done lines. Specs whose work has no ID (such as
`notes/nav-gestures.md`), findings, handoffs, stashes and proposals stay where they are.
