# SPDX-License-Identifier: MIT
"""What the guard, the audit and the similarity check of the clean rooms share: the web rules, and the forms in
which a source line can stand in a tool's output."""
import hashlib
import json
import re
import subprocess
from pathlib import Path

from lanetable import lane_option

FP_MIN = 30
HIDDEN_MIN = 12
# The CLI's whole tool result for a call the guard denied: a ran command can print "clean room:" too.
DENIAL = re.compile(r'PreToolUse:\w+ hook error: clean room: [^\n]*\.')

WEB = ['android.googlesource.com', 'developer.android.com', 'source.android.com', 'developer.apple.com',
       'freebsoft.org', 'mesonbuild.com', 'registry.khronos.org', 'docs.vulkan.org', 'pypi.org',
       'files.pythonhosted.org']
# Names of XML namespaces that a layout or a manifest holds, no addresses.
XML_NAMES = ('http://schemas.android.com/', 'http://www.w3.org/')
STRINGS = ['gitlab.com', 'milolug/dine-atl', 'milolug/dine-art', 'translation_layer.git', 'translation-layer.git']


def web_domains(lane):
    """Hosts the lane's room reaches, by its sandbox and its guard. Whole hosts only: a sandbox can't hold a tool
    to a path, so a host with mirrors of the old code is none to add."""
    return WEB + lane_option(lane, 'web')


class WebRules:
    """What a lane room's guard denies. The mount namespace covers files; this covers the network."""

    def __init__(self, hosts):
        self.hosts = hosts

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
                    if not re.match(r'https?://(?:localhost|127\.0\.0\.1)\b', u) and not u.startswith(XML_NAMES)]
            return next((r for r in [*hosts, *urls, self.string_reason(command)] if r), None)
        return None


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
    return set(Path(path).read_text().split())


OWN_SOURCES = ('.java', '.c', '.h', '.m', '.cpp', '.in', 'Makefile', '.build', '.list', '.xml', '.kt', '.aidl', '.txt', '.json', '.py')


def file_digests(path):
    try:
        text = Path(path).read_text(errors='replace')
    except (FileNotFoundError, IsADirectoryError):
        return set()
    return {digest(norm(line)) for line in text.split('\n')}


def git(repo, git_dir, *args):
    """git's stdout on a room's tree. git_dir: a copy of its .git that the room can't write, since the config names
    programs that would run out here."""
    return subprocess.run(['git', '-C', str(repo), '--git-dir', str(git_dir), '--work-tree', str(repo), *args],
                          capture_output=True, text=True, check=True).stdout


def _changed_files(repo, git_dir):
    """Files of repo that differ from its root commit or are new and not ignored."""
    root = git(repo, git_dir, 'rev-list', '--max-parents=0', 'HEAD').split()
    files = set(git(repo, git_dir, 'ls-files', '-o', '--exclude-standard', '-z').split('\0'))
    files |= set(git(repo, git_dir, 'diff', '--name-only', '-z', root[0]).split('\0'))
    return sorted(f for f in files if f)


class LaneRoom:
    """What the audit looks for in a lane room's transcripts, from the sets fingerprints.lane_sets wrote."""

    def __init__(self, lane, root, state, own=True):
        """own: lines the room's dine-atl sources hold now are not counted (what a session saw); False for
        text it wrote."""
        files = [Path(state) / 'sets' / n for n in (('hidden', 'fingerprints') if own else ('written', 'written'))]
        saved = Path(state) / 'state.json'
        for path in (saved, *files):
            if not path.exists():
                raise SystemExit(f'{path} is missing: the room of {lane} can\'t be audited')
        info = json.loads(saved.read_text())
        self.rules = WebRules(WEB + info['options']['web'])
        atl, git_dir = Path(root) / info['repo'], Path(state) / 'git' / (info['repo'] or 'dine')
        if not git_dir.exists():
            raise SystemExit(f'{git_dir} is missing: the room of {lane} can\'t be audited')
        written = set()
        if own:
            for rel in _changed_files(atl, git_dir):
                if rel.endswith(OWN_SOURCES):
                    written |= file_digests(atl / rel)
        self.hidden, self.fingerprints = (read_set(f) - written for f in files)

    def hits(self, raw):
        """(hidden, fingerprint) digests that one line of text matches."""
        return self.hidden & line_hashes(raw, HIDDEN_MIN), self.fingerprints & line_hashes(raw, FP_MIN)

    def text_hits(self, text):
        """(hidden, fingerprint) counts of lines in text."""
        hits = [self.hits(raw) for raw in text.split('\n')]
        return sum(bool(h) for h, _ in hits), sum(bool(f) and not h for h, f in hits)

    def hit_digests(self, text):
        return set().union(*(h | f for h, f in map(self.hits, text.split('\n'))))
