# SPDX-License-Identifier: MIT
"""ATL's view-tree dump (`viewtree:` lines, dine-atl src/backends/ui/records/dump.c) as nodes with
window-px frames, the way the headless cli host's `tap <text>` places them."""

import re
from dataclasses import dataclass, field

NODE = re.compile(r'^viewtree: ( *)(\S+) (-?\d+),(-?\d+) (\d+)x(\d+)(?: "(.*)")?'
                  r'((?: (?:checked|pressed|invisible|gone|disabled|scroll -?\d+,-?\d+|ellipsize (?:start|middle|end)))*)$',
                  re.S)
WINDOW = re.compile(r"^viewtree: window (\S+) (-?\d+),(-?\d+) (\d+)x(\d+)(?: panel (-?\d+),(-?\d+) (\d+)x(\d+))?$")
STATE = re.compile(r" (scroll (-?\d+),(-?\d+)|ellipsize \S+|\S+)")
LOG_LINE = re.compile(r"^[VDIWEFA]/[^(]*\(\s*\d+\): ")
END = "viewtree: end"


@dataclass(frozen=True)
class Window:
    kind: str   # dialog, panel, toast or overlay
    x: int
    y: int
    w: int
    h: int
    panel: tuple[int, int, int, int] | None
    line: str


@dataclass
class Node:
    cls: str
    x: int
    y: int
    w: int
    h: int
    text: str | None
    states: tuple[str, ...]
    scroll: tuple[int, int]
    depth: int
    window: Window | None   # None: the shown activity's
    color: str | None = None
    runs: str | None = None   # the whole `textruns:` line

    @property
    def centre(self) -> tuple[int, int]:
        return self.x + self.w // 2, self.y + self.h // 2


@dataclass
class Tree:
    nodes: list[Node] = field(default_factory=list)
    windows: list[Window] = field(default_factory=list)

    @classmethod
    def parse(cls, lines) -> "Tree":
        """Lines that aren't the dump's own (an app's log line between them) are skipped. ValueError: a
        node whose parent line is missing."""
        tree = cls()
        # content origin of each open ancestor, by depth: its frame minus its scroll
        origins: list[tuple[int, int]] = []
        window = None
        last = None
        pending = None   # a node line whose text holds a newline, still open
        for line in lines:
            if pending is not None:
                if LOG_LINE.match(line):
                    continue
                pending += "\n" + line
                if not NODE.match(pending):
                    continue
                line, pending = pending, None
            if line == END:
                break
            if m := WINDOW.match(line):
                window = Window(m[1], int(m[2]), int(m[3]), int(m[4]), int(m[5]),
                                tuple(map(int, m.group(6, 7, 8, 9))) if m[6] else None, line)
                tree.windows.append(window)
                origins = [(0, 0), (window.x, window.y)]   # its root is at depth 1
                continue
            if line.startswith("textcolor: ") and last:
                last.color = line.removeprefix("textcolor: ")
                continue
            if line.startswith("textruns:") and last:
                last.runs = line
                continue
            if not line.startswith("viewtree: "):
                continue
            m = NODE.match(line)
            if not m:
                if line.count('"') % 2:
                    pending = line
                continue
            depth = len(m[1]) // 2
            if depth == 0:
                window, origins = None, [(0, 0)]
            if depth >= len(origins):
                raise ValueError(f"a node at depth {depth} under no parent in the dump: {line!r}")
            ox, oy = origins[depth]
            states, scroll = [], (0, 0)
            for s in STATE.finditer(m[8]):
                if s[2] is not None:
                    scroll = (int(s[2]), int(s[3]))
                else:
                    states.append(s[1])
            last = Node(m[2], ox + int(m[3]), oy + int(m[4]), int(m[5]), int(m[6]), m[7], tuple(states), scroll,
                        depth, window)
            tree.nodes.append(last)
            del origins[depth + 1:]
            origins.append((last.x - scroll[0], last.y - scroll[1]))
        return tree

    def find(self, text: str | None = None, cls: str | None = None, nth: int | None = None) -> Node:
        """The node with this text and/or class; `nth` picks among several in dump order, else there
        must be one."""
        hits = [n for n in self.nodes if (text is None or n.text == text) and (cls is None or n.cls == cls)]
        what = " ".join(filter(None, [f"of class {cls}" if cls else None, f'with text "{text}"' if text is not None
                                      else None]))
        if nth is not None:
            if nth >= len(hits):
                raise LookupError(f"no node #{nth} {what} in the dump ({len(hits)} there)")
            return hits[nth]
        if len(hits) != 1:
            raise LookupError(f"{f'{len(hits)} nodes' if hits else 'no node'} {what} in the dump")
        return hits[0]


# a view's state (checked, scroll 0,20, ...) follows its text, and is no part of the shape
_VIEWTREE_LINE = re.compile(r'viewtree: ( *)(\S+) (-?\d+),(-?\d+) (\d+)x(\d+)( ".*")?(?: (?:checked|pressed|invisible|gone|disabled|scroll -?\d+,-?\d+|ellipsize (?:start|middle|end)))*$')


@dataclass
class _Node:
    depth: int
    name: str
    x: int
    y: int
    w: int
    h: int
    text: str | None
    prev: "_Node | None" = None  # the previous sibling


def _viewtree(lines: list[str]) -> list[_Node] | None:
    nodes: list[_Node] = []
    for line in lines[:-1]:
        m = _VIEWTREE_LINE.match(line)
        if not m:
            return None
        node = _Node(len(m[1]) // 2, m[2], int(m[3]), int(m[4]), int(m[5]), int(m[6]), m[7])
        node.prev = next((n for n in reversed(nodes) if n.depth <= node.depth), None)
        if node.prev and node.prev.depth != node.depth:
            node.prev = None
        nodes.append(node)
    return nodes


def _shape_problem(got: _Node, want: _Node, root: tuple[_Node, _Node]) -> str | None:
    if (got.depth, got.name, got.text) != (want.depth, want.name, want.text):
        return "another view"
    if got.x != want.x:
        return "another x"
    if want.y == 0 and got.y != 0:
        return "y not 0"
    if want.prev and want.y == want.prev.y + want.prev.h and got.y != got.prev.y + got.prev.h:
        return "not below its previous sibling"
    if want.text is not None and (got.w <= 0 or got.h <= 0):
        return "empty text"
    if want.text is None and (want.w, want.h) == (root[1].w, root[1].h) and (got.w, got.h) != (root[0].w, root[0].h):
        return "doesn't fill the window"
    return None


def shape_problem(log: str, golden: str) -> str | None:
    """The `viewtree:` lines among `log`'s against the Linux golden file's: their shape (`_shape_problem`),
    since window and text sizes differ on the phone."""
    got_lines = [line.rstrip() for line in log.splitlines() if line.startswith("viewtree:")]
    want_lines = [line.rstrip() for line in golden.splitlines()]
    got, want = _viewtree(got_lines), _viewtree(want_lines)
    problem = None
    if got is None or want is None or got_lines[-1:] != ["viewtree: end"] or len(got) != len(want) or not want:
        problem = "another tree"
    else:
        problem = next((f"line {i + 1}: {p}" for i, (g, w) in enumerate(zip(got, want))
                        if (p := _shape_problem(g, w, (got[0], want[0])))), None)
    if not problem:
        return None
    return f"viewtree differs from the Linux golden ({problem}):\n  got:  " + "\n        ".join(got_lines) + \
        "\n  want: " + "\n        ".join(want_lines)
