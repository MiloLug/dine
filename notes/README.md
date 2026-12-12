# Notes

How the notes cite stages, tickets, plan tasks and platform-feature items. `CLAUDE.md` says which
note covers what.

## IDs

A reference is `:=ns::ID=:`: the namespace, then the ID as its definition spells it. Examples:
`:=bug-tracker::ATL-3=:`, `:=atl-port::M7c=:`, `:=M7c::T4=:`, `:=platform-features::18=:`.

| Namespace | File | IDs |
|---|---|---|
| `bug-tracker` | `notes/bug-tracker.md` | `ART-n`, `ATL-n`, `DINE-n`, `TOOL-n`: defects |
| `general-todo` | `notes/general-todo.md` | `ART-n`, `ATL-n`, `DINE-n`, `TOOL-n`: other work |
| `atl-port` | `notes/atl-port.md` | stages `M0` to `M9`, `Pre-M4` |
| `multi-app` | `notes/multi-app-support/todo.md` | stages `MA0` to `MA9`, `B1` |
| `new-test-suite` | `notes/new-test-suite.md` | stages `TS1` to `TS5` |
| `platform-features` | `notes/platform-features.md` | items `1` to `21` |
| `M7a`, `M7b`, `M7c` | `notes/M7-base.md`, `notes/M7b-shell-system.md`, `notes/M7c-keystore-location.md` | the stage plan's tasks `T0` to `T11` |

A definition is a heading: `### ATL-3`, `#### M7a: …`, `## MA0: …`, `## TS1: …`, `### T4: …`,
`### 18. …`. Three kinds have none of their own: `M7d` and `M7e` are rows of the Stages table in
`notes/atl-port.md`, `TS2a` and `TS2b` are parts of the `TS2` section, and `MA2` is `MA2a` and
`MA2b`. To find one:

```sh
grep -nE '^#{2,5} ATL-3([.:]| |$)' notes/bug-tracker.md
```

## Writing them

- Every mention of an ID is a reference; ticket codes take a namespace too, though their numbers
  never collide.
- A ticket keeps its code when it moves between `bug-tracker` and `general-todo`; its mentions
  take the other namespace. A ticket a stage takes stays in its tracker with an Owner line.
- A stage plan's tasks take the stage as namespace: `:=M7d::T2=:` in the plan of :=atl-port::M7d=:.
- Ranges and lists are spelled out: `:=atl-port::M7a=: to :=atl-port::M7e=:`, never `M7a-e`.
- Tokens are apart by a space or `, `, never glued (`=::=`). Punctuation may follow one:
  `:=atl-port::M7a=:'s`, `:=atl-port::M8=::`.
- Code comments use the same form. Every character of it is literal in regular expressions,
  shells, format strings, Markdown and doc comments, so `grep` needs no `-F`.
- Left bare: test strings and expectation reasons (tests match them), the user's quoted words, the
  overhaul's areas and audit rows (`overhaul A6`, `A6-21`, `M6b3c-13`), and commit messages.
