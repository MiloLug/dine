#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Writes index.tsv (the authors' sessions) and withheld.tsv (the sessions of the dirty side, by name, size and
hash) of a log that log_build.py laid out.

log_index.py STAGE LOGDIR    into LOGDIR; [lanes], [agents] and withheld come from the run's log.toml
"""
import argparse
import hashlib
import json
import multiprocessing
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from log_build import config, log_dir, transcripts  # noqa: E402


def read(f):
    name, models, ts, data = '', set(), [], Path(f).read_bytes()
    for line in data.split(b'\n'):
        if not line:
            continue
        try:
            o = json.loads(line)
        except ValueError:
            continue
        name = o.get('agentName') or name or o.get('aiTitle') or ''
        if o.get('timestamp'):
            ts.append(o['timestamp'])
        if o.get('type') == 'assistant':
            models.add(o['message'].get('model'))
    return dict(name=name, model=' '.join(sorted(x for x in models if x and x[0] != '<')), start=min(ts)[:16] + 'Z',
                end=max(ts)[:16] + 'Z', bytes=len(data), sha256=hashlib.sha256(data).hexdigest())


def subs(f):
    return len(list((Path(f).with_suffix('') / 'subagents').glob('*.jsonl')))


def row(job):
    f, room, task, spec, commits = job
    d = read(f)
    values = (room, task or d['name'], spec, commits, d['model'], d['start'], d['end'], subs(f), f.stem, d['sha256'])
    return d['start'], '\t'.join(map(str, values))


def subhash(f):
    fs = sorted((f.with_suffix('') / 'subagents').rglob('*.jsonl'), key=lambda x: x.name)
    lines = ''.join(f'{hashlib.sha256(x.read_bytes()).hexdigest()}  {x.name}\n' for x in fs)
    return hashlib.sha256(lines.encode()).hexdigest() if fs else ''


def hidden(f):
    d = read(f)
    values = (d['name'], d['start'], d['end'], subs(f), f.stem, d['bytes'], d['sha256'], subhash(f))
    return d['start'], '\t'.join(map(str, values))


def jobs(log, cfg):
    for lane, commits in cfg.get('lanes', {}).items():
        for f in (log / 'lanes' / lane).rglob('*.jsonl'):
            if 'subagents' not in f.parts and 'file-history' not in f.parts:
                yield f, lane, lane, f'rewrite/{lane}.md', commits
    for agent, about in cfg.get('agents', {}).items():
        for f in (log / 'agents-in-the-checkout').glob(f'agent-{agent}*.jsonl'):
            yield f, 'none (the checkout)', about['task'], '', about['commits']


def index(stage, out):
    cfg = config()
    withheld = []
    for sid in cfg.get('withheld', []):
        found = list(transcripts().glob(sid + '*.jsonl'))
        if len(found) != 1:
            raise SystemExit(f'withheld {sid}: {len(found)} sessions in {transcripts()}')
        withheld += found
    with ProcessPoolExecutor(12, mp_context=multiprocessing.get_context('fork')) as pool:
        rows = sorted(pool.map(row, jobs(log_dir(stage), cfg)))
        kept = sorted(pool.map(hidden, withheld))
    out.mkdir(exist_ok=True)
    (out / 'index.tsv').write_text('room\ttask\tspec\tcommits\tmodels\tstart\tend\tsubagents\tsession\tsha256\n'
                                   + ''.join(x + '\n' for _, x in rows))
    (out / 'withheld.tsv').write_text('session name\tstart\tend\tsubagents\tsession\tbytes\tsha256\tsubagents_sha256\n'
                                      + ''.join(x + '\n' for _, x in kept))
    print(len(rows), len(kept))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('stage')
    ap.add_argument('logdir', type=Path)
    a = ap.parse_args(argv)
    index(a.stage, a.logdir)


if __name__ == '__main__':
    sys.exit(main())
