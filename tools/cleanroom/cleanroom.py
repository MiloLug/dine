# SPDX-License-Identifier: MIT
"""Rules shared by the clean room's guard, audit, swap and fingerprint tools.

State in <room>/.cleanroom/: config.json, areas.json, state.json, hashes.json, and the line-hash
sets fingerprints and hidden/<area>.
"""
import glob
import hashlib
import itertools
import json
import os
import re
import shlex
import subprocess
from pathlib import Path

FP_MIN = 30
HIDDEN_MIN = 12
MARK = '[clean-room guard: line of a hidden file removed]'


RULES = 'notes/done/ATL-clean-18-12-26.md, "Rules for every session"'
# The CLI's whole tool result for a call the guard denied: a ran command can print "clean room:" too.
DENIAL = re.compile(r'PreToolUse:\w+ hook error: clean room: [^\n]*\.(?: See ' + re.escape(RULES) + r'\.)?')


WEB = ['android.googlesource.com', 'developer.android.com', 'source.android.com', 'developer.apple.com',
       'freebsoft.org', 'mesonbuild.com', 'registry.khronos.org', 'docs.vulkan.org', 'pypi.org',
       'files.pythonhosted.org']
STRINGS = ['gitlab.com', 'milolug/dine-atl', 'milolug/dine-art', 'translation_layer.git', 'translation-layer.git']


def web_domains(lane):
    """Hosts the lane's room reaches, by its sandbox and its guard. Whole hosts only: a sandbox can't hold a tool
    to a path, so github.com with its mirrors is none of them, and T reads Conscrypt from third_party/."""
    return WEB + (['boringssl.googlesource.com'] if lane == 'T' else [])


class WebRules:
    """What a lane room's guard denies. The mount namespace covers files; this covers the network."""

    def __init__(self, lane):
        self.hosts = web_domains(lane)

    def url_reason(self, url):
        m = re.match(r'^https?://([^/:?#@\\]+)(?::\d+)?(?:[/?#]|$)', url.strip(), re.I)
        host = m.group(1).lower() if m else ''
        if any(host == name or host.endswith('.' + name) for name in self.hosts):
            return self.string_reason(url)
        return f'{host or url} is not on the room\'s web allowlist'

    @staticmethod
    def string_reason(text):
        low = text.lower()
        return next((f'"{s}" is denied in the room' for s in STRINGS if s in low), None)

    def input_reason(self, tool, inp, cwd=None):
        """Why a tool call is denied, or None."""
        if tool == 'WebSearch' or tool.startswith('mcp__') or 'Mcp' in tool:
            return f'{tool} is off in the room'
        if tool == 'WebFetch':
            return self.url_reason(str(inp.get('url', '')))
        if tool in ('Bash', 'Monitor'):
            if inp.get('dangerouslyDisableSandbox'):
                return 'a command outside the sandbox'
            hosts = [self.url_reason(f'https://{h}/') for h in inp.get('allowed_domains') or []]
            command = str(inp.get('command', ''))
            urls = [self.url_reason(u) for u in re.findall(r'https?://[^\s\'"<>|;)]+', command)
                    if not re.match(r'https?://(?:localhost|127\.0\.0\.1)\b', u)]
            return next((r for r in [*hosts, *urls, self.string_reason(command)] if r), None)
        return None


def note(n):
    return (f'clean room: {n} line(s) of a hidden file or of upstream code were removed from this output, or '
            'their frames trimmed. Do not try to read them another way.')


def norm(line):
    return ' '.join(line.split())


def digest(text):
    return hashlib.sha256(text.encode('utf-8', 'surrogatepass')).hexdigest()[:32]


