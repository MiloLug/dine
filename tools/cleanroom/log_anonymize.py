#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""The public copy of a clean-room log: replaces personal text and encoded data, removes CLI records, screenshots
and lists of sessions, then checks that no personal pattern matches the result.

log_anonymize.py SRC DST    SRC and DST are log folders; DST must not exist. Prints counts by kind. Exit 1 when a
                            personal pattern still matches: don't publish DST then.
The personal patterns are out/cleanroom/private-patterns.toml (gitignored): rules = [["regex", "replacement"], ...],
applied in order, as Python's re.subn takes them. Without it, or with no rule, nothing is written.
"""
import argparse
import collections
import hashlib
import json
import multiprocessing
import re
import sys
import tomllib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lanetable import REAL  # noqa: E402

PATTERNS = REAL / 'out/cleanroom/private-patterns.toml'
# names of our own sessions, which stay
OURS = re.compile(r'(?i)atl|gpl|dine|clean|m7|jni|purge|art\b')
# session links and proxy passwords
GENERIC = [(re.compile(p), r) for p, r in [
    (r'\bcse_01[A-Za-z0-9]{6,}', '[session link]'), (r'\bsession_01[A-Za-z0-9]{6,}', '[session link]'),
    (r'(srt\.[^:\s"\\]+:|proxyauth=[^:\s"\\]*:?)[0-9a-f]{32}', r'\1[removed]'), (r'\bsrt\.[A-Za-z0-9+/=_-]{20,}', 'srt.[removed]'),
    (r'\b[0-9a-f]{32}@127\.0\.0\.1', '[removed]@127.0.0.1'), (r'(PROXY_PASSWORD=)[0-9a-f]{8,}', r'\1[removed]')]]
DROP = {'api-request', 'api-request-blob', 'api-request-shape', 'call-started'}
DROPATT = {'prompt_snapshot', 'skill_listing', 'agent_listing_delta', 'mcp_instructions_delta', 'deferred_tools_record', 'deferred_tools_delta'}
B64 = re.compile(r'[A-Za-z0-9+/=]{400,}')
TITLE = re.compile(r'(?:^|\\n|\n) {2}(\S[^\n\\\[]{3,90}?) \[[0-9a-f]{6}\]')
def titles(f):
    t = f.read_text(errors='replace'); out = set()
    if 'Peer sessions' in t:
        out |= set(TITLE.findall(t)) | set(re.findall(r'\{\\?"name\\?":\\?"([^"\\]{4,90})\\?",\\?"ref\\?"', t))
    return {x.strip() for x in out if not OURS.search(x)}
class Clean:
    def __init__(s, names, private): s.private = private; s.n = collections.Counter(); s.names = re.compile('|'.join(re.escape(x) for x in sorted(names, key=len, reverse=True))) if names else None
    def text(s, t):
        if s.names: t, k = s.names.subn('[other session]', t); s.n['session titles'] += k
        for no, (p, r) in enumerate(s.private, 1):
            t, k = p.subn(r, t)
            if k: s.n[f'personal rule {no}'] += k
        for p, r in GENERIC:
            t, k = p.subn(r, t)
            if k: s.n[r] += k
        return t
    def blob(s, t): s.n['binary data'] += 1; return f'[removed: {len(t)} characters of encoded data, sha256 {hashlib.sha256(t.encode()).hexdigest()}]'
    def walk(s, o, key=''):
        if isinstance(o, dict):
            return {s.text(k): ('[removed]' if k in ('signature', 'encrypted_content') and isinstance(v, str) and len(v) > 40 else s.walk(v, k)) for k, v in o.items()}
        if isinstance(o, list): return [s.walk(v, key) for v in o]
        if isinstance(o, str): return s.text(B64.sub(lambda m: s.blob(m[0]), o))
        return o
def one(a):
    f, names, private, src, dst = a; rel = f.relative_to(src); d = dst / rel; d.parent.mkdir(parents=True, exist_ok=True); c = Clean(names, private); b = f.read_bytes()
    if f.suffix in ('.jsonl', '.record') or f.suffix == '.json':
        try: recs = [json.loads(b)] if f.suffix == '.json' else [json.loads(l) for l in b.split(b'\n') if l.strip()]
        except ValueError: recs = None
        if recs is not None:
            keep = []; gone = set()
            for o in recs:
                if isinstance(o, dict) and f.suffix != '.json':
                    if o.get('type') in DROP or (isinstance(o.get('attachment'), dict) and o['attachment'].get('type') in DROPATT): c.n['harness records'] += 1; continue
                    m = (o.get('message') or {}); m = m if isinstance(m, dict) else {}
                    for x in m.get('content') if isinstance(m.get('content'), list) else []:
                        if x.get('type') == 'tool_use' and x.get('name') == 'ListAgents': gone.add(x['id'])
                        if x.get('type') == 'tool_result' and x.get('tool_use_id') in gone:
                            x['content'] = '[removed: list of the sessions on this PC]'; o['toolUseResult'] = '[removed]'; c.n['session lists'] += 1
                keep.append(c.walk(o))
            text = '\n'.join(json.dumps(o, ensure_ascii=False, indent=1 if f.suffix == '.json' else None) for o in keep) + '\n'
            d.write_bytes(text.encode('utf-8', 'surrogatepass'))
            return c.n
    if b[:8] == b'\x89PNG\r\n\x1a\n' and 'tool-results' in rel.parts:
        d.with_name(d.name + '.removed.txt').write_text(f'screenshot removed, sha256 {hashlib.sha256(b).hexdigest()}\n'); c.n['screenshots'] += 1; return c.n
    if b'\0' in b[:8000]: d.write_bytes(b); c.n['binary files kept'] += 1; return c.n
    d.write_bytes(c.text(b.decode('utf-8', 'surrogateescape')).encode('utf-8', 'surrogateescape')); return c.n
def personal():
    """[(pattern, replacement)] of PATTERNS. No message of this script shows a pattern."""
    need = f'{PATTERNS}: the personal patterns are needed, see --help'
    if not PATTERNS.is_file():
        raise SystemExit(need)
    try:
        rules = tomllib.loads(PATTERNS.read_text()).get('rules')
        if rules:
            return [(re.compile(p), r) for p, r in rules]
    except (tomllib.TOMLDecodeError, re.error, TypeError, ValueError):
        raise SystemExit(f'{PATTERNS}: not rules = [["regex", "replacement"], ...]') from None
    raise SystemExit(need)


def left(dst, private):
    """[(rule number, file)] where a personal pattern matches the result, its path included."""
    out = []
    for f in sorted(dst.rglob('*')):
        if not f.is_file():
            continue
        name = f.relative_to(dst).as_posix()
        text = name + '\n' + f.read_bytes().decode('utf-8', 'surrogateescape')
        for no, (p, _) in enumerate(private, 1):
            if p.search(text):
                for q, _ in private:
                    name = q.sub('[match]', name)
                out.append((no, name))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('src', type=Path)
    ap.add_argument('dst', type=Path)
    a = ap.parse_args(argv)
    private = personal()
    src, dst = a.src.resolve(), a.dst.resolve()
    if dst.exists():
        raise SystemExit(f'{dst} exists')
    fs = [f for f in src.rglob('*') if f.is_file() and f.name != 'SHA256SUMS' and f.parent != src]
    with ProcessPoolExecutor(14, mp_context=multiprocessing.get_context('fork')) as pool:
        names = set().union(*pool.map(titles, fs, chunksize=8))
        total = collections.Counter()
        for n in pool.map(one, [(f, names, private, src, dst) for f in fs], chunksize=4):
            total += n
    print(len(fs), 'files')
    for k, v in total.most_common():
        print(v, k)
    bad = left(dst, private)
    for no, name in bad:
        print(f'personal rule {no} still matches: {name}')
    if bad:
        print(f'{len(bad)} matches left: {dst} is not to be published')
    return int(bool(bad))


if __name__ == '__main__':
    sys.exit(main())
