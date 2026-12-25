#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""What a lane's author did, from its transcripts: time, tokens, time in tools, waiting for slots; then turns and
cost per message.

stats.py LANE    before lanes.py destroy
"""
import argparse
import collections
import datetime
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lanes  # noqa: E402

TOKENS = ('input_tokens', 'output_tokens', 'cache_read_input_tokens', 'cache_creation_input_tokens')


def when(t):
    return datetime.datetime.fromisoformat(t.replace('Z', '+00:00'))


def transcript(f):
    rows = [r for r in map(json.loads, f.read_text().splitlines()) if r.get('timestamp')]
    if not rows:
        return
    ts = [when(r['timestamp']) for r in rows]
    use, tool = collections.Counter(), collections.Counter()
    seen, start, wait = set(), {}, 0
    for r in rows:
        m = r.get('message') or {}
        if m.get('usage') and m.get('id') not in seen:
            seen.add(m['id'])
            for k in TOKENS:
                use[k] += m['usage'].get(k) or 0
        for b in m.get('content') if isinstance(m.get('content'), list) else ():
            if b.get('type') == 'tool_use':
                start[b['id']] = (when(r['timestamp']), b['name'])
            elif b.get('type') == 'tool_result' and b['tool_use_id'] in start:
                since, name = start[b['tool_use_id']]
                tool[name] += (when(r['timestamp']) - since).total_seconds()
                wait += sum(map(int, re.findall(r'slots: waited (\d+) s', json.dumps(b.get('content')))))
    span = (ts[-1] - ts[0]).total_seconds() / 60
    print(f.name[:20], f'{ts[0].astimezone():%H:%M}', f'{ts[-1].astimezone():%H:%M}', f'span {span:.0f} min',
          'tools', {k: round(v / 60, 1) for k, v in tool.most_common(4)}, f'slot wait {wait}s', dict(use))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('lane')
    lane = ap.parse_args(argv).lane
    lanes.read_state(lane)
    state = lanes.paths(lane)[1]
    for main_file in state.glob('claude/projects/*/*.jsonl'):
        for f in [main_file, *main_file.with_suffix('').glob('subagents/*.jsonl')]:
            transcript(f)
    for f in sorted(state.glob('results/*.json')):
        try:
            o = json.loads(f.read_text())
        except json.JSONDecodeError:
            print(f'{f.name}: no result')
            continue
        print('turn', o.get('num_turns'), f"{o.get('duration_ms', 0) / 60000:.0f} min ${o.get('total_cost_usd', 0):.2f}")


if __name__ == '__main__':
    sys.exit(main())