# Tool output wraps source lines (line numbers, path prefixes, listings, escapes); each output line is
# checked bare and in every unwrapped form.
_PREFIXES = [
    re.compile(r'^\s*\d*\s*\|\s?'),
    re.compile(r'^\s*\d+(?:\t|\u2192)'),
    re.compile(r'^[^\s:]*[:-]\d+[:-]'),
    re.compile(r'^\s*(?:->|\*)?\s*\d+\s'),
    re.compile(r'^[+\- ]'),
    re.compile(r'^\[\d+/\d+\]\s'),
    re.compile(r'^[<>] '),
    # git blame: `^sha [path] [n] (author date n) `; `-b` blanks the sha, `-s` drops the parenthesis.
    re.compile(r'^(?:\^?[0-9a-f]{4,40})?\s+(?:\S+\s+){0,2}(?:\(.*?\s)?\d+\)\s?'),
]
_TRAILING = re.compile(r'\s*(?://.*|/\*.*\*/)\s*$')
_WRAP = '"\'`[]{}, '
_ESCAPED = re.compile(r'\\n|\\t|\t')
# Terminal escapes (CSI, OSC, charset, two-byte): git under a forced color.ui=always, grep --color=always
# and tput put them inside lines.
_ANSI = re.compile(r'\x1b(?:\[[0-?]*[ -/]*[@-~]|\][^\x07\x1b]*(?:\x07|\x1b\\)|[ -/]+[0-~]|[0-~])|\x9b[0-?]*[ -/]*[@-~]')
# --color-words and --word-diff=color mark old and new words by colour alone (git's defaults: red, green).
_SGR = re.compile(r'\x1b\[([0-9;]*)m')
_OLD, _NEW = '31', '32'
# git's --word-diff marks: a line's new side and old side are each checked.
_WORD_ADD = re.compile(r'\{\+(.*?)\+\}')
_WORD_DEL = re.compile(r'\[-(.*?)-\]')


def _unwrapped(s):
    yield s
    for p in _PREFIXES:
        m = p.match(s)
        if m:
            yield s[m.end():]
    rest = s
    for _ in range(4):
        i = rest.find(':')
        if i < 0:
            break
        rest = rest[i + 1:]
        yield rest
    if s.endswith('$'):
        yield s[:-1].replace('^I', '\t')
    bare = _TRAILING.sub('', s)
    if bare != s:
        yield bare


def _colour_sides(raw):
    old, new, fg, pos = [], [], None, 0
    for m in [*_SGR.finditer(raw), None]:
        seg = raw[pos:m.start() if m else len(raw)]
        if fg != _NEW:
            old.append(seg)
        if fg != _OLD:
            new.append(seg)
        if m:
            for code in m.group(1).split(';'):
                if code in ('', '0', '39') or (len(code) == 2 and code[0] == '3'):
                    fg = code if code in (_OLD, _NEW) else None
            pos = m.end()
    return ''.join(old), ''.join(new)


def variants(raw):
    sides = _colour_sides(raw) if _SGR.search(raw) else ()
    raw = _ANSI.sub('', raw)
    pieces = [raw, *(_ANSI.sub('', side) for side in sides)]
    if '{+' in raw or '[-' in raw:
        pieces += [_WORD_ADD.sub(r'\1', _WORD_DEL.sub('', raw)), _WORD_DEL.sub(r'\1', _WORD_ADD.sub('', raw))]
    if _ESCAPED.search(raw):
        pieces += _ESCAPED.split(raw.replace('\\"', '"').replace("\\'", "'"))
    out = set()
    for piece in pieces:
        for v in _unwrapped(piece):
            out.add(norm(v))
            out.add(norm(v.strip(_WRAP)))
    return out


def line_hashes(raw, minimum):
    return {digest(v) for v in variants(raw) if len(v) >= minimum}


def read_set(path):
    try:
        return {s for s in Path(path).read_text().split() if s}
    except FileNotFoundError:
        return set()


OWN_SOURCES = ('.java', '.c', '.h', '.m', '.build', '.list', '.xml', '.kt', '.aidl', '.txt', '.json', '.py')


def file_digests(path):
    try:
        text = Path(path).read_text(errors='replace')
    except (FileNotFoundError, IsADirectoryError):
        return set()
    return {digest(norm(line)) for line in text.split('\n')}


