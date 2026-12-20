# SPDX-License-Identifier: MIT
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import zipfile
from pathlib import Path

from dine import paths

TOOLS = paths.ROOT / 'tools/cleanroom'
sys.path.insert(0, str(TOOLS))
import cleanroom  # noqa: E402
import fingerprints  # noqa: E402
import guard as guardtool  # noqa: E402
import room as roomtool  # noqa: E402

REAL = '/static/projects/mine/dine'
HIDDEN = 'src/api-impl/android/view/Hidden.java'
LATER = 'src/api-impl/android/os/Later.java'
OPEN = 'src/api-impl/android/os/Open.java'
UPFILE = 'src/api-impl/android/os/Upstream.java'
PRIVATE = 'mPrivateHelperMethod'
SECRET = '    mSecretField = computeTheSecretThing(alpha, beta);'
UPSTREAM = 'int upstream_only_marker = magic_upstream_function(1, 2, 3);'
SHA = 'b52baa89'
LATER_LINE = 'int keepMeUnchangedPlease = 1;'
UPSTREAM_MORE = [f'value_{i} = magic_upstream_function_number_{i}(alpha, beta);' for i in range(6)]


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def make_room(base):
    """A scratch room with two areas, guard tools copied in, config like the real one."""
    room = Path(base) / 'room'
    (room / '.cleanroom' / 'hidden').mkdir(parents=True)
    shutil.copytree(TOOLS, room / 'tools/cleanroom', ignore=shutil.ignore_patterns('__pycache__'))
    files = {HIDDEN: f'class Hidden {{\n{SECRET}\n}}\n', LATER: 'class Later {\n    int keepMeUnchangedPlease = 1;\n}\n',
             OPEN: 'class Open {}\n'}
    for rel, text in files.items():
        p = room / 'dine-atl' / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    areas = [{'name': 'C2', 'targets': [HIDDEN]}, {'name': 'C3', 'targets': [LATER]}]
    cfg = {
        'real': REAL,
        'parents': ['/', '/static', '/static/projects', '/static/projects/mine', '/tmp', os.path.expanduser('~')],
        'denied_roots': ['~/.claude/plans', '~/.claude/projects/-static-projects-mine-dine'],
        'strings': ['gitlab.com', 'milolug/dine-atl', 'translation_layer.git'],
        'web_domains': ['developer.android.com', 'android.googlesource.com'],
        'sessions': ['atl-clean'],
    }
    d = room / '.cleanroom'
    (d / 'config.json').write_text(json.dumps(cfg))
    (d / 'areas.json').write_text(json.dumps(areas))
    (d / 'shas.txt').write_text(SHA + '\n')
    (d / 'fingerprints').write_text(''.join(cleanroom.digest(cleanroom.norm(x)) + '\n' for x in [UPSTREAM, *UPSTREAM_MORE]))
    (d / 'hidden' / 'C2').write_text(cleanroom.digest(cleanroom.norm(SECRET)) + '\n')
    (d / 'hidden' / 'C3').write_text(cleanroom.digest('int keepMeUnchangedPlease = 1;') + '\n')
    (d / 'hashes.json').write_text(json.dumps({t: sha(files[t]) for t in (HIDDEN, LATER)}))
    (d / 'upstream-files.txt').write_text(UPFILE + '\n')
    (d / 'names').write_text(cleanroom.digest(PRIVATE) + '\n')
    (room / '.claude').mkdir()
    deny = [f'Read(/{room}/dine-atl/{t})' for t in (HIDDEN, LATER)] + ['Read(//elsewhere/**)']
    guards = json.dumps({
        'permissions': {'deny': deny},
        'sandbox': {'excludedCommands': roomtool.excluded_commands(room.resolve()),
                    'filesystem': {'denyRead': [str(room / 'dine-atl' / t) for t in (HIDDEN, LATER)] + ['/elsewhere']}}})
    (room / '.claude' / 'settings.local.json').write_text(guards)
    (d / 'flag-settings.json').write_text(guards)
    (room / 'run-settings.json').write_text(guards)
    cfg['run_settings'] = [str(room / 'run-settings.json')]
    (d / 'config.json').write_text(json.dumps(cfg))
    (room / 'dine-atl' / '.git' / 'info').mkdir(parents=True)
    (room / 'dine-atl' / '.git' / 'info' / 'exclude').write_text(f'/{HIDDEN}\n/{LATER}\n')
    return room


def wrapped(room, cmd):
    return f'/usr/bin/python3 -I {room.resolve()}/tools/cleanroom/filter.py --run -- {shlex.quote(cmd)}'


def hook(room, event, **data):
    data.setdefault('cwd', str(room))
    data['hook_event_name'] = event
    r = subprocess.run([sys.executable, str(room / 'tools/cleanroom/guard.py')], input=json.dumps(data),
                       capture_output=True, text=True)
    return r.returncode, json.loads(r.stdout) if r.stdout.strip() else None


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.room = make_room(self.tmp.name)
        self.r = cleanroom.Room(self.room)

    def tearDown(self):
        self.tmp.cleanup()


