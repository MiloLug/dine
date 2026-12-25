#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Lays out the log of a clean-room run under STAGE/<run>-log, from the archives that archive.py made in
out/cleanroom/<run>/. Copies only; the log's files are byte for byte the originals. A room's git copies are the
exception: each becomes its commit, its file list and the files that no pushed branch of ours holds.

log_build.py STAGE    reads log.toml in the run's folder:
    reports = ["p8/final-report.md"]                     # paths under out/cleanroom/<run>/
    withheld = ["<session id>"]                          # sessions of the dirty side, for log_index.py
    [lanes]
    L1 = "dine-atl 5d1cf350"                             # lane = its commits; each has an archive
    [agents]                                             # clean authors that ran as agents of a session
    "<agent id>" = {task = "...", commits = "..."}
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lanetable  # noqa: E402
from lanetable import REAL  # noqa: E402

ENV = {**os.environ, 'GIT_CONFIG_GLOBAL': '/dev/null', 'GIT_CONFIG_NOSYSTEM': '1'}
GIT = {'dine': REAL / '.git', 'dine-atl': REAL / '.git/modules/dine-atl', 'dine-art': REAL / '.git/modules/dine-art'}


def config():
    path = lanetable.run_dir() / 'log.toml'
    if not path.is_file():
        raise SystemExit(f'no {path}: see log_build.py --help')
    return tomllib.loads(path.read_text())


def log_dir(stage):
    return Path(stage).resolve() / f'{lanetable.run_dir().name}-log'


def transcripts():
    """Where the CLI keeps the sessions of this checkout."""
    return Path.home() / '.claude/projects' / re.sub(r'[^A-Za-z0-9]', '-', str(REAL))


def git(d, *args):
    return subprocess.run(['git', '--git-dir', str(d), *args], capture_output=True, check=True, env=ENV).stdout


def room_base(tar, out, pushed):
    """out/<repo>/: what the git copies in an archive's room-base-git.tar.zst held."""
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(['tar', '--zstd', '-xf', str(tar), '-C', tmp], check=True)
        for repo in GIT:
            d = Path(tmp) / 'git' / repo
            o = out / repo
            o.mkdir(parents=True)
            commits = git(d, 'rev-list', '--all').decode().split()
            assert len(commits) == 1, commits
            (o / 'commit.txt').write_bytes(f'{commits[0]}\n'.encode() + git(d, 'cat-file', 'commit', commits[0]))
            tree = git(d, 'ls-tree', '-r', '-z', '--full-tree', commits[0]).split(b'\0')[:-1]
            (o / 'files.txt').write_bytes(b'\n'.join(tree) + b'\n')
            new = sorted({x.split(b'\t')[0].split()[2].decode() for x in tree if x.split()[1] == b'blob'} - pushed[repo])
            for h in new:
                (o / 'blobs').mkdir(exist_ok=True)
                (o / 'blobs' / h).write_bytes(git(d, 'cat-file', 'blob', h))
            print(out.parent.name, repo, len(tree), 'files,', len(new), 'kept')


def build(stage):
    cfg = config()
    archives = REAL / 'out/cleanroom' / lanetable.run_dir().name
    out = log_dir(stage)
    if out.exists():
        raise SystemExit(f'{out} exists')
    missing = [str(archives / lane) for lane in cfg.get('lanes', {}) if not (archives / lane / 'state.json').is_file()]
    missing += [str(archives / p) for p in cfg.get('reports', []) if not (archives / p).is_file()]
    agents = {a: list(transcripts().glob(f'*/subagents/agent-{a}*')) for a in cfg.get('agents', {})}
    missing += [f'agent {a} in {transcripts()}' for a, found in agents.items() if not found]
    if missing:
        raise SystemExit('not there:\n  ' + '\n  '.join(missing))
    pushed = {r: {x.split()[0] for x in git(d, 'rev-list', '--objects', '--remotes=origin').decode().splitlines()}
              for r, d in GIT.items()}
    skip = shutil.ignore_patterns('*.pyc', '__pycache__', 'room-base-git.tar.zst')
    for lane in cfg.get('lanes', {}):
        shutil.copytree(archives / lane, out / 'lanes' / lane, ignore=skip, symlinks=True)
        room_base(archives / lane / 'room-base-git.tar.zst', out / 'lanes' / lane / 'room-base', pushed)
    for p in cfg.get('reports', []):
        (out / 'reports' / p).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(archives / p, out / 'reports' / p)
    (out / 'agents-in-the-checkout').mkdir(parents=True, exist_ok=True)
    for found in agents.values():
        for f in found:
            shutil.copy2(f, out / 'agents-in-the-checkout' / f.name)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('stage')
    build(ap.parse_args(argv).stage)


if __name__ == '__main__':
    sys.exit(main())