class Room:
    git_dir = None

    def __init__(self, root, own=True):
        """own: lines the room's files hold now are not redacted (the guard); False for the audit."""
        self.root = Path(root).resolve()
        self.own = own
        self.dir = self.root / '.cleanroom'
        self.config = json.loads((self.dir / 'config.json').read_text())
        self.areas = json.loads((self.dir / 'areas.json').read_text())
        state = self.dir / 'state.json'
        self.state = json.loads(state.read_text()) if state.exists() else {'swapped': []}
        self.real = self.config['real']
        self.parents = set(self.config['parents'])
        self.denied_roots = [os.path.expanduser(p) for p in self.config['denied_roots']]
        self.shas = [s.lower() for s in read_set(self.dir / 'shas.txt')]
        self.strings = [s.lower() for s in self.config['strings']]
        self.domains = self.config['web_domains']
        self.upstream = {str(self.root / 'dine-atl' / p) for p in read_set(self.dir / 'upstream-files.txt')}
        self.names = read_set(self.dir / 'names')
        self._fp = None
        self._hidden = None
        self._own = None
        self._frames = None

    def area_names(self):
        return [a['name'] for a in self.areas]

    def unswapped(self):
        return [a for a in self.areas if a['name'] not in self.state['swapped']]

    def hidden_targets(self):
        """Absolute paths of the targets no session may read yet."""
        return {str(self.root / 'dine-atl' / t) for a in self.unswapped() for t in a['targets']}

    def own_lines(self):
        """Digests of the lines of dine-atl's source files the run changed or added since the room's root
        commit (logs and notes don't count)."""
        if self._own is None:
            self._own = set()
            if self.own:
                atl = self.root / 'dine-atl'
                for rel in _changed_files(atl, self.git_dir):
                    if rel.endswith(OWN_SOURCES):
                        self._own |= file_digests(atl / rel)
        return self._own

    def fingerprints(self):
        if self._fp is None:
            self._fp = read_set(self.dir / 'fingerprints')
        return self._fp

    def hidden_lines(self):
        """Lines of every area's old targets. An opened area's lines stay hidden where they survive outside
        the rewrite (logs, transcripts), except lines its rewritten sources hold."""
        if self._hidden is None:
            self._hidden = set()
            for a in self.unswapped():
                self._hidden |= read_set(self.dir / 'hidden' / a['name'])
            opened = set()
            for a in self.areas:
                if a['name'] in self.state['swapped']:
                    opened |= read_set(self.dir / 'hidden' / a['name'])
            self._hidden |= opened - self.own_lines()
        return self._hidden

    def hit_digests(self, text):
        """Digests of the hidden and fingerprinted lines text holds (each line's bare form)."""
        fps, hid = self.fingerprints(), self.hidden_lines()
        out = set()
        for raw in text.split('\n'):
            out |= (hid & line_hashes(raw, HIDDEN_MIN)) | (fps & line_hashes(raw, FP_MIN))
        return out

    def frame_rx(self):
        """Stack frames and listings that name a hidden file: its line numbers and private names go."""
        if self._frames is None:
            targets = sorted({t for a in self.unswapped() for t in a['targets']}, key=len, reverse=True)
            stems = sorted({Path(t).name for t in targets}, key=len, reverse=True)
            # A bare file name (a stack frame) or the target's own path; AOSP's file of the same name is not it.
            alt = [r'(?<![\w./-])' + re.escape(n) for n in stems]
            alt += [r'(?<![\w.-])(?:[\w./-]*dine-atl/)?' + re.escape(t) for t in targets]
            self._frames = re.compile('(' + '|'.join(alt) + r')(?::\d+)+') if targets else None
        return self._frames

    def _name(self, m):
        return '[name]' if digest(m.group(0)) in self.names else m.group(0)

    def text_hits(self, text):
        """(hidden, fingerprint) counts of lines in text."""
        hidden = fp = 0
        fps, hid = self.fingerprints(), self.hidden_lines()
        for raw in text.split('\n'):
            if hid & line_hashes(raw, HIDDEN_MIN):
                hidden += 1
            elif fps & line_hashes(raw, FP_MIN):
                fp += 1
        return hidden, fp

    def redact_text(self, text):
        fps, hid = self.fingerprints(), self.hidden_lines()
        stem = self.frame_rx()
        out, n = [], 0
        for raw in text.split('\n'):
            if hid & line_hashes(raw, HIDDEN_MIN) or fps & line_hashes(raw, FP_MIN):
                out.append(MARK)
                n += 1
                continue
            plain = _ANSI.sub('', raw)
            if stem and stem.search(plain):
                new = re.sub(r'[\w$]+', self._name, stem.sub(r'\1', plain))
                if new != plain:
                    n += 1
                    raw = new
            out.append(raw)
        return '\n'.join(out), n

    def redact(self, value):
        """value with every hidden or fingerprinted line of every string replaced; (new value, count)."""
        if isinstance(value, str):
            return self.redact_text(value)
        if isinstance(value, list):
            items = [self.redact(v) for v in value]
            return [v for v, _ in items], sum(n for _, n in items)
        if isinstance(value, dict):
            items = {k: self.redact(v) for k, v in value.items()}
            return {k: v for k, (v, _) in items.items()}, sum(n for _, n in items.values())
        return value, 0

    def path_reason(self, token, cwd, search=False, bare=False):
        """Why a path a tool would touch is denied, or None. bare: a word with no slash, which may be a file
        name in cwd; only exact denials apply to it."""
        t = token.strip().strip('\'"')
        if _PROC_VIEW.match(t):
            return 'process views of the filesystem are denied in the room'
        for path in _resolve(token, cwd):
            r = self._path_reason(path, token, search and not bare, bare)
            if r:
                return r
        return None

    def _path_reason(self, path, token, search, bare):
        if path in self.parents:
            return f'{path} is a parent of the dirty checkout' if search else None
        if path == self.real or path.startswith(self.real + '/'):
            return 'the dirty checkout is outside the room'
        for root in self.denied_roots:
            if path == root or path.startswith(root.rstrip('/') + '/'):
                return f'{root} is denied in the room'
        if path in self.hidden_targets():
            return 'a rewrite target of a later area'
        return None

    def glob_reason(self, token, cwd):
        """A glob that expands to a hidden target or a denied path."""
        t = os.path.expanduser(token.strip().strip('\'"'))
        if not _GLOB.search(t) or '**' in t:
            return None
        pattern = t if t.startswith('/') else os.path.join(cwd or '/', t)
        for match in itertools.islice(glob.iglob(pattern, recursive=True), 5000):
            r = self.path_reason(match, cwd, bare=True)
            if r:
                return r
        return None

    def _runner(self):
        return ['/usr/bin/python3', '-I', str(self.root / 'tools/cleanroom/filter.py'), '--run', '--']

    def wrap(self, cmd):
        """cmd run by filter.py, which redacts its output on every exit path."""
        return ' '.join(map(shlex.quote, self._runner())) + ' ' + shlex.quote(cmd)

    def unwrap(self, cmd):
        """The command a runner form runs, through every layer, when cmd is exactly wrap(inner); else None."""
        inner = None
        while True:
            try:
                words = shlex.split(cmd)
            except ValueError:
                return inner
            if len(words) != 6 or words[:5] != self._runner() or self.wrap(words[5]) != cmd:
                return inner
            inner = cmd = words[5]

    def is_excluded(self, cmd):
        """cmd is one simple command that sandbox.excludedCommands of flag-settings.json lists."""
        path = self.dir / 'flag-settings.json'
        if not path.exists():
            return False
        patterns = json.loads(path.read_text()).get('sandbox', {}).get('excludedCommands', [])
        c = cmd.strip()
        if c.endswith(' 2>&1'):
            c = c[:-len(' 2>&1')].rstrip()
        if '$(' in c or '`' in c or '\n' in c:
            return False
        try:
            if any(_is_operator(w) for w in _shell_words(c)):
                return False
        except ValueError:
            return False
        for p in patterns:
            if p.endswith(' *') and (c == p[:-2] or c.startswith(p[:-1])) or c == p:
                return True
        return False

    def guard_path(self, path):
        for d in GUARDED:
            base = str(self.root / d)
            if path == base or path.startswith(base + '/'):
                return d
        return None

    def string_reason(self, text):
        if re.search(re.escape(self.real) + r'(?![\w.-])', text):
            return 'the dirty checkout is outside the room'
        low = text.lower()
        for s in self.strings:
            if s in low:
                return f'"{s}" is denied in the room'
        for tok in re.findall(r'(?<![0-9a-f])[0-9a-f]{7,40}(?![0-9a-f])', low):
            if any(sha.startswith(tok) or tok.startswith(sha) for sha in self.shas):
                return 'a commit of the upstream range'
        return None

    def command_reason(self, cmd, cwd):
        r = self.string_reason(cmd)
        if r:
            return r
        for name, rx in COMMAND_RULES:
            if rx.search(cmd):
                return f'{name} is denied in the room'
        start = cwd
        for segment in re.split(r'&&|\|\||[;|\n]', cmd):
            words = segment.strip().lstrip('({').split()
            if len(words) == 2 and words[0] == 'cd':
                r = self.path_reason(words[1], cwd)
                if r:
                    return r
                cwd = next(iter(_resolve(words[1], cwd)), cwd)
                continue
            program, _ = _program_index(words)
            name = os.path.basename(words[program]) if program < len(words) else ''
            if name in DENIED_PROGRAMS:
                return f'{name} is denied in the room'
            search = name in SEARCHERS
            for tok in path_tokens(segment):
                r = self.path_reason(tok, cwd, search=search)
                if r:
                    return r
        return self.dbg_reason(cmd) or self.word_reason(cmd, start)

    def dbg_reason(self, cmd):
        """tools/dine dbg runs lldb outside the sandbox: raw commands only from a list of reading verbs."""
        m = re.search(r'\bdbg\b(?:\s+--?\S+(?:\s+[^-\s]\S*)?)*?\s+(cmd|exec)\s+(.*)', cmd, re.S)
        if not m:
            return None
        rest = m.group(2).strip().strip('\'"')
        if _DBG_CALLS.search(rest):
            return 'calls that reach files or programs are denied in tools/dine dbg'
        if m.group(1) == 'cmd' and not _DBG_VERBS.match(rest):
            return 'this lldb command is not on the room\'s list for tools/dine dbg cmd'
        return None

    def word_reason(self, cmd, cwd):
        """The command as the shell splits it: quotes joined, cd followed, globs expanded, bare file names
        checked, and guard files named only as the program to run."""
        try:
            words = _shell_words(cmd)
        except ValueError:
            return None
        redirect = False
        for punct, group in itertools.groupby(words, key=_is_operator):
            seg = list(group)
            if punct:
                redirect = any(c in w for w in seg for c in '<>')
                continue
            if seg[0] == 'cd' and len(seg) == 2:
                r = self.path_reason(seg[1], cwd)
                if r:
                    return r
                cwd = next(iter(_resolve(seg[1], cwd)), cwd)
                continue
            program, why = _program_index(seg)
            if why:
                return why
            name = os.path.basename(seg[program]) if program < len(seg) else ''
            if redirect:
                program = -1
            elif name == 'ln':
                r = self.link_reason(seg[program + 1:], cwd)
                if r:
                    return r
            search = name in SEARCHERS
            for i, w in enumerate(seg):
                if not w or w.startswith('-') and '/' not in w:
                    continue
                r = self.path_reason(w, cwd, search=search and '/' in w, bare='/' not in w)
                if not r and name not in LISTERS:
                    r = self.glob_reason(w, cwd)
                if r:
                    return r
                if i != program and (redirect or name not in READERS):
                    for path in _resolve(w, cwd):
                        d = self.guard_path(path)
                        if d:
                            return f'{d} is write-protected in the room'
        return None

    def link_reason(self, args, cwd):
        """ln -s: each target as the link will resolve it, from the link's directory."""
        words, linkdir, symbolic, skip = [], None, False, None
        for a in args:
            if skip:
                linkdir = a if skip == 't' else linkdir
                skip = None
            elif a.startswith('--'):
                name, eq, value = a.partition('=')
                symbolic |= _long(name, '--symbolic')
                if _long(name, '--target-directory') or _long(name, '--suffix'):
                    target = _long(name, '--target-directory')
                    if eq:
                        linkdir = value if target else linkdir
                    else:
                        skip = 't' if target else 'S'
            elif a.startswith('-') and a != '-':
                for j, ch in enumerate(a[1:], 1):
                    symbolic |= ch == 's'
                    if ch in 'tS':
                        if a[j + 1:]:
                            linkdir = a[j + 1:] if ch == 't' else linkdir
                        else:
                            skip = ch
                        break
            else:
                words.append(a)
        if not symbolic or not words:
            return None
        if linkdir is not None:
            base = _resolve(linkdir, cwd)[0]
        elif len(words) == 1:
            base = cwd
        else:
            last = words.pop()
            base = _resolve(last, cwd)[0]
            if not (last.endswith('/') or os.path.isdir(base)):
                base = os.path.dirname(base)
        for target in words:
            r = self.path_reason(target, base)
            if r:
                return r
        return None

    def url_reason(self, url):
        r = self.string_reason(url)
        if r:
            return r
        m = re.match(r'^[a-z]+://([^/:?#]+)', url.strip(), re.I)
        host = (m.group(1) if m else '').lower()
        if not any(host == d or host.endswith('.' + d) for d in self.domains):
            return f'{host or url} is not on the room\'s web allowlist'
        return None

    def input_reason(self, tool, inp, cwd):
        """Why a tool call is denied, or None."""
        if tool == 'WebSearch':
            return 'web search is off in the room'
        if tool == 'Monitor':
            return 'Monitor is off in the room: its events skip the output guard'
        if tool in ('Bash', 'BashOutput'):
            for host in inp.get('allowed_domains') or []:
                r = self.url_reason(f'https://{host}/')
                if r:
                    return r
            cmd = str(inp.get('command', ''))
            inner = self.unwrap(cmd)
            return self.command_reason(cmd if inner is None else inner, cwd)
        if tool == 'WebFetch':
            return self.url_reason(str(inp.get('url', '')))
        if tool in ('Read', 'Edit', 'Write', 'MultiEdit', 'NotebookEdit', 'NotebookRead'):
            p = inp.get('file_path') or inp.get('notebook_path') or ''
            r = self.path_reason(str(p), cwd)
            if r:
                return r
            if tool != 'Read' and tool != 'NotebookRead':
                for full in _resolve(str(p), cwd):
                    d = self.guard_path(full)
                    if d:
                        return f'{d} is write-protected in the room'
                    if not (full.startswith(str(self.root) + '/') or full.startswith('/tmp/')):
                        return 'writes go only to the room and /tmp'
                    if full in self.upstream:
                        return ('an upstream-holding file outside the rewrite set; stop and report it to the '
                                'orchestrator')
            return None
        if tool.startswith('mcp__') or 'Mcp' in tool:
            return 'MCP tools are off in the room'
        if tool in ('Grep', 'Glob', 'LS'):
            for key in ('path', 'pattern') if tool != 'Grep' else ('path',):
                v = inp.get(key)
                if v:
                    r = self.path_reason(_glob_root(str(v)), cwd, search=True)
                    if r:
                        return r
            return None
        return self.string_reason(json.dumps(inp))