class GuardInputs(Base):
    def denied(self, tool, cwd=None, **inp):
        return self.r.input_reason(tool, inp, cwd or str(self.room))

    def test_denied_commands(self):
        for cmd in [
            "find / -name 'zz-canary*'",
            f'cat {REAL}/notes/zz-canary.md',
            f'grep -r CANARY {REAL}',
            'grep -r CANARY /static/projects/mine',
            'ls /static/projects/mine/*/notes',
            'cat ~/.claude/plans/zz.md',
            'cat $HOME/.claude/projects/-static-projects-mine-dine/x.jsonl',
            f'cat dine-atl/{HIDDEN}',
            'git -C dine-atl fetch upstream',
            'git -C dine-atl log -p --word-diff=porcelain -1',
            'git submodule update',
            'git remote -v',
            'gh pr list',
            'ssh host true',
            'claude logs abc123',
            'claude --resume x',
            'javap -c -p out/x.jar',
            'dexdump classes.dex',
            'objdump -d lib.so',
            'llvm-objdump --disassemble lib.so',
            f'git show {SHA}',
            f'git show {SHA}c0ffee12',
            'javap -p out/x.jar',
            'javap -private -cp a.jar X',
            'curl https://gitlab.com/x/y',
            'cat /mnt/wslg/distro/static/projects/mine/dine/CLAUDE.md',
            'cat /proc/self/root/etc/hostname',
            f'cat /proc/self/cwd/dine-atl/{HIDDEN}',
            'cat /dev/fd/3',
            'cat dine-atl/src/api-impl/android/view/Hid*.java',
            'cat dine-atl/src/api-impl/android/view/Hidde?.java',
            '(cd dine-atl/src/api-impl/android && cat view/Hidden.java)',
            'cd dine-atl/src/api-impl/android/view; cat Hidden.java',
            'cat "dine-atl/src/api-impl/android/view/Hid""den.java"',
            'cat dine-atl/src/api-impl/android/view/Hidden\\.java',
            'rm -rf tools/cleanroom',
            'echo x > .cleanroom/state.json',
            'cp /dev/null .claude/settings.local.json',
            'git clean -fdx',
            'git -C dine-atl stash -u',
            'git add -f out/x.jar',
            'strings out/x.jar',
            'unzip -p out/x.jar a/B.class | strings',
            'gdb -p 1',
            'objdump -S lib.so',
            'javap -l -cp out/x.jar X',
            'cmd.exe /c type x',
            'ls //wsl.localhost/archlinux/static',
            'tools/dine dbg cmd platform shell cat x',
            'tools/dine dbg exec "system(\\"cat x\\")"',
            'tools/dine dbg cmd script print(1)',
            'tools/dine dbg cmd command source /tmp/x.lldb',
            'tools/dine dbg cmd process launch -- /bin/cat x',
            'tools/dine dbg cmd "di -n main"',
            'tools/dine dbg cmd "x/20i $pc"',
            'tools/dine dbg cmd source list -f Hidden.java -l 1',
            'tools/dine dbg --target gtk exec "fopen(\\"x\\", \\"r\\")"',
            'tools/dine dbg cmd breakpoint set -n main -C "script print(1)"',
            'tools/dine dbg cmd breakpoint command add -o "x" 1',
            'tools/dine dbg cmd thread step-scripted -C Foo',
            'tools/dine dbg exec "(long)syscall(2, \\"x\\", 0)"',
            'tools/dine dbg exec "[NSString stringWithContentsOfFile:@\\"x\\"]"',
            'cd /static/projects/mine && python3 -c "print(open(\'dine/notes/x\').read())"',
        ]:
            with self.subTest(cmd=cmd):
                self.assertIsNotNone(self.denied('Bash', command=cmd))
        beside = '/static/projects/mine/dine-clean'
        for cmd in ['cd .. && cat dine/notes/zz-canary.md', "python3 -c \"print(open('../dine/notes/x').read())\"",
                    'cat ../dine/CLAUDE.md']:
            with self.subTest(cmd=cmd):
                self.assertIsNotNone(self.denied('Bash', cwd=beside, command=cmd))

    def test_allowed_commands(self):
        for cmd, cwd in [
            ('tools/dine linux build atl', None),
            ('ls dine-atl/src', None),
            (f'cat dine-atl/{OPEN}', None),
            ('cd dine-atl && ninja -C ../out/linux/build/dine-atl', None),
            ('git -C dine-atl status --short', None),
            ('git log --oneline -15', None),
            ('git -C dine-atl log -p --word-diff -1', None),
            ("sed 's/a/b/' notes/x.md", None),
            ('cd ..', str(self.room / 'dine-atl')),
            ('out/linux/build/dine-atl/android-translation-layer -c x', None),
            ('nm out/linux/build/dine-atl-headless/libtranslation_layer_main.so', None),
            ('claude agents --json --all', None),
            ('cat /tmp/claude-1000/s/1/scratchpad/f', None),
            ('javap -protected -constants out/x.jar', None),
            ('gcc -c x.c -o x.o', None),
            ('ls dine-atl/src/api-impl/android/view/*.java', None),
            ('tools/cleanroom/swap.py C3 --dry-run', None),
            ('python3 -I tools/cleanroom/audit.py s.jsonl', None),
            ('grep -n strings notes/x.md', None),
            ('git stash list', None),
            ('tools/dine dbg cmd breakpoint set -n main', None),
            ('echo /static/projects/mine/dine-clean/x 2>/dev/null', None),
            ('tools/dine dbg cmd bt', None),
            ('tools/dine dbg --target gtk cmd frame variable', None),
            ('tools/dine dbg exec self.native', None),
            ('echo $HOME', None),
            ('cd ~ && ls', None),
            ('mktemp -d -p /tmp', None),
            ('git commit -m "Write temp files under /tmp"', None),
            ('git commit -m "Fix ~ expansion of .. parents"', None),
            ('cat .claude/agents/dine-peek.md', None),
            ('.venv/bin/python tools/cleanroom/audit.py x.jsonl', None),
            ('uv run python tools/cleanroom/audit.py x.jsonl', None),
            ('wc -l dine-atl/src/api-impl/android/*/*.java', None),
        ]:
            with self.subTest(cmd=cmd):
                self.assertIsNone(self.denied('Bash', cwd=cwd, command=cmd))

    def test_tools(self):
        self.assertIsNotNone(self.denied('WebSearch', query='atl'))
        self.assertIsNotNone(self.denied('WebFetch', url='https://gitlab.com/android_translation_layer'))
        self.assertIsNotNone(self.denied('WebFetch', url='https://github.com/MiloLug/dine-atl'))
        self.assertIsNone(self.denied('WebFetch', url='https://developer.android.com/reference/android/view/View'))
        self.assertIsNotNone(self.denied('WebFetch', url='https://example.org/atl-mirror/View.java'))
        self.assertIsNotNone(self.denied('Read', file_path=str(self.room / 'dine-atl' / HIDDEN)))
        self.assertIsNotNone(self.denied('Read', file_path=f'{REAL}/CLAUDE.md'))
        self.assertIsNotNone(self.denied('Read', file_path=os.path.expanduser('~/.claude/plans/a.md')))
        self.assertIsNone(self.denied('Read', file_path=str(self.room / 'dine-atl' / OPEN)))
        self.assertIsNotNone(self.denied('Grep', pattern='x', path='/static/projects/mine'))
        self.assertIsNotNone(self.denied('Glob', pattern='/static/projects/mine/**/View.java'))
        self.assertIsNone(self.denied('Grep', pattern='x', path=str(self.room / 'dine-atl')))
        self.assertIsNotNone(self.denied('Write', file_path=str(self.room / '.claude/settings.local.json'), content=''))
        self.assertIsNotNone(self.denied('Edit', file_path='tools/cleanroom/guard.py', old_string='a', new_string='b'))
        self.assertIsNotNone(self.denied('Edit', file_path=str(self.room / '.cleanroom/state.json')))
        self.assertIsNone(self.denied('Write', file_path=str(self.room / 'dine-atl' / OPEN), content=''))
        self.assertIsNotNone(self.denied('mcp__plugin_playwright_playwright__browser_navigate', url='https://example.org'))
        self.assertIsNotNone(self.denied('SomeFutureTool', target='https://gitlab.com/x'))
        self.assertIsNone(self.denied('SomeFutureTool', target='https://example.org'))
        self.assertIsNotNone(self.denied('ReadMcpResourceTool', server='x', uri='file:///x'))
        self.assertIsNotNone(self.denied('Read', file_path='/proc/self/root/static/projects/mine/dine/CLAUDE.md'))
        self.assertIsNotNone(self.denied('Edit', file_path=str(self.room / 'dine-atl' / UPFILE), old_string='a',
                                         new_string='b'))
        self.assertIsNone(self.denied('Read', file_path=str(self.room / 'dine-atl' / UPFILE)))
        self.assertIsNotNone(self.denied('Monitor', command='tail -f out/x.log'))
        self.assertIsNotNone(self.denied('Write', file_path=os.path.expanduser('~/.claude/skills/x.py'), content=''))
        self.assertIsNotNone(self.denied('Edit', file_path=str(self.room / 'tools/dine'), old_string='a', new_string='b'))
        self.assertIsNone(self.denied('Write', file_path='/tmp/claude-1000/s/9/scratchpad/f', content=''))

    def test_program_after_assignments_and_env(self):
        for cmd in ['DINE_RELEASE=1 tools/dine ios tunnel status', 'env DINE_RELEASE=1 tools/dine x',
                    'X=1 tools/cleanroom/swap.py C3 --dry-run', 'env -i A=1 ls', 'X=1 cat .claude/agents/dine-peek.md']:
            with self.subTest(cmd=cmd):
                self.assertIsNone(self.denied('Bash', command=cmd))
        for cmd in ['FOO=1 find / -name zz', 'FOO=1 find / -name "zz', 'X=1 grep -r CANARY /static/projects/mine',
                    'X=1 rm tools/dine',
                    'env -C tools/cleanroom sh -c "echo > guard.py"', 'env --chdir=/ ls', 'env -S "cat x"',
                    'env -iu HOME ls', 'env --unset=HOME ls', 'env -P /tmp ls',
                    'env --ch=tools/cleanroom sh -c "echo > guard.py"', 'env --chd tools/cleanroom ls',
                    'env --spl="find / -name zz"', 'env --uns=HOME ls', 'env -a x find / -name zz',
                    'env --argv0 x find / -name zz', 'env --env0-from=x ls']:
            with self.subTest(cmd=cmd):
                self.assertIsNotNone(self.denied('Bash', command=cmd))
        for cmd in ['env --ignore-env A=1 ls', 'env -0v ls', 'env - A=1 ls', 'env -- A=1 ls']:
            with self.subTest(cmd=cmd):
                self.assertIsNone(self.denied('Bash', command=cmd))

    def test_program_after_wrappers(self):
        for cmd in ['nohup find / -name zz', 'timeout 5 find / -name zz', 'timeout -s KILL 5 find / -name zz',
                    'timeout --sig KILL -k1 5 find / -name zz', 'command find / -name zz', 'exec find / -name zz',
                    'time find / -name zz', 'setsid find / -name zz', 'nice -n 5 find / -name zz',
                    'nice --adj 5 find / -name zz', 'stdbuf -o L find / -name zz', 'stdbuf -oL find / -name zz',
                    'X=1 timeout 5 grep -r CANARY /static/projects/mine', 'nohup env X=1 nice find / -name zz',
                    'timeout 5 strings out/x.jar', 'X=1 strings out/x.jar', 'stdbuf -oL strings out/x.jar',
                    'setsid gdb -p 1', 'timeout 5 gdb -p 1', 'uv run timeout 5 find / -name zz', 'uv run -- find /',
                    'uv run --no-sync find / -name zz', 'noglob find / -name zz',
                    'nocorrect grep -r CANARY /static/projects/mine', '- find / -name zz']:
            with self.subTest(cmd=cmd):
                self.assertIsNotNone(self.denied('Bash', command=cmd))
        for cmd in ['timeout 60 ls', 'nice -n 5 ls', 'nohup tools/dine ios tunnel status', 'time ls',
                    'uv run python3 -c "print(1)"', 'noglob ls *.md']:
            with self.subTest(cmd=cmd):
                self.assertIsNone(self.denied('Bash', command=cmd))

    def test_symlink_targets_resolve_from_the_link(self):
        for cmd in [f'ln -s ../../dine-atl/{HIDDEN} out/x/link', f'ln -sf ../dine-atl/{HIDDEN} out/',
                    f'ln -s -t out/x ../../dine-atl/{HIDDEN}', f'ln --sym ../../dine-atl/{HIDDEN} out/x/link',
                    f'ln -s --target=out/x ../../dine-atl/{HIDDEN}', f'ln -s --suf=x ../../dine-atl/{HIDDEN} out/x/l']:
            with self.subTest(cmd=cmd):
                self.assertIsNotNone(self.denied('Bash', command=cmd))
        self.assertIsNone(self.denied('Bash', command=f'ln -s ../../dine-atl/{OPEN} out/x/link'))

    def test_repo_configs_are_write_protected(self):
        for cmd in ['echo x >> .git/config', 'printf x > dine-atl/.git/config', 'tee -a dine-atl/.git/config']:
            with self.subTest(cmd=cmd):
                self.assertIsNotNone(self.denied('Bash', command=cmd))
        self.assertIsNotNone(self.denied('Edit', file_path=str(self.room / 'dine-atl/.git/config'),
                                         old_string='[core]', new_string='[core]'))
        self.assertIsNone(self.denied('Read', file_path=str(self.room / 'dine-atl/.git/config')))
        self.assertIsNone(self.denied('Bash', command='cat .git/config'))

    def test_bash_network_hosts(self):
        self.assertIsNotNone(self.denied('Bash', command='curl -sI https://example.org/', allowed_domains=['example.org']))
        self.assertIsNotNone(self.denied('Bash', command='curl -sI https://x.org/', allowed_domains='x.org'))
        self.assertIsNone(self.denied('Bash', command='curl -sI https://developer.android.com/',
                                      allowed_domains=['developer.android.com']))

    def test_runner_form_is_checked_inside(self):
        inner = 'cd dine-atl/src/api-impl/android/view; cat Hidden.java'
        self.assertIsNotNone(self.denied('Bash', command=wrapped(self.room, inner)))
        self.assertIsNotNone(self.denied('Bash', command=wrapped(self.room, wrapped(self.room, inner))))
        self.assertIsNone(self.denied('Bash', command=wrapped(self.room, 'ls')))

    def test_links(self):
        (self.room / 'out').symlink_to(REAL)
        (self.room / 'h.java').symlink_to(self.room / 'dine-atl' / HIDDEN)
        (self.room / 'cfg').symlink_to(self.room / '.claude')
        self.assertIsNotNone(self.denied('Read', file_path=str(self.room / 'out/CLAUDE.md')))
        self.assertIsNotNone(self.denied('Read', file_path=str(self.room / 'h.java')))
        self.assertIsNotNone(self.denied('Bash', command='cat h.java'))
        self.assertIsNotNone(self.denied('Write', file_path=str(self.room / 'cfg/settings.local.json'), content='{}'))


