#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Rooms of the parallel clean-room run (notes/GPL-purge/parallel-run.md). Runs on the dirty side.

A room is a mount namespace: its tree is mounted at this checkout's path, and nothing else of the disk that
could show old code exists inside. Its tree is dine-rooms/<lane>; its transcripts, settings and line sets are
in dine-rooms/.state/<lane>, of which the room sees only the CLI's config dir.

lanes.py create LANE [--rev REV]     the tree of REV (default HEAD) with skeletons for the lane's files
lanes.py run [--net] LANE -- CMD     runs CMD in the room; without --net only a loopback of its own
lanes.py author LANE MESSAGE_FILE    starts the lane's author session on the message
lanes.py resume LANE MESSAGE_FILE    sends the author session another message
lanes.py scan LANE                   looks for compiled copies of the lane's old code in the room
lanes.py destroy LANE [--yes]        prints what it would delete; deletes it with --yes

A LANE that starts with "probe" has no files of its own: the whole tree, for measuring, never for an author.
Commands print a session's result, not its transcript.

Never run git from here on a room's own .git, which its author can write: its config names programs. The copy in
dine-rooms/.state/<lane>/git/{dine,dine-atl,dine-art} is for that:
git --git-dir=<copy> --work-tree=<the room's repo> diff
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import compiled  # noqa: E402
import private_names  # noqa: E402
import room as roomtool  # noqa: E402
import skeleton  # noqa: E402
import slots  # noqa: E402
from cleanroom import web_domains  # noqa: E402
from fingerprints import is_decl, lane_sets  # noqa: E402
from lanetable import ATL, REAL, ROOMS, lane_targets  # noqa: E402

STATE = ROOMS / '.state'
HOME = Path.home()
TOKEN = HOME / 'CLAUDE-TOKEN.env'
TOKEN_VAR = 'CLAUDE_CODE_OAUTH_TOKEN'
REPOS = ('', 'dine-atl', 'dine-art')
# commondir can point git at another config.
GIT_READ_ONLY = ('config', 'hooks', 'commondir')
HEADERS = 'src/api-impl-jni/generated_headers'
# Read by every room, written by none.
SHARED = ['.venv', 'third_party', *(f'out/{d}' for d in ('aosp', 'xcode27', 'xcode27-re', 'ios-symbols', 'accord-head',
                                                         'lldb', 'downloads', 'tools', 'ext'))]
# Empty in every room: near copies of dine-atl's bionic_compat.c and of util.c's log functions, and the history that
# holds them.
HIDDEN = [f'third_party/bionic_translation/{d}' for d in ('main_executable', 'wrapper', '.git')]
# What dine-atl's builds read of the other builds' output. Their own output stays out: PREFIX_OUT, and the rest of out/ios.
IOS_IN = ['include', 'lib/pkgconfig', 'lib/graphene-1.0', 'lib/libgraphene-1.0.a']
PREFIX_OUT = ['bin/android-translation-layer', 'include/atl', 'share/atl', 'lib/java/dex/android_translation_layer',
              'lib/libandroid.so', 'lib/libandroid.so.0']
RULES = ('comments', 'verify', 'design', 'delete', 'git')
NO_PHONE = '\n\nThis checkout is a room without the phone: only the targets gtk and headless exist here.\n'
# AOSP's test data that no zip reader opens; compiled.copies reports what it can't read.
BROKEN = ('/tests/resources/Broken_entry_data.jar', '/libziparchive/testdata/bad_filename.zip',
          '/libziparchive/testdata/crash.apk')
DISALLOWED = ['WebSearch', 'mcp__*', 'ListMcpResourcesTool', 'ReadMcpResourceTool', 'ReadMcpResourceDirTool']
JOBS = 6
OLD_LINE_MIN = 20