class LaneRoom(Room):
    """What the audit looks for in a lane room's transcripts, from the sets fingerprints.lane_sets wrote."""

    def __init__(self, lane, root, state, own=True):
        """own: lines the room's files hold now are not counted; False for text a session wrote."""
        self.root, self.dir, self.own = Path(root), Path(state), own
        self.rules = WebRules(lane)
        self._own = None
        self.git_dir = self.dir / 'git/dine-atl'
        names = ('hidden', 'fingerprints') if own else ('written', 'written')
        for path in (self.git_dir, *(self.dir / 'sets' / n for n in names)):
            if not path.exists():
                raise SystemExit(f'{path} is missing: the room of {lane} can\'t be audited')
        self._hidden, self._fp = (read_set(self.dir / 'sets' / n) - self.own_lines() for n in names)

    def input_reason(self, tool, inp, cwd=None):
        return self.rules.input_reason(tool, inp)


# What room sessions must not write: the guards, and the repo configs that can name a program for the git
# calls the guard and swap.py make outside the sandbox (core.fsmonitor, filter drivers).
GUARDED = ('.claude', '.cleanroom', 'tools/cleanroom', 'tools/dine', '.git/config', 'dine-atl/.git/config')
LISTERS = ('ls', 'echo', 'printf', 'stat', 'test', '[', 'wc', 'du', 'file', 'basename', 'dirname', 'realpath',
           'readlink')
