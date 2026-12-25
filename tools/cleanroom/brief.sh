#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# The first message of a lane's author, to stdout: briefs/author.md with the lane filled in, then the notes.
set -euo pipefail
[[ $# == 2 && -f $2 ]] || { echo "usage: brief.sh LANE NOTES_FILE" >&2; exit 2; }
here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
run=$(PYTHONPATH="$here" python3 -c 'import lanetable; print(lanetable.run_dir().name)')
sed -e '1{/SPDX-License-Identifier/d}' -e "s/<LANE>/$1/g" -e "s/<RUN>/$run/g" "$here/briefs/author.md"
printf '\n## Notes for this lane\n\n'
cat "$2"
