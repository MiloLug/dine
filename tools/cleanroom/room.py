# SPDX-License-Identifier: MIT
"""The clean room's copy of a tree: extracted from a commit, without what sends its readers to upstream or into
rewrite targets."""
import re
import subprocess
from pathlib import Path

from cleanroom import variants

MARK = '[rewrite target]'


def sh(*args, cwd=None, **kw):
    return subprocess.run(args, cwd=cwd, check=True, **kw)


def extract(repo, rev, dest):
    dest.mkdir(parents=True, exist_ok=True)
    with subprocess.Popen(['git', '-C', str(repo), 'archive', rev], stdout=subprocess.PIPE) as archive:
        sh('tar', '-x', '-C', str(dest), stdin=archive.stdout)
    if archive.returncode:
        raise SystemExit(f'git archive {repo} {rev} failed')


def replace(path, old, new):
    text = path.read_text()
    if old not in text:
        raise SystemExit(f'{path}: room edit no longer matches: {old[:60]!r}')
    path.write_text(text.replace(old, new))


ROOM_EDITS = [
    ('CLAUDE.md',
     "- `dine-art/` and `dine-atl/` are git submodules: our forks of art_standalone and\n"
     "  android_translation_layer (`git@github.com:MiloLug/dine-{art,atl}.git`, branch `dine`; remote\n"
     "  `upstream` = gitlab). ART/libcore and ATL changes are made there; the superproject records the\n"
     "  SHAs. **Don't commit or push in them without asking.**\n",
     "- `dine-art/` and `dine-atl/` are our forks of art_standalone and android_translation_layer. In this\n"
     "  room they are nested repos with no remotes and no history; ART/libcore and ATL changes are made\n"
     "  there. **Don't commit in them without asking.**\n"),
    ('CLAUDE.md',
     "- dine-art and dine-atl: upstream isn't merged: read its commits and reimplement the relevant ones\n"
     "  by hand (`notes/decisions.md` has where each one's hand ports start). Keeping our diff small or\n"
     "  merge-friendly is not a goal: refactor freely.\n",
     "- dine-art and dine-atl: keeping our diff small or merge-friendly is not a goal: refactor freely.\n"),
    ('notes/decisions.md',
     "- Our delta: `git diff upstream/master...dine`. Local `master` lags upstream.\n"
     "- Upstream isn't merged: read its commits since the last merge and reimplement the wanted ones\n"
     "  by hand.\n"
     "- Last merge: upstream d658957d (2026-10-20). The clean-room run below covers upstream up to 2db81583; hand\n"
     "  ports start there.\n", ''),
    ('docs/first-run.md',
     " Upstream isn't merged\n"
     "  (`../notes/decisions.md`); to read the commits to port:\n"
     "  `git -C dine-art remote add upstream https://gitlab.com/android_translation_layer/art_standalone.git`,\n"
     "  `git -C dine-atl remote add upstream https://gitlab.com/android_translation_layer/android_translation_layer.git`.\n",
     "\n"),
]


def _identifier(name):
    """A name no English sentence uses as a word: camelCase, snake_case or with digits."""
    return bool(re.search(r'[A-Z_0-9]', name[1:]))


def redact_notes(room, targets, names, old_lines=()):
    """Target line references, private names of targets and copied target lines in notes and docs become
    MARK. Names go everywhere in code spans and fenced blocks, and in prose when they look like identifiers.
    old_lines: normalized target lines; a note line that is one of them, bare or unwrapped, goes whole."""
    stems = sorted({Path(t).name for t in targets}, key=len, reverse=True)
    dirs = {Path(t).name: Path(t).parent.name for t in targets}
    refs = re.compile(r'(?:[\w./-]*/)?(' + '|'.join(map(re.escape, stems)) + r'):\d+(?:[-,]\d+)*')
    private = sorted((n for n in names if n), key=len, reverse=True)
    code = re.compile(r'```.*?```|`[^`\n]+`', re.S)
    word = re.compile(r'(?<![\w$])(' + '|'.join(map(re.escape, private)) + r')(?![\w$])') if private else None
    prose = [n for n in private if _identifier(n)]
    prose_word = re.compile(r'(?<![\w$])(' + '|'.join(map(re.escape, prose)) + r')(?![\w$])') if prose else None
    old = set(old_lines)
    count = 0
    for base in ('notes', 'licensing', 'dine-atl/doc', 'dine-atl/licensing', 'dine-atl/tests', 'docs', 'tests'):
        for p in (room / base).rglob('*.md'):
            text = p.read_text()
            if old:
                text = '\n'.join(MARK if old & variants(line) else line for line in text.split('\n'))

            def ref(m):
                path = m.group(0).rsplit(':', 1)[0] if ':' in m.group(0) else m.group(0)
                name = m.group(1)
                folder = dirs[name]
                # Same file name, other folder (shared/bitmap.c beside gsk/bitmap.c): not a target.
                if '/' in path and Path(path.split(':')[0]).parent.name not in ('', folder):
                    return m.group(0)
                return MARK

            new = refs.sub(ref, text)
            if word:
                parts = []
                last = 0
                for m in code.finditer(new):
                    parts.append(prose_word.sub(MARK, new[last:m.start()]) if prose_word else new[last:m.start()])
                    parts.append(word.sub(MARK, m.group(0)))
                    last = m.end()
                parts.append(prose_word.sub(MARK, new[last:]) if prose_word else new[last:])
                new = ''.join(parts)
            if new != p.read_text():
                count += 1
                p.write_text(new)
    return count