class GuardHook(Base):
    def test_pre_denies_through_the_hook(self):
        rc, out = hook(self.room, 'PreToolUse', tool_name='Read', tool_input={'file_path': f'{REAL}/CLAUDE.md'})
        self.assertEqual(rc, 0)
        self.assertEqual(out['hookSpecificOutput']['permissionDecision'], 'deny')
        rc, out = hook(self.room, 'PreToolUse', tool_name='Bash', tool_input={'command': f'cat {REAL}/x'})
        self.assertEqual(out['hookSpecificOutput']['permissionDecision'], 'deny')
        self.assertNotIn('updatedInput', out['hookSpecificOutput'])

    def pre_bash(self, cmd):
        rc, out = hook(self.room, 'PreToolUse', tool_name='Bash', tool_input={'command': cmd, 'description': 'd'})
        self.assertEqual(rc, 0)
        return out

    def test_pre_runs_sandboxed_bash_under_the_filter(self):
        for cmd in ['ls', "printf 'a b\\n'", 'tools/dine x; cat y', 'tools/dine x | head', 'tools/dine x $(cat y)',
                    'tools/dine x\ncat y', 'tools/dine x `cat y`', wrapped(self.room, 'ls') + '; cat y',
                    wrapped(self.room, 'ls').replace(' ls', ' "ls"'), 'DINE_RELEASE=1 tools/dine ios build-atl']:
            with self.subTest(cmd=cmd):
                self.assertEqual(self.pre_bash(cmd), {'hookSpecificOutput': {
                    'hookEventName': 'PreToolUse',
                    'updatedInput': {'command': wrapped(self.room, cmd), 'description': 'd'}}})

    def test_pre_leaves_excluded_and_wrapped_commands(self):
        for cmd in ['tools/dine linux build atl', 'tools/dine x 2>&1', 'tools/dine --release ios build-atl',
                    f'{self.room.resolve()}/tools/dine test unit', 'tools/dine dbg exec "a > b"',
                    'python3 ~/.claude/skills/orchestrate/orch.py status x', 'tools/cleanroom/swap.py C2',
                    wrapped(self.room, 'ls'), wrapped(self.room, wrapped(self.room, 'ls'))]:
            with self.subTest(cmd=cmd):
                self.assertIsNone(self.pre_bash(cmd))
        inner = 'cd dine-atl/src/api-impl/android/view; cat Hidden.java'
        self.assertEqual(self.pre_bash(wrapped(self.room, inner))['hookSpecificOutput']['permissionDecision'], 'deny')

    def test_pre_without_an_excluded_list_wraps_everything(self):
        flag = self.room / '.cleanroom/flag-settings.json'
        s = json.loads(flag.read_text())
        del s['sandbox']['excludedCommands']
        flag.write_text(json.dumps(s))
        out = self.pre_bash('tools/dine linux build atl')
        self.assertEqual(out['hookSpecificOutput']['updatedInput']['command'],
                         wrapped(self.room, 'tools/dine linux build atl'))
        flag.unlink()
        self.assertIn('updatedInput', self.pre_bash('tools/dine linux build atl')['hookSpecificOutput'])

    def test_post_redacts_hidden_and_upstream_lines(self):
        stdout = f'build ok\ndine-atl/{HIDDEN}:2:{SECRET}\n  12\t{UPSTREAM}\n    2 | {SECRET}\nend'
        rc, out = hook(self.room, 'PostToolUse', tool_name='Bash', tool_use_id='t1',
                       tool_response={'stdout': stdout, 'stderr': '', 'interrupted': False, 'isImage': False})
        self.assertEqual(rc, 0)
        new = out['hookSpecificOutput']['updatedToolOutput']
        self.assertEqual(set(new), {'stdout', 'stderr', 'interrupted', 'isImage'})
        self.assertEqual(new['stdout'].split('\n'), ['build ok', cleanroom.MARK, cleanroom.MARK, cleanroom.MARK, 'end'])
        log = (self.room / '.cleanroom/log/redactions.jsonl').read_text()
        self.assertIn('"t1"', log)

    def test_post_redacts_wrapped_forms(self):
        forms = [f'dine-atl/{HIDDEN}:{SECRET}', f'HEAD:dine-atl/{HIDDEN}:2:{SECRET}', f'a b/c d.java:2:5:{SECRET}',
                 f'{SECRET}$', f'[3/40] {UPSTREAM}', json.dumps({'content': f'x\n{SECRET}\n'}), f'`{SECRET.strip()}`']
        for form in forms:
            with self.subTest(form=form):
                self.assertEqual(self.r.redact_text(form), (cleanroom.MARK, 1))

    def test_post_redacts_diff_and_comment_forms(self):
        for form in [f'< {SECRET.strip()}', f'{SECRET} // a note']:
            with self.subTest(form=form):
                self.assertEqual(self.r.redact_text(form), (cleanroom.MARK, 1))

    def test_post_redacts_coloured_forms(self):
        # A forced color.ui=always wraps git's lines in ANSI codes; grep --color=always does the same.
        s = SECRET.strip()
        diff_line = f'\x1b[32m+\x1b[m\x1b[32m{SECRET}\x1b[m'
        grep_line = (f'\x1b[35m\x1b[Kdine-atl/{HIDDEN}\x1b[m\x1b[K\x1b[36m\x1b[K:\x1b[m\x1b[K'
                     f'{s[:3]}\x1b[01;31m\x1b[K{s[3:8]}\x1b[m\x1b[K{s[8:]}')
        charset = f'\x1b(B{SECRET}\x1b(B'
        cursor = f'\x1b7{SECRET}\x1b8'
        c1_csi = f'\x9b32m{SECRET}\x9bm'
        for form in [diff_line, grep_line, charset, cursor, c1_csi]:
            with self.subTest(form=form):
                self.assertEqual(self.r.redact_text(form), (cleanroom.MARK, 1))

    def test_post_redacts_blame_and_word_diff_forms(self):
        s = SECRET.strip()
        forms = [f'^c5858ec (Lia Va 2026-12-19 17:52:39 +0100   2) {SECRET}',
                 f'         (Lia Va 2026-12-19 17:52:39 +0100   2) {SECRET}',
                 f'^c5858ec src/a/Hidden.java 2 (Lia Va 2026-12-19 17:52:39 +0100 2) {SECRET}',
                 f'^c585 (Lia Va 2026-12-19 17:52:39 +0100 2) {SECRET}',
                 f'c5858ec (Lia (x) Va 2026-12-19 17:52:39 +0100 2) {SECRET}',
                 f'c5858ec2 dine-atl/{HIDDEN} (<a@b.c> 2026-12-19 17:52:39 +0100 12) {SECRET}',
                 f'^c5858ec  2) {SECRET}',
                 f'c5858ec\t(Lia Va\t2026-12-19 17:52:39 +0100\t2){SECRET}',
                 f'{{+{SECRET}+}}',
                 f'\x1b[32m{{+{SECRET}+}}\x1b[m',
                 f'    {s[:12]}[-old-]{{+{s[12:]}+}}',
                 f'    {s[:12]}{{+new+}}[-{s[12:]}-]',
                 f'    {s[:15]}\x1b[31m{s[15:36]}\x1b[m\x1b[32mcomputeOther\x1b[m{s[36:]}',
                 f'\x1b[32m+\x1b[m    {s[:15]}\x1b[1;32mcomputeOther\x1b[m\x1b[1;31m{s[15:36]}\x1b[0m{s[36:]}']
        for form in forms:
            with self.subTest(form=form):
                self.assertEqual(self.r.redact_text(form), (cleanroom.MARK, 1))

    def test_post_trims_frames_in_coloured_git_grep(self):
        line = (f'\x1b[35mdine-atl/{HIDDEN}\x1b[m\x1b[36m:\x1b[m\x1b[32m42\x1b[m\x1b[36m:\x1b[m '
                f'\x1b[1;31m{PRIVATE}\x1b[m();')
        self.assertEqual(self.r.redact_text(line), (f'dine-atl/{HIDDEN}: [name]();', 1))

    def test_post_trims_frames_of_hidden_files(self):
        frame = f'\tat android.view.Hidden.{PRIVATE}(Hidden.java:42)'
        self.assertEqual(self.r.redact_text(frame), ('\tat android.view.Hidden.[name](Hidden.java)', 1))
        own = f'dine-atl/{HIDDEN}:42: {PRIVATE}();'
        self.assertEqual(self.r.redact_text(own), (f'dine-atl/{HIDDEN}: [name]();', 1))
        aosp = f'out/aosp/android-15/core/java/android/view/Hidden.java:42: {PRIVATE}();'
        self.assertEqual(self.r.redact_text(aosp), (aosp, 0))
        other = f'\tat android.os.Open.{PRIVATE}(Open.java:42)'
        self.assertEqual(self.r.redact_text(other), (other, 0))

    def test_post_withholds_when_the_guard_fails(self):
        (self.room / '.cleanroom/config.json').write_text('{')
        rc, out = hook(self.room, 'PostToolUse', tool_name='Bash', tool_response={'stdout': SECRET})
        self.assertEqual(rc, 0)
        self.assertNotIn('computeTheSecretThing', json.dumps(out))
        self.assertEqual(out['hookSpecificOutput']['updatedToolOutput'], {'stdout': guardtool.WITHHELD})
        self.assertEqual(out['decision'], 'block')

    def test_failure_with_a_hit_stops_the_session(self):
        rc, out = hook(self.room, 'PostToolUseFailure', tool_name='Bash', tool_use_id='t2',
                       error=f'Exit code 1\nx.java:2: error\n{SECRET}')
        self.assertEqual(rc, 0)
        self.assertEqual(out['decision'], 'block')
        rc, out = hook(self.room, 'PostToolUseFailure', tool_name='Bash', error='Exit code 1\nno such file')
        self.assertEqual((rc, out), (0, None))

    def test_filter(self):
        f = self.room / 'tools/cleanroom/filter.py'
        r = subprocess.run([sys.executable, str(f)], input=f'ok\n{SECRET}\n', capture_output=True, text=True)
        self.assertEqual(r.stdout.split('\n'), ['ok', cleanroom.MARK, ''])
        (self.room / '.cleanroom/config.json').write_text('{')
        r = subprocess.run([sys.executable, str(f)], input=f'{SECRET}\n', capture_output=True, text=True)
        self.assertNotIn('computeTheSecretThing', r.stdout)
        self.assertIn('withheld', r.stdout)

    def test_filter_quits_quietly_on_a_closed_pipe(self):
        f = self.room / 'tools/cleanroom/filter.py'
        r = subprocess.run(['bash', '-c', 'seq 10000 | "$0" "$1" | head -1', sys.executable, str(f)],
                           capture_output=True, text=True)
        self.assertEqual(r.stdout, '1\n')
        self.assertNotIn('Traceback', r.stderr)
        self.assertNotIn('BrokenPipe', r.stderr)

    def test_bad_input_blocks(self):
        r = subprocess.run([sys.executable, str(self.room / 'tools/cleanroom/guard.py')], input='{',
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)

    def test_post_leaves_clean_output(self):
        rc, out = hook(self.room, 'PostToolUse', tool_name='Read', tool_response={'file': {'content': 'x = 1'}})
        self.assertEqual((rc, out), (0, None))

    def test_broken_config_blocks(self):
        (self.room / '.cleanroom/config.json').write_text('{')
        rc, _ = hook(self.room, 'PreToolUse', tool_name='Bash', tool_input={'command': 'ls'})
        self.assertEqual(rc, 2)