READERS = ('cat', 'head', 'tail', 'less', 'more', 'grep', 'egrep', 'rg', 'ls', 'wc', 'diff', 'stat', 'file',
           'md5sum', 'sha256sum')
SEARCHERS = ('find', 'grep', 'egrep', 'rg', 'ag', 'fd', 'ls', 'du', 'tree', 'locate', 'rsync', 'tar', 'zip', 'cp')
_DBG_VERBS = re.compile(r'(?:bt|thread|frame|breakpoint|br|b|watchpoint|process\s+(?:continue|interrupt|status|kill)|'
                        r'continue|c|next|n|step|s|si|ni|finish|up|down|register\s+read|target\s+modules\s+list|'
                        r'image\s+list|image\s+lookup|p|po|print|expr|expression|v|var|vo|settings\s+show)(?:\s|$)')
# Words that reach files or programs from an allowed verb: breakpoint and stop commands, scripted steps,
# expressions that open files (C, Objective-C, JNI).
_DBG_CALLS = re.compile(r'\b(?:system|popen|fopen|open|openat|read|pread|mmap|syscall|dlopen|dlsym|exec\w*|posix_spawn\w*|'
                        r'fork)\s*\(|\b(?:platform|script|command|python|disassemble|di|dis|step-scripted|stop-hook)\b|'
                        r'--python-class|\s-P\b|ContentsOf|NSFileHandle|FileManager|NSData|FindClass|Call\w*Method')
