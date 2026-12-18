#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""stdin to stdout through the clean room's redaction, line by line. The room's tools/dine pipes its
output here, so failing builds and tests are redacted too."""
import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cleanroom import Room, find_room  # noqa: E402


def main():
    lines = io.TextIOWrapper(sys.stdin.buffer, errors='replace')
    try:
        room = Room(find_room(__file__))
    except Exception as e:  # Fail closed: drain the output, print none of it.
        print(f'clean room: output withheld, the filter failed: {e!r}', flush=True)
        for _ in lines:
            pass
        return 0
    for line in lines:
        text, _ = room.redact_text(line.rstrip('\n'))
        print(text, flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
