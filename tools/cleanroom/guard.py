#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""PreToolUse, PostToolUse and PostToolUseFailure hook of the clean room, run on every tool.

PreToolUse denies inputs that reach outside the room, upstream or a hidden rewrite target, and runs
every other Bash command but the sandbox's excluded ones under filter.py, which redacts its output on
failure too.
PostToolUse replaces lines of hidden targets and fingerprinted upstream lines in tool output.
PostToolUseFailure can't rewrite the error, so a hit there stops the session.
"""
import datetime
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cleanroom import RULES, Room, WebRules, find_room, note  # noqa: E402


WITHHELD = 'clean room: the guard failed on this output, so it was withheld. Tell the orchestrator.'
STOP = 'Stop work now, tell the orchestrator which tool call it was, and end your turn.'


def withheld(value):
    """value's shape with every string replaced: the CLI drops an updatedToolOutput of another shape."""
    if isinstance(value, str):
        return WITHHELD
    if isinstance(value, list):
        return [withheld(v) for v in value]
    if isinstance(value, dict):
        return {k: withheld(v) for k, v in value.items()}
    return value


def log(room, name, **entry):
    try:
        d = room.dir / 'log'
        d.mkdir(exist_ok=True)
        entry['time'] = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
        with open(d / name, 'a') as f:
            f.write(json.dumps(entry) + '\n')
    except OSError as e:
        print(f'clean room guard: log not written: {e!r}', file=sys.stderr)


def pre(room, data):
    tool, inp = data.get('tool_name', ''), data.get('tool_input') or {}
    why = room.input_reason(tool, inp, data.get('cwd') or str(room.root))
    if not why:
        cmd = str(inp.get('command', ''))
        if tool != 'Bash' or room.is_excluded(cmd) or room.unwrap(cmd) is not None:
            return None
        return {'hookSpecificOutput': {'hookEventName': 'PreToolUse',
                                       'updatedInput': {**inp, 'command': room.wrap(cmd)}}}
    log(room, 'denials.jsonl', session=data.get('session_id'), agent=data.get('agent_id'),
        tool_use_id=data.get('tool_use_id'), tool=tool, why=why)
    return {'hookSpecificOutput': {
        'hookEventName': 'PreToolUse', 'permissionDecision': 'deny',
        'permissionDecisionReason': f'clean room: {why}. See {RULES}.'}}


def post(room, data):
    new, n = room.redact(data.get('tool_response'))
    if not n:
        return None
    log(room, 'redactions.jsonl', session=data.get('session_id'), agent=data.get('agent_id'),
        tool_use_id=data.get('tool_use_id'), tool=data.get('tool_name'), lines=n)
    return {'hookSpecificOutput': {'hookEventName': 'PostToolUse', 'additionalContext': note(n),
                                   'updatedToolOutput': new}}


def failure(room, data):
    _, n = room.redact({k: v for k, v in data.items() if k not in ('tool_input', 'cwd', 'transcript_path')})
    if not n:
        return None
    log(room, 'redactions.jsonl', session=data.get('session_id'), agent=data.get('agent_id'),
        tool_use_id=data.get('tool_use_id'), tool=data.get('tool_name'), lines=n, failed=True)
    reason = f'clean room: the error of this call held {n} line(s) of a hidden file or of upstream code. {STOP}'
    return {'decision': 'block', 'reason': reason,
            'hookSpecificOutput': {'hookEventName': 'PostToolUseFailure', 'additionalContext': reason}}


def main():
    event = None
    try:
        data = json.load(sys.stdin)
        if sys.argv[1:2] == ['--lane']:
            why = WebRules(sys.argv[2]).input_reason(data.get('tool_name', ''), data.get('tool_input') or {})
            if why:
                print(json.dumps({'hookSpecificOutput': {
                    'hookEventName': 'PreToolUse', 'permissionDecision': 'deny',
                    'permissionDecisionReason': f'clean room: {why}.'}}))
            return 0
        event = data.get('hook_event_name')
        room = Room(find_room(__file__))
        handler = {'PreToolUse': pre, 'PostToolUse': post, 'PostToolUseFailure': failure}.get(event)
        out = handler(room, data) if handler else None
    except Exception as e:  # A broken guard must stop the call or withhold its output, not wave it through.
        print(f'clean room guard failed: {e!r}', file=sys.stderr)
        if event == 'PreToolUse' or event is None:
            return 2
        out = {'decision': 'block', 'reason': f'{WITHHELD} {STOP}',
               'hookSpecificOutput': {'hookEventName': event, 'additionalContext': WITHHELD}}
        if event == 'PostToolUse':
            out['hookSpecificOutput']['updatedToolOutput'] = withheld(data.get('tool_response'))
    if out:
        print(json.dumps(out))
    return 0


if __name__ == '__main__':
    sys.exit(main())
