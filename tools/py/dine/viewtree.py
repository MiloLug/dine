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