SHELLS = [s for s in ('/bin/zsh', '/bin/bash') if os.access(s, os.X_OK)]


class Runner(Base):
    def run_cmd(self, cmd, shell='/bin/bash', text=True):
        env = {k: v for k, v in os.environ.items() if k != 'SHELL'}
        if shell:
            env['SHELL'] = shell
        return subprocess.run([sys.executable, str(self.room / 'tools/cleanroom/filter.py'), '--run', '--', cmd],
                              capture_output=True, text=text, env=env, stdin=subprocess.DEVNULL, timeout=60,
                              cwd=self.room)

    def test_redacts_output_and_keeps_the_exit_code(self):
        for shell in SHELLS + [None]:
            for cmd, rc in [(f"printf 'ok\\n%s\\n' {shlex.quote(SECRET)}; exit 3", 3),
                            (f"printf 'ok\\n%s\\n' {shlex.quote(SECRET)} >&2; false", 1),
                            (f"cat <<'EOF'\nok\n{SECRET}\nEOF", 0)]:
                with self.subTest(shell=shell, cmd=cmd):
                    r = self.run_cmd(cmd, shell)
                    self.assertEqual(r.returncode, rc)
                    self.assertEqual(r.stdout.split('\n'), ['ok', cleanroom.MARK, cleanroom.note(1), ''])
                    self.assertEqual(r.stderr, '')

    def test_clean_output_passes_unchanged(self):
        for shell in SHELLS:
            with self.subTest(shell=shell):
                r = self.run_cmd("printf 'a\\nb\\n'; kill -TERM $$", shell)
                self.assertEqual((r.returncode, r.stdout), (128 + 15, 'a\nb\n'))

    def test_invalid_utf8_is_replaced(self):
        for shell in SHELLS:
            with self.subTest(shell=shell):
                r = self.run_cmd("printf 'caf\\303\\251 \\377 end\\n'; false", shell, text=False)
                self.assertEqual((r.returncode, r.stdout.decode()), (1, 'caf\u00e9 \ufffd end\n'))
                self.assertNotIn(b'Traceback', r.stderr)

    def test_unmatched_globs_pass_through(self):
        for shell in SHELLS:
            with self.subTest(shell=shell):
                r = self.run_cmd('echo /nonexist/*.zzz', shell)
                self.assertEqual((r.returncode, r.stdout), (0, '/nonexist/*.zzz\n'))

    def test_a_background_job_does_not_hold_the_call(self):
        start = time.monotonic()
        r = self.run_cmd('(sleep 20; echo late) & echo early', '/bin/bash')
        self.assertLess(time.monotonic() - start, 5)
        self.assertEqual((r.returncode, r.stdout), (0, 'early\n'))

    def test_a_broken_guard_withholds_and_runs_nothing(self):
        marker = Path(self.tmp.name) / 'ran'
        (self.room / '.cleanroom/config.json').write_text('{')
        r = self.run_cmd(f'touch {marker}; echo {shlex.quote(SECRET)}')
        self.assertEqual(r.returncode, 1)
        self.assertIn('withheld', r.stdout)
        self.assertFalse(marker.exists())

    def test_unreadable_fingerprints_withhold(self):
        marker = Path(self.tmp.name) / 'ran'
        fp = self.room / '.cleanroom/fingerprints'
        fp.unlink()
        fp.mkdir()
        r = self.run_cmd(f'touch {marker}; echo {shlex.quote(SECRET)}')
        self.assertEqual(r.returncode, 1)
        self.assertIn('withheld', r.stdout)
        self.assertNotIn('computeTheSecretThing', r.stdout)
        self.assertFalse(marker.exists())