ROOM_EDITS = roomtool.ROOM_EDITS + [
    ('tools/dine',
     'PYTHONPATH="$root/tools/py${PYTHONPATH:+:$PYTHONPATH}" exec "$py" -m dine "$@"\n',
     'export PYTHONPATH="$root/tools/py${PYTHONPATH:+:$PYTHONPATH}"\n'
     '# Suites share the machine with the other rooms: each waits for one of its slots.\n'
     'if [[ ${1:-} == test && ${2:-} != unit ]]; then\n'
     '  # the CLI sandbox\'s proxy; GStreamer sends even loopback requests to it\n'
     '  unset http_proxy https_proxy all_proxy HTTP_PROXY HTTPS_PROXY ALL_PROXY\n'
     '  exec python3 "$root/tools/cleanroom/slots.py" run -- "$py" -m dine "$@"\n'
     'fi\n'
     'exec "$py" -m dine "$@"\n'),
    # bionic's sources are HIDDEN; the prefix has it built.
    ('tools/libexec/build-linux-stack.sh', 'stages=(bionic art opensles atl atl-headless)',
     'stages=(art opensles atl atl-headless)'),
]


def paths(lane):
    if not lane or '/' in lane or lane.startswith('.'):
        raise SystemExit(f'not a lane: {lane!r}')
    return ROOMS / lane, STATE / lane


def targets_of(lane):
    if lane == 'T':
        raise SystemExit('room T needs a tree without wolfSSL first: P9 in notes/GPL-purge/parallel-run.md')
    return [] if lane.startswith('probe') else lane_targets(lane)


def sh(*args, **kw):
    return subprocess.run([str(a) for a in args], check=True, **kw)


def git(repo, *args):
    return subprocess.run(['git', '-C', str(repo), *args], check=True, capture_output=True, text=True).stdout


# the namespace

def namespace(lane, net=False, extra=()):
    """bwrap's options. Everything the room can reach is listed here."""
    room, state = paths(lane)
    ro = ['/usr', '/etc', '/opt', '/sys', '/var/cache/fontconfig', os.path.realpath('/etc/resolv.conf'),
          HOME / '.local/share/uv/python', HOME / '.local/share/claude', HOME / '.swiftpm/swift-sdks']
    out = ['--unshare-pid', '--unshare-ipc', '--unshare-uts', '--die-with-parent', '--clearenv']
    if not net:
        out.append('--unshare-net')
    out += ['--proc', '/proc', '--dev', '/dev', '--tmpfs', '/tmp', '--tmpfs', '/home', '--tmpfs', '/run', '--tmpfs', '/var',
            '--symlink', 'usr/lib', '/lib', '--symlink', 'usr/lib', '/lib64', '--symlink', 'usr/bin', '/bin',
            '--symlink', 'usr/bin', '/sbin', '--dir', '/var/tmp']
    for path in ro:
        out += ['--ro-bind', path, path]
    runtime = f'/run/user/{os.getuid()}'
    out += ['--perms', '0700', '--dir', runtime,
            '--bind', room, REAL, '--bind', state / 'claude', HOME / '.claude']
    for name in ('settings.json', 'rules', 'agents', 'skills'):
        out += ['--ro-bind', state / 'claude' / name, HOME / '.claude' / name]
    for name in SHARED:
        out += ['--ro-bind', REAL / name, REAL / name]
    for name in HIDDEN:
        out += ['--tmpfs', REAL / name]
    out += ['--ro-bind', REAL / 'tools/cleanroom', REAL / 'tools/cleanroom', '--ro-bind', slots.DIR, slots.DIR]
    # The CLI runs git and hooks outside its sandbox, so nothing in the room may choose their programs. A mount
    # point can't be renamed: hence one for each repo and its .git.
    for repo in REPOS:
        git_dir = Path(repo, '.git')
        if not (room / git_dir / 'commondir').exists() and (state / 'state.json').exists():
            raise SystemExit(f'{room / git_dir}/commondir is missing: destroy the room and create it again')
        if (room / git_dir / 'commondir').exists():
            out += ['--bind', room / repo, REAL / repo] if repo else []
            out += ['--bind', room / git_dir, REAL / git_dir]
            for name in GIT_READ_ONLY:
                out += ['--ro-bind', room / git_dir / name, REAL / git_dir / name]
    if (room / '.claude').exists():
        out += ['--ro-bind', room / '.claude', REAL / '.claude']
    env = {'HOME': HOME, 'USER': HOME.name, 'LOGNAME': HOME.name, 'SHELL': '/bin/bash', 'LANG': 'C.UTF-8',
           'TERM': 'dumb', 'PATH': '/usr/bin', 'XDG_RUNTIME_DIR': runtime,
           'CLAUDE_CONFIG_DIR': HOME / '.claude', 'JOBS': JOBS, 'GIT_CONFIG_GLOBAL': '/dev/null',
           'GIT_CONFIG_COUNT': 2, 'GIT_CONFIG_KEY_0': 'core.fsmonitor', 'GIT_CONFIG_VALUE_0': 'false',
           'GIT_CONFIG_KEY_1': 'core.hooksPath', 'GIT_CONFIG_VALUE_1': '/dev/null'}
    for key, value in env.items():
        out += ['--setenv', key, value]
    return [str(a) for a in [*out, *extra, '--chdir', REAL]]


