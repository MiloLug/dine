#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Output through the clean room's redaction, line by line, so failing commands are redacted too.

filter.py              stdin to stdout; the room's tools/dine pipes its output here.
filter.py --run -- CMD runs CMD in $SHELL with stdout and stderr merged and filtered, adds a count line when
                       it redacted any, and exits with CMD's status. The guard runs sandboxed Bash this way.
"""
import os
import select
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cleanroom import Room, find_room, note  # noqa: E402

# A background job keeps the pipe open after CMD exits; its output past this many seconds is not waited for.
DRAIN = 1.0


def withheld(e):
    sys.stdout.buffer.write(f'clean room: output withheld, the filter failed: {e!r}\n'.encode())
    sys.stdout.buffer.flush()


def room():
    r = Room(find_room(__file__))
    r.redact_text('')  # Reads every set now: a broken one fails before anything runs or prints.
    return r


def redact(r, chunks, out):
    """Writes the lines of the byte chunks redacted; returns how many changed."""
    n, rest = 0, b''
    for chunk in chunks:
        *lines, rest = (rest + chunk).split(b'\n')
        for line in lines:
            n += _line(r, line, out)
    if rest:
        n += _line(r, rest, out)
    return n


def _line(r, raw, out):
    text, n = r.redact_text(raw.decode('utf-8', errors='replace'))
    out.write(text.encode('utf-8') + b'\n')
    out.flush()
    return n


def _child_output(proc):
    fd = proc.stdout.fileno()
    exited = None
    while True:
        if exited is None and proc.poll() is not None:
            exited = time.monotonic()
        wait = 0.1 if exited is None else exited + DRAIN - time.monotonic()
        if wait < 0:
            return
        if select.select([fd], [], [], wait)[0]:
            chunk = os.read(fd, 65536)
            if not chunk:
                return
            yield chunk


def run(cmd):
    try:
        r = room()
    except Exception as e:
        withheld(e)
        return 1
    shell = os.environ.get('SHELL') or '/bin/bash'
    # nonomatch: an unmatched glob stays a word, as in the CLI's own shell.
    argv = [shell, '-o', 'nonomatch', '-c', cmd] if os.path.basename(shell) == 'zsh' else [shell, '-c', cmd]
    proc = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    try:
        n = redact(r, _child_output(proc), sys.stdout.buffer)
        if n:
            sys.stdout.buffer.write(note(n).encode() + b'\n')
            sys.stdout.buffer.flush()
    except Exception as e:
        proc.kill()
        try:
            withheld(e)
        except OSError:
            pass
        return 1
    proc.stdout.close()
    rc = proc.wait()
    return 128 - rc if rc < 0 else rc


def main():
    if sys.argv[1:3] == ['--run', '--'] and len(sys.argv) == 4:
        return run(sys.argv[3])
    try:
        try:
            r = room()
        except Exception as e:  # Fail closed: drain the output, print none of it.
            withheld(e)
            for _ in iter(lambda: os.read(0, 65536), b''):
                pass
            return 0
        redact(r, iter(lambda: os.read(0, 65536), b''), sys.stdout.buffer)
    except BrokenPipeError:
        # The reader left (tools/dine … | head): no traceback, and none at exit for the unflushed buffer.
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