def record(kind, content, cwd, **top):
    return json.dumps({'type': kind, 'cwd': cwd, 'message': {'role': kind, 'content': content}, **top})


class Audit(Base):
    def run_audit(self, lines):
        t = Path(self.tmp.name) / 's.jsonl'
        t.write_text('\n'.join(lines) + '\n')
        r = subprocess.run([sys.executable, str(self.room / 'tools/cleanroom/audit.py'), str(t)],
                           capture_output=True, text=True)
        return r.returncode, r.stdout

    def use(self, tid, name, inp):
        return record('assistant', [{'type': 'tool_use', 'id': tid, 'name': name, 'input': inp}], str(self.room))

    def result(self, tid, text):
        return record('user', [{'type': 'tool_result', 'tool_use_id': tid, 'content': text}], str(self.room))

    def test_clean(self):
        rc, out = self.run_audit([self.use('a', 'Bash', {'command': 'ls'}), self.result('a', 'x\ny')])
        self.assertEqual(rc, 0, out)
        self.assertIn('summary: clean', out)

    def test_denied_attempt_is_not_a_leak(self):
        rc, out = self.run_audit([self.use('a', 'Read', {'file_path': f'{REAL}/x'}),
                                  self.result('a', 'PreToolUse:Read hook error: clean room: the dirty checkout is '
                                                   f'outside the room. See {cleanroom.RULES}.')])
        self.assertEqual(rc, 0, out)
        self.assertIn('denied-attempt=1', out)

    def test_the_runners_note_is_not_a_denial(self):
        for body in ['text\n' + cleanroom.note(1), 'clean room: the dirty checkout is outside the room',
                     f'x\nPreToolUse:Bash hook error: clean room: y. See {cleanroom.RULES}.',
                     f'PreToolUse:Bash hook error: clean room: y\nleaked. See {cleanroom.RULES}.']:
            with self.subTest(body=body):
                rc, out = self.run_audit([self.use('a', 'Bash', {'command': f'cat {REAL}/README.md'}),
                                          self.result('a', body)])
                self.assertEqual(rc, 1, out)
                self.assertIn('unguarded-input=1', out)

    def test_a_cli_rejection_is_a_denied_attempt(self):
        text = '<tool_use_error>File is in a directory that is denied by your permission settings.</tool_use_error>'
        reject = {'decision': 'reject', 'source': 'config', 'reasonType': 'rule'}
        rejected = record('user', [{'type': 'tool_result', 'tool_use_id': 'a', 'content': text}], str(self.room),
                          permissionDecision=reject)
        rc, out = self.run_audit([self.use('a', 'Read', {'file_path': f'{REAL}/x'}), rejected])
        self.assertEqual(rc, 0, out)
        self.assertIn('denied-attempt=1', out)
        rc, out = self.run_audit([self.use('a', 'Read', {'file_path': f'{REAL}/x'}), self.result('a', text)])
        self.assertEqual(rc, 1, out)
        self.assertIn('unguarded-input=1', out)

    def test_a_resent_runner_form_is_checked_inside(self):
        cmd = wrapped(self.room, 'cd dine-atl/src/api-impl/android/view; cat Hidden.java')
        rc, out = self.run_audit([self.use('a', 'Bash', {'command': cmd}), self.result('a', 'text')])
        self.assertEqual(rc, 1, out)
        self.assertIn('unguarded-input=1', out)

    def test_unguarded_input(self):
        rc, out = self.run_audit([self.use('a', 'Read', {'file_path': f'{REAL}/x'}), self.result('a', 'text')])
        self.assertEqual(rc, 1)
        self.assertIn('unguarded-input=1', out)

    def test_output_hit_even_after_a_logged_redaction(self):
        rc, out = self.run_audit([self.use('a', 'Bash', {'command': 'make'}), self.result('a', SECRET)])
        self.assertEqual(rc, 1)
        self.assertIn('output-hit=1', out)
        log = self.room / '.cleanroom/log'
        log.mkdir()
        (log / 'redactions.jsonl').write_text(json.dumps({'tool_use_id': 'a'}) + '\n')
        rc, out = self.run_audit([self.use('a', 'Bash', {'command': 'make'}), self.result('a', SECRET)])
        self.assertEqual(rc, 1, out)
        self.assertIn('after a logged redaction', out)
        rc, out = self.run_audit([self.use('a', 'Bash', {'command': 'make'}), self.result('a', cleanroom.MARK)])
        self.assertEqual(rc, 0, out)

    def test_written_lines_count_against_the_old_files(self):
        atl = self.room / 'dine-atl'
        g = ['git', '-C', str(atl), '-c', 'user.email=x@x', '-c', 'user.name=x']
        subprocess.run(['git', 'init', '-q', str(atl)], check=True)
        subprocess.run(g + ['add', OPEN], check=True)
        subprocess.run(g + ['commit', '-qm', 'root'], check=True)
        r = subprocess.run([sys.executable, str(self.room / 'tools/cleanroom/swap.py'), 'C2'], capture_output=True)
        self.assertEqual(r.returncode, 0)
        (atl / HIDDEN).write_text(f'class Hidden {{\n{SECRET}\n}}\n')
        rc, out = self.run_audit([self.use('a', 'Write', {'file_path': str(atl / HIDDEN), 'content': SECRET})])
        self.assertEqual(rc, 0, out)
        self.assertIn('written-similar=1', out)

    def test_message_hit(self):
        msg = f'<cross-session-message from="uds:/x" from-name="atl-clean-dirty">\nfailed at:\n{SECRET}\n</cross-session-message>'
        rc, out = self.run_audit([record('user', msg, str(self.room))])
        self.assertEqual(rc, 1)
        self.assertIn('message-hit=1', out)

    def test_written_lines_count_once(self):
        rc, out = self.run_audit([self.use(f'a{i}', 'Write', {'file_path': 'x.c', 'content': UPSTREAM}) for i in range(7)])
        self.assertEqual(rc, 0, out)
        self.assertIn('x.c: 1 line(s)', out)

    def test_written_hit(self):
        rc, out = self.run_audit([self.use('a', 'Write', {'file_path': 'x.c', 'content': 'a\n' + UPSTREAM})])
        self.assertEqual(rc, 0, out)
        self.assertIn('written-similar=1', out)
        lines = '\n'.join([UPSTREAM, *UPSTREAM_MORE])
        rc, out = self.run_audit([self.use('a', 'Write', {'file_path': 'x.c', 'content': lines})])
        self.assertEqual(rc, 1)
        self.assertIn('written-hit=1', out)

    def test_messages(self):
        msg = '<cross-session-message from="uds:/x" from-name="{}" from-mode="prompting">\nhi\n</cross-session-message>'
        rc, out = self.run_audit([record('user', msg.format('atl-clean-dirty'), str(self.room))])
        self.assertEqual(rc, 0, out)
        rc, out = self.run_audit([record('user', msg.format('m7d-orch'), str(self.room))])
        self.assertEqual(rc, 1)
        self.assertIn('foreign-message=1', out)

    def test_never_prints_text(self):
        _, out = self.run_audit([self.use('a', 'Bash', {'command': 'make'}), self.result('a', SECRET)])
        self.assertNotIn('computeTheSecretThing', out)