_PROC_VIEW = re.compile(r'^/(?:proc/[^/]+/(?:root|cwd|fd|fdinfo|map_files|task)|dev/fd)(?:/|$)')
_GIT = r'\bgit\b(?:\s+(?:-[Cc]\s+\S+|--?[\w-]+(?:=\S+)?))*\s+'


def _word(w):
    return re.compile(r'(?:^|[\s;&|(`/])' + w + r'(?=\s|$)')


DENIED_PROGRAMS = ('gdb', 'strings')


def _program(w):
    return re.compile(r'(?:^|[;&|(`]|\b(?:xargs|env|time|nohup|exec)\s)\s*(?:\S*/)?' + w + r'(?=\s|$)', re.M)


COMMAND_RULES = [
    ('git ' + m, re.compile(_GIT + m + r'\b'))
    for m in ('submodule', 'fetch', 'clone', 'pull', 'remote', 'ls-remote', 'archive', 'clean')
] + [
    ('git stash of untracked files', re.compile(_GIT + r'stash\b[^;&|\n]*\s(?:-a|--all|-u|--include-untracked)(?=\s|$)')),
    ('git add --force', re.compile(_GIT + r'add\b[^;&|\n]*\s(?:-f|--force)(?=\s|$)')),
    # Its old and new words come on separate lines, which a line-by-line redaction can't pair.
    ('git --word-diff=porcelain', re.compile(_GIT + r'[^;&|\n]*--word-diff=porcelain\b')),
] + [
    (w, _word(w)) for w in ('gh', 'ssh', 'scp', 'sftp')
] + [
    (w, _program(w)) for w in DENIED_PROGRAMS
] + [
    ('claude ' + m, re.compile(r'(?:^|[\s;&|(`/])claude\s[^;&|\n]*?(?<=\s)' + m + r'(?=\s|$)'))
    for m in ('logs', 'attach', '--resume', '-r', '--continue', '-c')
] + [
    ('javap -c, -l, -p, -v', re.compile(r'\bjavap\b[^;&|\n]*\s-(?:c|l|p|private|v|verbose)(?=\s|$)')),
    ('dexdump', re.compile(r'\bdexdump\b')),
    ('baksmali', re.compile(r'\bbaksmali\b')),
    ('jadx', re.compile(r'\bjadx\b')),
    ('a disassembler', re.compile(r'\b(?:llvm-)?objdump\b[^;&|\n]*\s(?:-[a-zA-Z]*[dDS]|--disassemble|--source)')),
    ('Windows programs', re.compile(r'\.exe\b|\bwsl\.localhost\b|\bwsl\$', re.I)),
]

