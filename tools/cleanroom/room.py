#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Build the clean room from the dirty checkout. Runs on the dirty side.

room.py init ROOM --prep SHA --areas AREAS.json --names NAMES.txt
    extracts the prep commit and the forks' HEADs, makes the room-only edits, writes info/exclude;
    the root commits are left to the caller.
room.py inputs ROOM            copies third_party, toolchains, AOSP trees and agents.
room.py guard ROOM --sets DIR --areas AREAS.json --shas FILE --upstream FILE --names FILE [--force]
    writes .cleanroom/ (with flag-settings.json, the guards for --settings) and .claude/settings.local.json;
    refuses once an area is open.
room.py deny ROOM PATH...      adds read denials for more dirty paths (a dirty session's scratchpad).
room.py run-settings ROOM RUN_SETTINGS.json
    merges the guards into an orchestrator run's settings.json, which orch passes as --settings.
"""
import argparse
import glob
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cleanroom import digest, variants  # noqa: E402
from fingerprints import is_decl  # noqa: E402

REAL = Path(__file__).resolve().parents[2]
HOME = Path.home()
CLAUDE = HOME / '.claude'
PROJECT = '-static-projects-mine-dine'
MARK = '[rewrite target]'
OLD_LINE_MIN = 20
SESSIONS = ['atl-clean']
WEB = ['android.googlesource.com', 'developer.android.com', 'source.android.com', 'developer.apple.com',
       'freebsoft.org', 'mesonbuild.com', 'registry.khronos.org', 'docs.vulkan.org', 'pypi.org',
       'files.pythonhosted.org']
# Files room sessions must not write. A repo's config can name a program its git runs (core.fsmonitor, filter
# drivers), and the guard and swap.py run git outside the sandbox.
PROTECTED = ['tools/dine', '.git/config', 'dine-atl/.git/config']
STRINGS = ['gitlab.com', 'milolug/dine-atl', 'milolug/dine-art', 'translation_layer.git', 'translation-layer.git']
DIRTY_SCRATCH = ['/tmp/claude-1000/-static-projects-mine-dine', '/tmp/dine-dbg']
# Caches that hold compiled or indexed copies of the dirty builds.
CACHES = ['art', 'lldb', 'clang', 'claude', 'claude-cli-nodejs']


def sh(*args, cwd=None, **kw):
    return subprocess.run(args, cwd=cwd, check=True, **kw)


def extract(repo, rev, dest):
    dest.mkdir(parents=True, exist_ok=True)
    archive = subprocess.Popen(['git', '-C', str(repo), 'archive', rev], stdout=subprocess.PIPE)
    sh('tar', '-x', '-C', str(dest), stdin=archive.stdout)
    if archive.wait():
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
     "- Last merge: upstream d658957d (2026-10-20); hand ports start there.\n", ''),
    ('tools/dine',
     'PYTHONPATH="$root/tools/py${PYTHONPATH:+:$PYTHONPATH}" exec "$py" -m dine "$@"\n',
     '# Excluded from the guard\'s Bash runner and the sandbox, so it redacts its own output, failures included.\n'
     'PYTHONPATH="$root/tools/py${PYTHONPATH:+:$PYTHONPATH}" "$py" -m dine "$@" 2>&1 |\n'
     '  /usr/bin/python3 -I "$root/tools/cleanroom/filter.py"\n'),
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
    for base in ('notes', 'dine-atl/doc', 'dine-atl/tests', 'docs', 'tests'):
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


def cmd_init(a):
    room = Path(a.room)
    if room.exists() and any(room.iterdir()):
        raise SystemExit(f'{room} is not empty')
    areas = json.loads(Path(a.areas).read_text())
    targets = [t for ar in areas for t in ar['targets']]
    extract(REAL, a.prep, room)
    extract(REAL / 'dine-atl', 'HEAD', room / 'dine-atl')
    extract(REAL / 'dine-art', 'HEAD', room / 'dine-art')
    (room / '.gitmodules').unlink(missing_ok=True)
    for rel, old, new in ROOM_EDITS:
        replace(room / rel, old, new)
    names = [n.strip() for n in Path(a.names).read_text().split() if n.strip()]
    old = set()
    for t in targets:
        for line in (REAL / 'dine-atl' / t).read_text(errors='replace').split('\n'):
            line = ' '.join(line.split())
            if len(line) >= OLD_LINE_MIN and not is_decl(line):
                old.add(line)
    print(f'notes redacted: {redact_notes(room, targets, names, old)} files')
    for repo in (room, room / 'dine-atl', room / 'dine-art'):
        sh('git', 'init', '-q', '-b', 'main', str(repo))
    excl = room / '.git/info/exclude'
    excl.write_text(excl.read_text() + ''.join(f'/{d}/\n' for d in
                    ('dine-atl', 'dine-art', 'third_party', 'out', '.venv', '.cleanroom', '.claude')))
    excl = room / 'dine-atl/.git/info/exclude'
    excl.write_text(excl.read_text() + ''.join(f'/{t}\n' for t in targets))
    print(f'room extracted at {room}: {len(targets)} targets excluded; make the root commits next')


def copy(src, dest):
    if not src.exists():
        print(f'skip {src}: missing')
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    sh('cp', '-a', str(src), str(dest))


def cmd_inputs(a):
    room = Path(a.room)
    copy(REAL / 'third_party', room / 'third_party')
    for g in (room / 'third_party').rglob('.git'):
        shutil.rmtree(g) if g.is_dir() else g.unlink()
    for d in ('xcode27', 'xcode27-re', 'ios-symbols', 'downloads', 'aosp'):
        copy(REAL / 'out' / d, room / 'out' / d)
    for d in ('tools', 'lldb', 'ext', 'accord-head'):
        copy(REAL / 'out' / d, room / 'out' / d)
    shutil.copytree(REAL / '.claude/agents', room / '.claude/agents', dirs_exist_ok=True)
    sh('uv', 'sync', cwd=room)


def mount_aliases(paths):
    """Other mount points of the filesystems that hold paths (WSL mounts / again at /mnt/wslg/distro)."""
    mounts = []
    for line in Path('/proc/self/mountinfo').read_text().splitlines():
        f = line.split()
        mounts.append((f[2], f[4].replace('\\040', ' ')))
    def holder(path):
        best = max((m for m in mounts if path == m[1] or path.startswith(m[1].rstrip('/') + '/')), key=lambda m: len(m[1]))
        return best
    out = set()
    for path in paths:
        dev, point = holder(str(path))
        out |= {m[1] for m in mounts if m[0] == dev and m[1] != point}
    return sorted(out)


def denied_roots(room):
    own = '-' + str(room).strip('/').replace('/', '-')
    roots = [str(REAL), *(str(CLAUDE / d) for d in (
        'plans', 'file-history', 'todos', 'history.jsonl', 'jobs', 'tasks', 'sessions', 'backups', 'paste-cache',
        'debug', 'daemon.log', 'telemetry', 'teams', 'uploads', 'downloads', 'feedback'))]
    roots += sorted(p for p in glob.glob(str(CLAUDE / 'projects' / '*')) if Path(p).name != own)
    roots += [p for p in glob.glob('/tmp/claude-1000/s/*')]
    roots += DIRTY_SCRATCH
    roots += [str(HOME / '.cache' / c) for c in CACHES]
    roots += [m for m in mount_aliases([REAL, HOME, '/tmp/claude-1000']) if m not in ('/',)]
    return roots


def cmd_guard(a):
    room = Path(a.room).resolve()
    cr = room / '.cleanroom'
    state = cr / 'state.json'
    if state.exists() and json.loads(state.read_text()).get('swapped') and not a.force:
        raise SystemExit('an area is open: guard would reset the swaps and deny the live sessions\' scratch dirs; '
                         'use room.py deny, or --force')
    cr.mkdir(exist_ok=True)
    sets = Path(a.sets)
    shutil.copy(sets / 'fingerprints', cr / 'fingerprints')
    shutil.copytree(sets / 'hidden', cr / 'hidden', dirs_exist_ok=True)
    shutil.copy(sets / 'hashes.json', cr / 'hashes.json')
    shutil.copy(a.areas, cr / 'areas.json')
    shutil.copy(a.shas, cr / 'shas.txt')
    shutil.copy(a.upstream, cr / 'upstream-files.txt')
    names = [n for n in Path(a.names).read_text().split() if n]
    (cr / 'names').write_text(''.join(digest(n) + '\n' for n in names))
    roots = denied_roots(room)
    parents = ['/', '/static', '/static/projects', '/static/projects/mine', str(HOME), '/tmp', '/tmp/claude-1000',
               '/tmp/claude-1000/s']
    cfg = {'room': str(room), 'real': str(REAL), 'parents': parents, 'denied_roots': roots, 'strings': STRINGS,
           'web_domains': WEB, 'sessions': SESSIONS,
           # The orchestrator's run settings: run-settings can't write config.json from inside the sandbox.
           'run_settings': [str(room / '.orchestrator/atl-clean/settings.json')]}
    (cr / 'config.json').write_text(json.dumps(cfg, indent=1) + '\n')
    (cr / 'state.json').write_text(json.dumps({'swapped': []}) + '\n')

    areas = json.loads(Path(a.areas).read_text())
    targets = [str(room / 'dine-atl' / t) for ar in areas for t in ar['targets']]
    deny_paths = roots + targets
    guard = f'/usr/bin/python3 -I {room}/tools/cleanroom/guard.py'
    real_settings = json.loads((REAL / '.claude/settings.local.json').read_text())
    allow = [rule.replace(str(REAL) + '/', str(room) + '/') for rule in real_settings['permissions']['allow']]
    # The guard runs sandboxed Bash under filter.py; default mode would ask for every such call.
    allow.append(f'Bash(/usr/bin/python3 -I {room}/tools/cleanroom/filter.py --run -- *)')
    settings = {
        'permissions': {
            'allow': allow,
            'deny': ['WebSearch', 'mcp__*', 'ListMcpResourcesTool', 'ReadMcpResourceTool', 'ReadMcpResourceDirTool',
                     *(f'Read(/{p}/**)' for p in roots), *(f'Read(/{p})' for p in deny_paths),
                     *(f'Edit(/{room}/{d}/**)' for d in ('.claude', '.cleanroom', 'tools/cleanroom')),
                     *(f'Edit(/{room}/{f})' for f in PROTECTED)],
        },
        'sandbox': {
            'enabled': True, 'failIfUnavailable': True, 'allowUnsandboxedCommands': False,
            'excludedCommands': excluded_commands(room),
            'filesystem': {'denyRead': deny_paths,
                           'denyWrite': [str(room / d) for d in ('.claude', '.cleanroom', 'tools/cleanroom', *PROTECTED)]},
            'network': {'allowedDomains': WEB},
        },
        'hooks': {ev: [{'matcher': '*', 'hooks': [{'type': 'command', 'command': guard, 'timeout': 30}]}]
                  for ev in ('PreToolUse', 'PostToolUse', 'PostToolUseFailure')},
        'env': {'DINE_DBG_DIR': str(room / 'out/dbg'), 'DINE_ROOT': str(room),
                'DINE_LINUX_PREFIX': str(room / 'out/linux/prefix')},
        'worktree': {'bgIsolation': 'none'},
    }
    (room / '.claude').mkdir(exist_ok=True)
    (room / '.claude/settings.local.json').write_text(json.dumps(settings, indent=2) + '\n')
    # The CLI takes excludedCommands only from trusted settings tiers; the probe checks --settings is one.
    flag = {k: settings[k] for k in ('permissions', 'sandbox', 'hooks', 'env')}
    (cr / 'flag-settings.json').write_text(json.dumps(flag, indent=2) + '\n')
    print(f'guard written: {len(roots)} denied roots, {len(targets)} hidden targets')


def excluded_commands(room):
    """Commands outside the Bash sandbox and the guard's Bash runner. orch.py runs `claude --bg` and
    `claude agents`, which need ~/.claude beyond the sandbox. The CLI excludes no command that starts
    with VAR=value or env, whatever the pattern: hence `tools/dine --release`."""
    return ['tools/dine *', f'{room}/tools/dine *', 'tools/cleanroom/swap.py *', f'{room}/tools/cleanroom/swap.py *',
            'python3 ~/.claude/skills/orchestrate/orch.py *', f'python3 {CLAUDE}/skills/orchestrate/orch.py *']


def settings_files(room):
    """Every settings file that carries the room's guards: swap and deny keep them all in step."""
    cfg = json.loads((room / '.cleanroom/config.json').read_text())
    return [room / '.claude/settings.local.json', room / '.cleanroom/flag-settings.json',
            *(Path(p) for p in cfg.get('run_settings', []))]


def cmd_run_settings(a):
    room = Path(a.room).resolve()
    flag = json.loads((room / '.cleanroom/flag-settings.json').read_text())
    path = Path(a.settings).resolve()
    s = json.loads(path.read_text()) if path.exists() else {}
    s.update(flag)
    path.write_text(json.dumps(s, indent=2) + '\n')
    cfg_path = room / '.cleanroom/config.json'
    cfg = json.loads(cfg_path.read_text())
    if str(path) not in cfg.setdefault('run_settings', []):
        cfg['run_settings'].append(str(path))
        cfg_path.write_text(json.dumps(cfg, indent=1) + '\n')
    print(f'{path}: guards merged')


def cmd_deny(a):
    room = Path(a.room).resolve()
    cfg_path = room / '.cleanroom/config.json'
    cfg = json.loads(cfg_path.read_text())
    files = {f: json.loads(f.read_text()) for f in settings_files(room) if f.exists()}
    for p in a.paths:
        p = str(Path(p).resolve())
        if p not in cfg['denied_roots']:
            cfg['denied_roots'].append(p)
            for s in files.values():
                s['permissions']['deny'] += [f'Read(/{p}/**)', f'Read(/{p})']
                s['sandbox']['filesystem']['denyRead'].append(p)
    for f, s in files.items():
        f.write_text(json.dumps(s, indent=2) + '\n')
    cfg_path.write_text(json.dumps(cfg, indent=1) + '\n')
    print(f'denied roots: {len(cfg["denied_roots"])}')


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('init')
    p.add_argument('room')
    p.add_argument('--prep', required=True)
    p.add_argument('--areas', required=True)
    p.add_argument('--names', required=True)
    p = sub.add_parser('inputs')
    p.add_argument('room')
    p = sub.add_parser('guard')
    p.add_argument('room')
    p.add_argument('--sets', required=True)
    p.add_argument('--areas', required=True)
    p.add_argument('--shas', required=True)
    p.add_argument('--upstream', required=True)
    p.add_argument('--names', required=True)
    p.add_argument('--force', action='store_true')
    p = sub.add_parser('deny')
    p.add_argument('room')
    p.add_argument('paths', nargs='+')
    p = sub.add_parser('run-settings')
    p.add_argument('room')
    p.add_argument('settings')
    a = ap.parse_args()
    return {'init': cmd_init, 'inputs': cmd_inputs, 'guard': cmd_guard, 'deny': cmd_deny,
            'run-settings': cmd_run_settings}[a.cmd](a)


if __name__ == '__main__':
    sys.exit(main())