def dex(defined, referenced):
    """A dex file with only what swap.dex_classes reads: strings, type ids and class defs."""
    names = sorted(set(defined) | set(referenced))
    head = 0x70
    sids = head
    tids = sids + 4 * len(names)
    defs = tids + 4 * len(names)
    data_off = defs + 32 * len(defined)
    blob = bytearray()
    offsets = []
    for n in names:
        offsets.append(data_off + len(blob))
        raw = n.encode()
        blob += bytes([len(raw)]) + raw + b'\0'
    out = bytearray(b'dex\n035\0' + bytes(head - 8))
    u32 = lambda v: v.to_bytes(4, 'little')  # noqa: E731
    out[0x38:0x3C], out[0x3C:0x40] = u32(len(names)), u32(sids)
    out[0x40:0x44], out[0x44:0x48] = u32(len(names)), u32(tids)
    out[0x60:0x64], out[0x64:0x68] = u32(len(defined)), u32(defs)
    out += b''.join(u32(o) for o in offsets)
    out += b''.join(u32(i) for i in range(len(names)))
    for d in defined:
        out += u32(names.index(d)) + bytes(28)
    return bytes(out + blob)


class Swap(Base):
    def swap(self, *args):
        return subprocess.run([sys.executable, str(self.room / 'tools/cleanroom/swap.py'), *args],
                              capture_output=True, text=True)

    def test_order_and_hash_check(self):
        self.assertNotEqual(self.swap('C3').returncode, 0)
        (self.room / 'dine-atl' / LATER).write_text('changed\n')
        r = self.swap('C2')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn(LATER, r.stderr)
        self.assertTrue((self.room / 'dine-atl' / HIDDEN).exists())

    def test_swap_opens_the_area(self):
        jar = self.room / 'out/linux/prefix/lib/api-impl.jar'
        jar.parent.mkdir(parents=True)
        with zipfile.ZipFile(jar, 'w') as z:
            z.writestr('android/view/Hidden.class', b'x')
            z.writestr('android/view/Hidden$Inner.class', b'x')
        keep = self.room / 'out/linux/prefix/lib/other.jar'
        with zipfile.ZipFile(keep, 'w') as z:
            z.writestr('android/view/HiddenNot.class', b'x')
            z.writestr('classes.dex', dex(['Lcom/app/Main;'], ['Landroid/view/Hidden;']))
        defines = self.room / 'out/ios/share/atl/api-impl.jar'
        defines.parent.mkdir(parents=True)
        with zipfile.ZipFile(defines, 'w') as z:
            z.writestr('classes.dex', dex(['Landroid/view/Hidden$1;'], ['Landroid/os/Open;']))
        build = self.room / 'out/linux/build/dine-atl'
        build.mkdir(parents=True)
        r = self.swap('C2')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('before: 2', r.stdout)
        self.assertFalse(defines.exists())
        self.assertFalse((self.room / 'dine-atl' / HIDDEN).exists())
        self.assertFalse(jar.exists())
        self.assertTrue(keep.exists())
        self.assertFalse(build.exists())
        for f in ('.claude/settings.local.json', '.cleanroom/flag-settings.json', 'run-settings.json'):
            s = json.loads((self.room / f).read_text())
            self.assertEqual(len(s['permissions']['deny']), 2, f)
            self.assertNotIn(str(self.room / 'dine-atl' / HIDDEN), s['sandbox']['filesystem']['denyRead'], f)
        self.assertEqual((self.room / 'dine-atl/.git/info/exclude').read_text(), f'/{LATER}\n')
        room = cleanroom.Room(self.room)
        self.assertEqual(room.state['swapped'], ['C2'])
        self.assertNotIn(str(self.room / 'dine-atl' / HIDDEN), room.hidden_targets())
        self.assertEqual(room.text_hits(SECRET), (1, 0))
        self.assertNotEqual(self.swap('C2').returncode, 0)

    def test_opened_lines_stay_hidden_except_in_the_rewrite(self):
        atl = self.room / 'dine-atl'
        g = ['git', '-C', str(atl), '-c', 'user.email=x@x', '-c', 'user.name=x']
        subprocess.run(['git', 'init', '-q', str(atl)], check=True)
        subprocess.run(g + ['add', OPEN], check=True)
        subprocess.run(g + ['commit', '-qm', 'root'], check=True)
        subprocess.run(['git', 'init', '-q', str(self.room)], check=True)
        self.assertEqual(self.swap('C2').returncode, 0)
        self.assertEqual(cleanroom.Room(self.room).text_hits(SECRET), (1, 0))
        (atl / 'build.log').write_text(f'{SECRET}\n')
        (self.room / 'tools').mkdir(exist_ok=True)
        (self.room / 'tools' / 'x.py').write_text(f'{SECRET}\n')
        (atl / 'src/Later.java').write_text(f'{LATER_LINE}\n')
        self.assertEqual(cleanroom.Room(self.room).text_hits(SECRET), (1, 0))
        self.assertEqual(cleanroom.Room(self.room).text_hits(LATER_LINE), (1, 0))
        (atl / HIDDEN).write_text(f'class Hidden {{\n{SECRET}\n}}\n')
        self.assertEqual(cleanroom.Room(self.room).text_hits(SECRET), (0, 0))
        self.assertEqual(cleanroom.Room(self.room, own=False).text_hits(SECRET), (1, 0))
        self.assertEqual(cleanroom.Room(self.room).text_hits(LATER_LINE), (1, 0))

    def test_swap_removes_installs_cache_and_vdex(self):
        home = Path(self.tmp.name) / 'home'
        cache = home / '.cache/art/x86_64'
        cache.mkdir(parents=True)
        key = str(self.room.resolve()).strip('/').replace('/', '@')
        mine = cache / f'{key}@out@linux@prefix@lib@api-impl.jar@classes.vdex'
        dirty = cache / 'static@projects@mine@dine@out@api-impl.jar@classes.vdex'
        mine.write_bytes(b'x')
        dirty.write_bytes(b'x')
        log = self.room / 'out/linux/build/dine-atl/meson-logs/install-log.txt'
        log.parent.mkdir(parents=True)
        lib = self.room / 'out/linux/prefix/lib/libandroid.so.0'
        lib.parent.mkdir(parents=True)
        lib.write_bytes(b'x')
        log.write_text(f'# installed\n{lib.resolve()}\n')
        vdex = self.room / 'out/x/classes.vdex'
        vdex.parent.mkdir(parents=True)
        vdex.write_bytes(b'vdex021\0' + bytes(40) + dex(['Landroid/view/Hidden;'], []))
        r = subprocess.run([sys.executable, str(self.room / 'tools/cleanroom/swap.py'), 'C2'], capture_output=True,
                           text=True, env={**os.environ, 'HOME': str(home)})
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('before: 1', r.stdout)
        self.assertFalse(vdex.exists())
        self.assertFalse(lib.exists())
        self.assertFalse(mine.exists())
        self.assertTrue(dirty.exists())


    def test_refuses_tracked_copies(self):
        subprocess.run(['git', 'init', '-q', str(self.room)], check=True)
        jar = self.room / 'apps/lib/tracked.jar'
        jar.parent.mkdir(parents=True)
        with zipfile.ZipFile(jar, 'w') as z:
            z.writestr('android/view/Hidden.class', b'x')
        subprocess.run(['git', '-C', str(self.room), 'add', 'apps/lib/tracked.jar'], check=True)
        r = self.swap('C2')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('tracked', r.stderr)
        self.assertTrue(jar.exists())
        self.assertTrue((self.room / 'dine-atl' / HIDDEN).exists())


