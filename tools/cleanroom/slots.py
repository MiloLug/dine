#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Suite slots for the whole machine: lock files that every room mounts.

slots.py run [--all] -- COMMAND...    waits for one slot, or for all of them (the integrator's gate), then runs
COMMAND under it. The kernel frees a slot when its holder ends, however it ends.
"""
import argparse
import fcntl
import os
import subprocess
import sys
import time
from pathlib import Path

SLOTS = 3
DIR = Path(__file__).resolve().parents[3] / 'dine-rooms/.slots'
POLL = 0.5


def setup(folder=DIR):
    folder.mkdir(parents=True, exist_ok=True)
    for i in range(SLOTS):
        (folder / str(i)).touch()
    (folder / 'gate').touch()


def _lock(path, how):
    f = open(path)
    try:
        fcntl.flock(f, how)
    except BlockingIOError:
        f.close()
        return None
    return f


def take(every=False, folder=DIR):
    """The held lock files. The gate file is what a waiting --all holds, so that no new suite gets in before it."""
    if every:
        return [_lock(folder / 'gate', fcntl.LOCK_EX), *(_lock(folder / str(i), fcntl.LOCK_EX) for i in range(SLOTS))]
    while True:
        gate = _lock(folder / 'gate', fcntl.LOCK_SH)
        for i in range(SLOTS):
            held = _lock(folder / str(i), fcntl.LOCK_EX | fcntl.LOCK_NB)
            if held:
                gate.close()
                return [held]
        gate.close()
        time.sleep(POLL)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('verb', choices=['run'])
    ap.add_argument('--all', action='store_true')
    ap.add_argument('command', nargs=argparse.REMAINDER)
    a = ap.parse_args()
    command = a.command[1:] if a.command[:1] == ['--'] else a.command
    if not command:
        ap.error('no command')
    start = time.monotonic()
    held = take(a.all)
    print(f'slots: waited {time.monotonic() - start:.0f} s', file=sys.stderr, flush=True)
    env = dict(os.environ)
    if not a.all:
        env.setdefault('DINE_JOBS', str(max(1, (os.cpu_count() or SLOTS) // SLOTS)))
    try:
        return subprocess.run(command, env=env).returncode
    finally:
        for f in held:
            f.close()


if __name__ == '__main__':
    sys.exit(main())
