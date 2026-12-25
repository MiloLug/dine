#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""PreToolUse hook of a lane room, run on every tool: denies hosts off the room's web allowlist and tools that
work outside it. guard.py --hosts HOST,HOST,..."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cleanroom import WebRules  # noqa: E402


def main():
    try:
        data = json.load(sys.stdin)
        why = WebRules(sys.argv[sys.argv.index('--hosts') + 1].split(',')).input_reason(data['tool_name'], data.get('tool_input') or {})
    except Exception as e:  # a broken guard must stop the call, not wave it through
        print(f'clean room guard failed: {e!r}', file=sys.stderr)
        return 2
    if why:
        print(json.dumps({'hookSpecificOutput': {'hookEventName': 'PreToolUse', 'permissionDecision': 'deny',
                                                 'permissionDecisionReason': f'clean room: {why}.'}}))
    return 0


if __name__ == '__main__':
    sys.exit(main())