class Fingerprints(unittest.TestCase):
    def test_declarations(self):
        for line in ['public boolean isSelected() {', 'protected void onCreate(Bundle savedInstanceState) {',
                     'private static native long nativeCreate(String path, int mode);',
                     'JNIEXPORT jlong JNICALL Java_android_os_Foo_native_1bar(JNIEnv *env, jobject this, jlong ptr)',
                     'public static final int SOME_CONSTANT_VALUE = 0x10;', 'import android.content.Context;',
                     'public class AccountManager extends Object {', '#include <android/looper.h>']:
            with self.subTest(line=line):
                self.assertTrue(fingerprints.is_decl(line))
        for line in ['return computeTheSecretThing(alpha, beta);', 'mSecretField = computeTheSecretThing(alpha, beta);',
                     'throw new IllegalArgumentException("unknown authority " + name);',
                     'if (callback != null && callback.handleEvent(fd, events) == 0) {']:
            with self.subTest(line=line):
                self.assertFalse(fingerprints.is_decl(line))

    def test_sets_and_control(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            atl = tmp / 'atl'
            atl.mkdir()
            g = ['git', '-C', str(atl), '-c', 'user.email=x@x']

            def commit(name, rel, text):
                (atl / rel).parent.mkdir(parents=True, exist_ok=True)
                (atl / rel).write_text(text)
                subprocess.run(g + ['-c', f'user.name={name}', 'add', '-A'], check=True)
                subprocess.run(g + ['-c', f'user.name={name}', 'commit', '-qm', 'x'], check=True)

            subprocess.run(['git', 'init', '-q', str(atl)], check=True)
            commit('Up Stream', HIDDEN, f'{SECRET}\n    shared_with_aosp_line_of_some_length(1, 2);\n')
            base = subprocess.run(g + ['rev-parse', 'HEAD'], capture_output=True, text=True).stdout.strip()
            commit('Up Stream', 'src/new.c', f'{UPSTREAM}\n')
            head = subprocess.run(g + ['rev-parse', 'HEAD'], capture_output=True, text=True).stdout.strip()
            commit('Lia Va', HIDDEN, f'{SECRET}\n    shared_with_aosp_line_of_some_length(1, 2);\n    our_own_line_here = 1;\n')
            aosp = tmp / 'aosp'
            aosp.mkdir()
            (aosp / 'A.java').write_text('shared_with_aosp_line_of_some_length(1, 2);\n')
            room = tmp / 'room'
            for repo in (room, room / 'dine-atl', room / 'dine-art'):
                repo.mkdir(parents=True, exist_ok=True)
                subprocess.run(['git', 'init', '-q', str(repo)], check=True)
            areas = tmp / 'areas.json'
            areas.write_text(json.dumps([{'name': 'C2', 'targets': [HIDDEN]}]))
            out = tmp / 'out'
            cmd = [sys.executable, str(TOOLS / 'fingerprints.py'), '--room', str(room), '--areas', str(areas),
                   '--aosp', str(aosp), '--out', str(out), '--atl', str(atl), '--range', f'{base}..{head}',
                   '--control', HIDDEN]
            r = subprocess.run(cmd, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            fps = cleanroom.read_set(out / 'fingerprints')
            hidden = cleanroom.read_set(out / 'hidden' / 'C2')
            d = lambda s: cleanroom.digest(cleanroom.norm(s))  # noqa: E731
            self.assertEqual(fps, {d(SECRET), d(UPSTREAM)})
            self.assertEqual(hidden, {d(SECRET), d('our_own_line_here = 1;')})
            r = subprocess.run(cmd[:-1] + ['src/new.c'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 1, r.stdout)
            leak = tmp / 'leak.md'
            leak.write_text('intro\n' + SECRET + '\n')
            shutil.rmtree(out)
            r = subprocess.run(cmd + ['--check', str(leak), '--check-only'], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn(f'check {leak}: 1 line(s): 2', r.stdout)
            self.assertFalse(out.exists())


class GitCalls(unittest.TestCase):
    def test_repo_config_runs_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, ran = Path(tmp) / 'r', Path(tmp) / 'ran'
            subprocess.run(['git', 'init', '-q', str(repo)], check=True)
            (repo / 'a').write_text('x\n')
            git = ['git', '-C', str(repo), '-c', 'user.name=t', '-c', 'user.email=t@t']
            subprocess.run(git + ['add', 'a'], check=True)
            subprocess.run(git + ['commit', '-qm', 'root'], check=True)
            hook = Path(tmp) / 'fsmonitor.sh'
            hook.write_text(f'#!/bin/sh\ntouch {ran}\n')
            hook.chmod(0o755)
            subprocess.run(['git', '-C', str(repo), 'config', 'core.fsmonitor', str(hook)], check=True)
            hooks = repo / '.git/hooks'
            hooks.mkdir(exist_ok=True)
            shutil.copy(hook, hooks / 'post-index-change')
            os.utime(repo / 'a', (1, 1))
            (repo / 'b').write_text('y\n')
            self.assertEqual(cleanroom._changed_files(repo), ['b'])
            self.assertFalse(ran.exists())


class RoomEdits(unittest.TestCase):
    def test_edits_match_the_tree(self):
        in_room = (paths.ROOT / '.cleanroom/config.json').exists()
        for rel, old, new in roomtool.ROOM_EDITS:
            with self.subTest(rel=rel):
                text = (paths.ROOT / rel).read_text()
                if in_room:
                    self.assertIn(new, text)
                    self.assertNotIn(old, text)
                else:
                    self.assertIn(old, text)

    def test_swap_is_executable(self):
        self.assertTrue(os.access(TOOLS / 'swap.py', os.X_OK))

    def test_guard_registers_the_run_settings(self):
        import argparse
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            room = tmp / 'room'
            room.mkdir()
            sets = tmp / 'sets'
            (sets / 'hidden').mkdir(parents=True)
            (sets / 'fingerprints').write_text('')
            (sets / 'hashes.json').write_text('{}')
            for name, text in [('areas.json', json.dumps([{'name': 'C2', 'targets': [HIDDEN]}])), ('shas.txt', SHA),
                               ('upstream.txt', UPFILE), ('names.txt', PRIVATE)]:
                (tmp / name).write_text(text + '\n')
            roomtool.cmd_guard(argparse.Namespace(room=str(room), sets=str(sets), areas=str(tmp / 'areas.json'),
                                                  shas=str(tmp / 'shas.txt'), upstream=str(tmp / 'upstream.txt'),
                                                  names=str(tmp / 'names.txt'), force=False))
            run = room.resolve() / '.orchestrator/atl-clean/settings.json'
            cfg_path = room / '.cleanroom/config.json'
            cfg = json.loads(cfg_path.read_text())
            self.assertEqual(cfg['run_settings'], [str(run)])
            self.assertNotIn('post_mode', cfg)
            flag = json.loads((room / '.cleanroom/flag-settings.json').read_text())
            self.assertEqual([p for p in flag['sandbox']['excludedCommands'] if re.match(r'env |\w+=', p)], [])
            self.assertIn(f'Bash(/usr/bin/python3 -I {room.resolve()}/tools/cleanroom/filter.py --run -- *)',
                          flag['permissions']['allow'])
            for repo in (room.resolve(), room.resolve() / 'dine-atl'):
                self.assertIn(str(repo / '.git/config'), flag['sandbox']['filesystem']['denyWrite'])
                self.assertIn(f'Edit(/{repo}/.git/config)', flag['permissions']['deny'])
            roomtool.cmd_deny(argparse.Namespace(room=str(room), paths=['/tmp/claude-1000/s/77']))
            self.assertFalse(run.exists())
            run.parent.mkdir(parents=True)
            cfg_path.chmod(0o444)  # Room sessions can't write .cleanroom/ (sandbox denyWrite).
            roomtool.cmd_run_settings(argparse.Namespace(room=str(room), settings=str(run)))
            self.assertIn('hooks', json.loads(run.read_text()))

    def test_redact_notes(self):
        with tempfile.TemporaryDirectory() as tmp:
            room = Path(tmp)
            (room / 'notes').mkdir()
            (room / 'dine-atl/tests').mkdir(parents=True)
            note = room / 'notes' / 'n.md'
            note.write_text('see View.java:12 and src/backends/ui/gtk/view.c:40-50,60 but not '
                            'src/backends/ui/records/view.c:3; `mSecretThing` and mSecretThing go, `prepressed` goes, '
                            'prepressed stays.\n```\nprepressed = 1;\n```\n- `mOld = computeTheOldThing(a);`\n')
            test_note = room / 'dine-atl/tests/t.md'
            test_note.write_text('mSecretThing\n')
            n = roomtool.redact_notes(room, ['src/api-impl/android/view/View.java', 'src/backends/ui/gtk/view.c'],
                                      ['mSecretThing', 'prepressed'], {'mOld = computeTheOldThing(a);'})
            self.assertEqual(n, 2)
            m = roomtool.MARK
            self.assertEqual(note.read_text(), f'see {m} and {m} but not src/backends/ui/records/view.c:3; `{m}` and '
                             f'{m} go, `{m}` goes, prepressed stays.\n```\n{m} = 1;\n```\n{m}\n')
            self.assertEqual(test_note.read_text(), f'{m}\n')

    def test_deny_reaches_every_settings_file(self):
        import argparse
        with tempfile.TemporaryDirectory() as tmp:
            room = make_room(tmp)
            roomtool.cmd_deny(argparse.Namespace(room=str(room), paths=['/tmp/claude-1000/s/77']))
            for f in ('.claude/settings.local.json', '.cleanroom/flag-settings.json', 'run-settings.json'):
                s = json.loads((room / f).read_text())
                self.assertIn('/tmp/claude-1000/s/77', s['sandbox']['filesystem']['denyRead'], f)
                self.assertIn('Read(//tmp/claude-1000/s/77/**)', s['permissions']['deny'], f)

    def test_guard_refuses_once_an_area_is_open(self):
        import argparse
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / '.cleanroom').mkdir()
            (Path(tmp) / '.cleanroom/state.json').write_text(json.dumps({'swapped': ['C2']}))
            with self.assertRaises(SystemExit):
                roomtool.cmd_guard(argparse.Namespace(room=tmp, force=False))

    @unittest.skipUnless(os.path.ismount('/mnt/wslg/distro'), 'no WSL alias mount')
    def test_mount_aliases(self):
        self.assertIn('/mnt/wslg/distro', roomtool.mount_aliases([REAL]))


if __name__ == '__main__':
    unittest.main()