_GLOB = re.compile(r'[*?\[{]')


def _glob_root(p):
    parts = p.split('/')
    for i, part in enumerate(parts):
        if _GLOB.search(part):
            return '/'.join(parts[:i]) or ('/' if p.startswith('/') else '.')
    return p


def _resolve(token, cwd):
    """The path as written and with its links followed (a link inside the room may point out of it)."""
    t = token.strip().strip('\'"')
    if not t:
        return []
    t = re.sub(r'^\$\{?HOME\}?', os.path.expanduser('~'), t)
    t = os.path.expanduser(t)
    t = _glob_root(t)
    if not t.startswith('/'):
        t = os.path.join(cwd or '/', t)
    t = re.sub(r'^/+', '/', os.path.normpath(t))
    real = os.path.realpath(t)
    return [t] if real == t else [t, real]


_ASSIGN = re.compile(r'^[A-Za-z_][A-Za-z0-9_]*=')
_ENV_LONG = ('--ignore-environment', '--null', '--debug')
# Programs that run the next one: (short options with an argument, long ones, words before the program).
_WRAPPERS = {'nohup': ('', (), 0), 'noglob': ('', (), 0), 'nocorrect': ('', (), 0), '-': ('', (), 0), 'setsid': ('', (), 0), 'command': ('', (), 0), 'exec': ('a', (), 0),
             'time': ('fo', ('--format', '--output'), 0), 'nice': ('n', ('--adjustment',), 0),
             'stdbuf': ('ioe', ('--input', '--output', '--error'), 0),
             'timeout': ('sk', ('--signal', '--kill-after'), 1)}


