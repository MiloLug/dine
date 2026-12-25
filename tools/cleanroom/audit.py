#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Audit clean-room transcripts and result files; prints counts and locations, never text
unless asked to.

audit.py --lane LANE [--show] [FILE...]    default: every transcript of the room
--show also prints the old lines the tool outputs held, each with the calls that showed it: on the dirty side only.
A .jsonl FILE is a transcript; its <stem>/subagents/*.jsonl and <stem>/tool-results/* are read too.
Any other FILE is checked as text. Exit 1 on a leak: a hidden or fingerprinted line in a tool output
the model saw, in a message or in written content, a tool call the guard should have denied that ran,
or a message from a session outside the run. The input check reuses the guard's own rules, so it only
finds calls the hook did not run on, never inputs the rules miss.
"""
import argparse
import collections
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cleanroom import DENIAL, LaneRoom  # noqa: E402
from lanetable import ROOMS  # noqa: E402

SENDER = re.compile(r'<cross-session-message\b([^>]*)>')
NAME = re.compile(r'\bfrom-name="([^"]*)"')
WRITTEN = {'Write': ('content',), 'Edit': ('new_string',), 'NotebookEdit': ('new_source',),
           'Bash': ('command',), 'Monitor': ('command',)}
# unreadable-line: what it held is unchecked.
LEAKS = ('unreadable-line', 'unguarded-input', 'output-hit', 'message-hit', 'written-hit', 'foreign-message')
# Written lines equal to upstream ones: a few per file can come from AOSP releases outside the compared
# trees or from short idioms; more than this many in one file is a leak.
WRITTEN_MAX = 5


def texts(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, list):
        for v in value:
            yield from texts(v)
    elif isinstance(value, dict):
        if value.get('type') == 'image':
            return
        for k, v in value.items():
            if k not in ('type', 'tool_use_id', 'id', 'signature'):
                yield from texts(v)


class Audit:
    def __init__(self, room, raw):
        """room: old lines without the ones the room's files hold now, for what the model saw; raw: every old and
        upstream line, for what was written."""
        self.room, self.raw = room, raw
        self.found = []
        self.shown = collections.defaultdict(set)
        self.written = collections.defaultdict(lambda: [set(), []])

    def flag(self, where, kind, detail=''):
        self.found.append((where, kind, detail))

    def hits(self, where, kind, text, tool=''):
        hidden, fp = self.room.text_hits(text)
        if hidden or fp:
            self.flag(where, kind, f'{tool} hidden={hidden} fingerprint={fp}'.strip())

    def keep(self, call, text):
        for raw in text.split('\n'):
            if any(self.room.hits(raw)):
                self.shown[' '.join(raw.split())[:170]].add(call)

    def write(self, where, target, text):
        hits = self.raw.hit_digests(text)
        if hits:
            w = self.written[target]
            w[0] |= hits
            w[1].append(where)

    def messages(self, where, text, seen):
        self.hits(where, 'message-hit', text)
        for m in SENDER.finditer(text):
            attrs = m.group(1)
            key = (attrs, text[m.end():m.end() + 200])
            if key in seen:
                continue
            seen.add(key)
            name = NAME.search(attrs)
            self.flag(where, 'foreign-message', f'from-name={name.group(1) if name else "(none)"}')

    def transcript(self, path):
        calls, seen = {}, set()
        lines = path.read_text(errors='replace').splitlines()
        records = []
        for no, line in enumerate(lines, 1):
            try:
                records.append((no, json.loads(line)))
            except json.JSONDecodeError:
                self.flag(f'{path}:{no}', 'unreadable-line')
        for no, rec in records:
            where = f'{path}:{no}'
            kind = rec.get('type')
            if kind == 'queue-operation':
                self.messages(where, str(rec.get('content', '')), seen)
                continue
            if kind not in ('user', 'assistant'):
                continue
            content = (rec.get('message') or {}).get('content')
            if isinstance(content, str):
                if kind == 'user':
                    self.messages(where, content, seen)
                continue
            for block in content or []:
                if not isinstance(block, dict):
                    continue
                if block.get('type') == 'tool_use':
                    name, inp = block.get('name', ''), block.get('input') or {}
                    if isinstance(inp, str):
                        try:
                            inp = json.loads(inp)
                        except json.JSONDecodeError:
                            inp = {}
                    why = self.room.rules.input_reason(name, inp)
                    what = str(inp.get('command') or inp.get('file_path') or inp)[:110].replace('\n', ' ')
                    calls[block.get('id')] = (where, name, why, what)
                    target = str(inp.get('file_path') or inp.get('notebook_path') or '(command)')
                    texts_in = [str(inp.get(k, '')) for k in WRITTEN.get(name, ())]
                    for text in texts_in:
                        self.write(where, target, text)
                elif block.get('type') == 'tool_result':
                    body = '\n'.join(texts(block.get('content')))
                    call = calls.get(block.get('tool_use_id'))
                    if call and call[2]:
                        denied = (bool(DENIAL.fullmatch(body))
                                  or (rec.get('permissionDecision') or {}).get('decision') == 'reject')
                        self.flag(call[0], 'denied-attempt' if denied else 'unguarded-input',
                                  f'{call[1]}: {call[2]}')
                    hidden, fp = self.room.text_hits(body)
                    self.keep(f'{where} {call[3] if call else ""}', body)
                    if hidden or fp:
                        self.flag(where, 'output-hit',
                                  f'{call[1] if call else ""} hidden={hidden} fingerprint={fp}'.strip())
                elif block.get('type') == 'text' and kind == 'user':
                    self.messages(where, block.get('text', ''), seen)
        side = path.with_suffix('')
        for sub in sorted((side / 'subagents').glob('*.jsonl')):
            self.transcript(sub)
        for res in sorted((side / 'tool-results').glob('*')):
            if res.is_file():
                body = res.read_text(errors='replace')
                self.hits(str(res), 'output-hit', body)
                self.keep(str(res), body)

    def run(self, files):
        for f in files:
            p = Path(f)
            if p.suffix == '.jsonl':
                self.transcript(p)
            else:
                self.write(str(p), str(p), p.read_text(errors='replace'))
        for target, (lines, wheres) in sorted(self.written.items()):
            n = len(lines)
            self.flag(wheres[0], 'written-hit' if n > WRITTEN_MAX else 'written-similar', f'{target}: {n} line(s)')
        counts = collections.Counter(kind for _, kind, _ in self.found)
        for where, kind, detail in self.found:
            print(f'{where}\t{kind}\t{detail}')
        print('summary: ' + (', '.join(f'{k}={v}' for k, v in sorted(counts.items())) or 'clean'))
        return 1 if any(counts[k] for k in LEAKS) else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--lane', required=True)
    ap.add_argument('--show', action='store_true')
    ap.add_argument('files', nargs='*')
    a = ap.parse_args()
    root, state = ROOMS / a.lane, ROOMS / '.state' / a.lane
    files = a.files or sorted((state / 'claude/projects').glob('*/*.jsonl'))
    if not files:
        raise SystemExit(f'no transcript of {a.lane}')
    audit = Audit(*(LaneRoom(a.lane, root, state, own) for own in (True, False)))
    code = audit.run(files)
    if a.show:
        for line, calls in sorted(audit.shown.items(), key=lambda x: -len(x[1])):
            print(f'{len(calls)} {line}', *sorted(calls)[:3], sep='\n      ')
    return code


if __name__ == '__main__':
    sys.exit(main())