def in_room(lane, command, net=False, extra=(), secret=None, **kw):
    """subprocess.run of command in the room; secret: variables that stay out of the process list."""
    read, write = os.pipe()
    words = ''.join(f'--setenv\0{k}\0{v}\0' for k, v in (secret or {}).items())
    os.write(write, words.encode())
    os.close(write)
    try:
        # env: bwrap is the room's process 1, whose first environment stays readable in /proc/1/environ
        return subprocess.run(['/usr/bin/bwrap', *namespace(lane, net, extra), '--args', str(read), *map(str, command)],
                              pass_fds=[read], env={}, **kw)
    finally:
        os.close(read)


# create

def settings(lane):
    guard = f'/usr/bin/python3 -I {REAL}/tools/cleanroom/guard.py --lane {lane}'
    domains = web_domains(lane)
    return {
        'permissions': {'deny': [*DISALLOWED, f'Edit(/{HOME}/.claude/**)'], 'allow': [f'WebFetch(domain:{d})' for d in domains]},
        # The room is the boundary for files. The sandbox closes the network: localhost, and hosts off the list.
        'sandbox': {'enabled': True, 'failIfUnavailable': True, 'allowUnsandboxedCommands': False,
                    'autoAllowBashIfSandboxed': True, 'filesystem': {'allowWrite': ['/'], 'denyWrite': [str(HOME / '.claude')]},
                    'network': {'allowedDomains': domains, 'allowAllUnixSockets': True, 'allowLocalBinding': True}},
        'hooks': {'PreToolUse': [{'matcher': '*', 'hooks': [{'type': 'command', 'command': guard, 'timeout': 30}]}]},
        'attribution': {'commit': '', 'pr': ''},
    }


def write_config(lane, state):
    """The CLI's config dir of the room's sessions."""
    config = state / 'claude'
    source = HOME / '.claude'
    (config / 'rules').mkdir(parents=True)
    (config / 'agents').mkdir()
    for name in RULES:
        shutil.copy(source / f'rules/{name}.md', config / 'rules')
    shutil.copy(source / 'agents/reviewer.md', config / 'agents')
    for name in ('commenting', 'changes'):  # the reviewer uses both
        shutil.copytree(source / 'skills' / name, config / 'skills' / name)
    (config / 'settings.json').write_text(json.dumps(settings(lane), indent=1) + '\n')


def old_lines(targets):
    lines = set()
    for t in targets:
        for line in (ATL / t).read_text(errors='replace').split('\n'):
            line = ' '.join(line.split())
            if len(line) >= OLD_LINE_MIN and not is_decl(line):
                lines.add(line)
    return lines