def _long(word, option):
    """word names option: getopt takes any unambiguous prefix of a long option."""
    return len(word) > 2 and option.startswith(word)


def _program_index(seg):
    """(index of the word that names the program a segment runs, None) after NAME=value words, env, the
    wrappers, uv run, python and its options; (index, reason) for an env option that could hide the program
    (a directory, an argv0, a split command line)."""
    i = 0
    while i < len(seg):
        base = os.path.basename(seg[i])
        if _ASSIGN.match(seg[i]):
            i += 1
        elif base == 'env':
            i += 1
            while i < len(seg) and (seg[i].startswith('-') or _ASSIGN.match(seg[i])):
                w = seg[i].split('=', 1)[0] if seg[i].startswith('--') else seg[i]
                if w.startswith('-') and not (w in ('-', '--') or set(w[1:]) <= set('i0v') and w[1:2] != '-'
                                              or '=' not in seg[i] and any(_long(w, o) for o in _ENV_LONG)):
                    return i, 'env options other than -i, -0 and -v are denied in the room'
                i += 1
        elif seg[i:i + 2] == ['uv', 'run']:
            i += 2
            while i < len(seg) and seg[i].startswith('-'):
                i += 1
        elif base in _WRAPPERS:
            short, longs, before = _WRAPPERS[base]
            i += 1
            while i < len(seg) and seg[i].startswith('-') and seg[i] != '-':
                w = seg[i]
                i += 1
                if w.startswith('--'):
                    i += '=' not in w and any(_long(w, o) for o in longs)
                else:
                    j = next((j for j, ch in enumerate(w[1:], 1) if ch in short), None)
                    i += j == len(w) - 1
            i += before
        else:
            break
    if i < len(seg) and os.path.basename(seg[i]) in ('python', 'python3'):
        i += 1
        while i < len(seg) and seg[i].startswith('-'):
            i += 1
    return i, None


def _shell_words(cmd):
    """cmd split as the shell splits it, operators as words of their own; ValueError on open quotes."""
    lex = shlex.shlex(cmd, posix=True, punctuation_chars=';&|()<>')
    lex.whitespace_split = True
    lex.commenters = ''
    return list(lex)


def _is_operator(word):
    return bool(word) and set(word) <= set(';&|()<>')


def git(repo, *args, git_dir=None):
    """git's stdout in a room repo, run outside the sandbox: its fsmonitor and hooks would run room code.
    git_dir: a copy of the repo's .git that the room can't write, since filter drivers would too."""
    where = ['--git-dir', str(git_dir), '--work-tree', str(repo)] if git_dir else []
    return subprocess.run(['git', '-C', str(repo), *where, '-c', 'core.fsmonitor=false', '-c', 'core.hooksPath=/dev/null',
                           *args], capture_output=True, text=True).stdout


def _changed_files(repo, git_dir=None):
    """Files of repo that differ from its root commit or are new and not ignored."""
    if not git_dir and not (repo / '.git').exists():
        return []
    root = git(repo, 'rev-list', '--max-parents=0', 'HEAD', git_dir=git_dir).split()
    files = set(git(repo, 'ls-files', '-o', '--exclude-standard', '-z', git_dir=git_dir).split('\0'))
    if root:
        files |= set(git(repo, 'diff', '--name-only', '-z', root[0], git_dir=git_dir).split('\0'))
    return sorted(f for f in files if f)


def path_tokens(cmd):
    """Words of a shell command that look like paths."""
    out = []
    for tok in re.split(r'[\s;&|()<>`]+', cmd):
        tok = tok.strip('\'"')
        if '=' in tok and not tok.startswith(('/', '.', '~')):
            tok = tok.split('=', 1)[1].strip('\'"')
        if not tok:
            continue
        if tok.startswith(('/', '~', '$HOME', '${HOME}')) or tok == '..' or '/' in tok:
            out.append(tok)
    return out


def find_room(start=None):
    p = Path(start or __file__).resolve()
    for cand in [p, *p.parents]:
        if (cand / '.cleanroom' / 'config.json').is_file():
            return cand
    return None
