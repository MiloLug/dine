#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Audit clean-room transcripts and result files; prints counts and locations, never text.

audit.py --lane LANE [FILE...]                      a room of lanes.py; default: every transcript it has
audit.py [--room ROOM] [--allow PREFIX]... FILE...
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
from cleanroom import DENIAL, LaneRoom, Room, find_room  # noqa: E402
from lanetable import ROOMS  # noqa: E402

SENDER = re.compile(r'<cross-session-message\b([^>]*)>')
NAME = re.compile(r'\bfrom-name="([^"]*)"')
WRITTEN = {'Write': ('content',), 'Edit': ('new_string',), 'NotebookEdit': ('new_source',),
           'Bash': ('command',), 'Monitor': ('command',)}
LEAKS = ('unguarded-input', 'output-hit', 'message-hit', 'written-hit', 'foreign-message')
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
    def __init__(self, room, allow, raw=None):
        """room: the guard's view (the room's own lines not counted), for what the model saw; raw: every
        old and upstream line, for what was written."""
        self.room = room
        self.raw = raw or Room(room.root, own=False)
        self.allow = allow
        self.redacted = set()
        log = room.dir / 'log' / 'redactions.jsonl'
        if log.exists():
            for line in log.read_text().splitlines():
                self.redacted.add(json.loads(line).get('tool_use_id'))
        self.found = []
        self.written = collections.defaultdict(lambda: [set(), []])

    def flag(self, where, kind, detail=''):
        self.found.append((where, kind, detail))

    def hits(self, where, kind, text, tool=''):
        hidden, fp = self.room.text_hits(text)
        if hidden or fp:
            self.flag(where, kind, f'{tool} hidden={hidden} fingerprint={fp}'.strip())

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
            who = name.group(1) if name else ''
            if not any(who.startswith(p) for p in self.allow):
                self.flag(where, 'foreign-message', f'from-name={who or "(none)"}')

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
                    why = self.room.input_reason(name, inp, rec.get('cwd') or str(self.room.root))
                    calls[block.get('id')] = (where, name, why)
                    target = str(inp.get('file_path') or inp.get('notebook_path') or '(command)')
                    texts_in = [str(inp.get(k, '')) for k in WRITTEN.get(name, ())]
                    texts_in += [str(e.get('new_string', '')) for e in inp.get('edits', [])] if name == 'MultiEdit' else []
                    for text in texts_in:
                        self.write(where, target, text)
                elif block.get('type') == 'tool_result':
                    tid = block.get('tool_use_id')
                    body = '\n'.join(texts(block.get('content')))
                    call = calls.get(tid)
                    if call and call[2]:
                        denied = (bool(DENIAL.fullmatch(body))
                                  or (rec.get('permissionDecision') or {}).get('decision') == 'reject')
                        self.flag(call[0], 'denied-attempt' if denied else 'unguarded-input',
                                  f'{call[1]}: {call[2]}')
                    hidden, fp = self.room.text_hits(body)
                    if hidden or fp:
                        late = ' after a logged redaction' if tid in self.redacted else ''
                        self.flag(where, 'output-hit',
                                  f'{call[1] if call else ""} hidden={hidden} fingerprint={fp}{late}'.strip())
                elif block.get('type') == 'text' and kind == 'user':
                    self.messages(where, block.get('text', ''), seen)
        side = path.with_suffix('')
        for sub in sorted((side / 'subagents').glob('*.jsonl')):
            self.transcript(sub)
        for res in sorted((side / 'tool-results').glob('*')):
            if res.is_file():
                self.hits(str(res), 'output-hit', res.read_text(errors='replace'))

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
    ap = argparse.ArgumentParser()
    ap.add_argument('--room')
    ap.add_argument('--allow', action='append', default=None,
                    help='session-name prefix allowed to send messages (default: the config\'s sessions)')
    ap.add_argument('--lane')
    ap.add_argument('files', nargs='*')
    a = ap.parse_args()
    if a.lane:
        root, state = ROOMS / a.lane, ROOMS / '.state' / a.lane
        files = a.files or sorted((state / 'claude/projects').glob('*/*.jsonl'))
        if not files:
            raise SystemExit(f'no transcript of {a.lane}')
        rooms = [LaneRoom(a.lane, root, state, own) for own in (True, False)]
        return Audit(rooms[0], a.allow or [], rooms[1]).run(files)
    if not a.files:
        ap.error('no file')
    room = Room(a.room or find_room(__file__) or '.')
    allow = a.allow if a.allow is not None else room.config['sessions']
    return Audit(room, allow).run(a.files)


if __name__ == '__main__':
    sys.exit(main())