def copy_builds(room):
    """The other builds' output that dine-atl's builds read."""
    prefix = room / 'out/linux/prefix'
    prefix.parent.mkdir(parents=True)
    sh('cp', '-a', REAL / 'out/linux/prefix', prefix)
    for rel in PREFIX_OUT:
        path = prefix / rel
        shutil.rmtree(path) if path.is_dir() and not path.is_symlink() else path.unlink(missing_ok=True)
    for rel in IOS_IN:
        dest = room / 'out/ios' / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        sh('cp', '-a', REAL / 'out/ios' / rel, dest)
    shutil.rmtree(room / 'out/ios/include/atl', ignore_errors=True)
    # meson fetched them at setup; the room's builds have no network
    for sub in (ATL / 'subprojects').iterdir():
        if sub.is_dir() and sub.name != 'packagefiles':
            shutil.copytree(sub, room / 'dine-atl/subprojects' / sub.name, symlinks=True,
                            ignore=shutil.ignore_patterns('.git'))


def create(lane, rev):
    room, state = paths(lane)
    for path in (room, state):
        if path.exists():
            raise SystemExit(f'{path} exists: lanes.py destroy {lane} first')
    targets = targets_of(lane)
    texts, kept, headers = skeleton.generate(targets) if targets else ({}, [], set())
    slots.setup()
    base = {'': git(REAL, 'rev-parse', rev).strip(), 'dine-atl': git(ATL, 'rev-parse', 'HEAD').strip(),
            'dine-art': git(REAL / 'dine-art', 'rev-parse', 'HEAD').strip()}
    for repo, sha in base.items():
        roomtool.extract(REAL / repo, sha, room / repo)
    (room / '.gitmodules').unlink(missing_ok=True)
    for rel, old, new in ROOM_EDITS:
        roomtool.replace(room / rel, old, new)

    for t in targets:
        (room / 'dine-atl' / t).unlink()
        if texts[t] is not None:
            (room / 'dine-atl' / t).write_text(texts[t])
    for name in headers:
        (room / 'dine-atl' / HEADERS / name).unlink(missing_ok=True)
    if targets:
        redacted = roomtool.redact_notes(room, targets, private_names.names(targets), old_lines(targets))
        print(f'notes redacted: {redacted} files', flush=True)

    (room / 'dine-atl/subprojects').mkdir(exist_ok=True)
    copy_builds(room)
    for name in SHARED:
        (room / name).mkdir(parents=True)
    shutil.copytree(REAL / '.claude/agents', room / '.claude/agents')
    for agent in (room / '.claude/agents').glob('*.md'):
        agent.write_text(agent.read_text() + NO_PHONE)
    state.mkdir(parents=True)
    write_config(lane, state)
    found = scan(lane)
    if found:
        raise SystemExit('compiled copies of the old code in the room:\n  ' + '\n  '.join(found))

    if in_room(lane, ['tools/dine', 'linux', 'build', 'atl-java'], stdout=subprocess.DEVNULL).returncode:
        raise SystemExit(f'the first Java build failed: lanes.py run {lane} -- tools/dine linux build atl-java')
    for repo in REPOS:
        sh('git', 'init', '-q', '-b', 'main', room / repo)
    exclude = room / '.git/info/exclude'
    exclude.write_text(exclude.read_text() + ''.join(f'/{d}\n' for d in ('dine-atl', 'dine-art', '.claude')))
    for repo in REPOS:
        git(room / repo, 'add', '-A')
        git(room / repo, 'commit', '-q', '-m', 'Room')
        (room / repo / '.git/commondir').write_text('.\n')
        shutil.copytree(room / repo / '.git', state / 'git' / (repo or 'dine'))
    if targets:
        lane_sets(targets, [room / r for r in REPOS], state / 'sets')
    info = {'lane': lane, 'base': base, 'targets': targets, 'sessions': []}
    (state / 'state.json').write_text(json.dumps(info, indent=1) + '\n')
    print(*(f'kept by exception: {k}' for k in kept), f'room {room}: {len(targets)} files to write', sep='\n')


def scan(lane):
    """Files of the room's own tree that hold compiled code of the lane's old files."""
    room, _ = paths(lane)
    targets = targets_of(lane)
    found = compiled.copies(room, targets, ATL, skip=SHARED) if targets else []
    return [f for f in found if not f.endswith(BROKEN)]


# sessions

def read_state(lane):
    path = paths(lane)[1] / 'state.json'
    if not path.is_file():
        raise SystemExit(f'no room {lane}: lanes.py create {lane}')
    return json.loads(path.read_text())


def token():
    for line in TOKEN.read_text().splitlines():
        key, _, value = line.strip().removeprefix('export ').partition('=')
        if key == TOKEN_VAR and value:
            return value.strip('"\'')
    raise SystemExit(f'{TOKEN} has no {TOKEN_VAR}')


def claude(lane, which, message, extra=()):
    """One `claude -p` turn in the room, on the run's own login token."""
    command = [os.path.realpath(HOME / '.local/bin/claude'), '-p', *which, '--strict-mcp-config', '--output-format', 'json', '--model', 'opus', '--effort', 'medium',
               '--permission-mode', 'auto', '--disallowedTools', *DISALLOWED]
    return in_room(lane, command, net=True, extra=extra, secret={TOKEN_VAR: token()}, input=message, text=True,
                   capture_output=True)


def session(lane, message, resume):
    """One turn of the author session; its JSON result goes to the state dir."""
    info, (_, state) = read_state(lane), paths(lane)
    if resume and not info['sessions']:
        raise SystemExit(f'{lane} has no session yet: lanes.py author')
    if not resume:
        info['sessions'].append(str(uuid.uuid4()))
        (state / 'state.json').write_text(json.dumps(info, indent=1) + '\n')
    sid = info['sessions'][-1]
    r = claude(lane, ['--resume' if resume else '--session-id', sid], message)
    results = state / 'results'
    results.mkdir(exist_ok=True)
    (results / f'{sid}-{len(list(results.iterdir()))}.json').write_text(r.stdout)
    try:
        out = json.loads(r.stdout)
    except json.JSONDecodeError:
        raise SystemExit(f'claude ended with {r.returncode}:\n{r.stdout[-2000:]}\n{r.stderr[-2000:]}') from None
    print(out.get('result', ''))
    print(f'\nsession {sid}: {out.get("subtype")}, {out.get("num_turns")} turns, {out.get("duration_ms", 0) / 60000:.0f} min, '
          f'${out.get("total_cost_usd", 0):.2f}')
    return int(bool(out.get('is_error')) or r.returncode != 0)


def destroy(lane, yes):
    found = [p for p in paths(lane) if p.exists()]
    for path in found:
        if path.is_symlink() or path.resolve().parent not in (ROOMS.resolve(), STATE.resolve()):
            raise SystemExit(f'{path} is not a room of {ROOMS}')
        size = subprocess.run(['du', '-sh', str(path)], capture_output=True, text=True).stdout.split('\t')[0]
        print(f'{"deleting" if yes else "would delete"} {path.resolve()} ({size})')
        if yes:
            shutil.rmtree(path)
    if not found:
        print(f'no room {lane}')


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='verb', required=True)
    p = sub.add_parser('create')
    p.add_argument('lane')
    p.add_argument('--rev', default='HEAD')
    p = sub.add_parser('run')
    p.add_argument('--net', action='store_true')
    p.add_argument('lane')
    p.add_argument('command', nargs=argparse.REMAINDER)
    for verb in ('author', 'resume'):
        p = sub.add_parser(verb)
        p.add_argument('lane')
        p.add_argument('message', type=Path)
    sub.add_parser('scan').add_argument('lane')
    p = sub.add_parser('destroy')
    p.add_argument('lane')
    p.add_argument('--yes', action='store_true')
    a = ap.parse_args()
    if a.verb == 'create':
        return create(a.lane, a.rev)
    if a.verb == 'destroy':
        return destroy(a.lane, a.yes)
    read_state(a.lane)
    if a.verb == 'scan':
        found = scan(a.lane)
        print(*found, f'{len(found)} compiled copies', sep='\n')
        return bool(found)
    if a.verb == 'run':
        command = a.command[1:] if a.command[:1] == ['--'] else a.command
        return in_room(a.lane, command or ['bash'], net=a.net).returncode
    return session(a.lane, a.message.read_text(), a.verb == 'resume')


if __name__ == '__main__':
    sys.exit(main())
