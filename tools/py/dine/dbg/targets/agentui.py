"""`ui` commands through an app's UI agent (agent.py), for the targets that have one."""

from __future__ import annotations

import json

from .. import agent, match
from .base import CmdError


class AgentUi:
    """Mixin for a Target. It provides `_request(line, timeout)` (raises agent.AgentDown when nothing
    listens), `_stopped_at()` (where lldb holds the app, or None), `_no_agent()` and `_went_away()`
    (what to say when the agent is missing before or after an action), and sets `_ui = []`, `_values = []`
    and `_frames = []`."""

    def _agent(self, line: str, timeout: float = 10) -> dict:
        if where := self._stopped_at():
            raise CmdError(f"the app is stopped at {where} and can't answer UI requests: tools/dine dbg continue")
        try:
            return self._request(line, timeout)
        except agent.AgentDown:
            raise CmdError(self._no_agent()) from None

    def _ls(self) -> agent.Labels:
        r = self._agent("ls")
        self._ui = agent.labels_of(r)
        self._values = agent.values_of(r)
        self._frames = agent.frames_of(r)
        return self._ui

    def _settle(self) -> tuple[str, dict]:
        """Waits for the screen the last action led to; text to append, and the reply. No stop check
        first: an action that runs into a breakpoint stops the app right after the action's reply."""
        try:
            r = self._request("settle 3000", 8)
        except agent.AgentDown:
            raise CmdError(self._went_away()) from None
        if "stopped" in r:
            return f"; stopped at {r['stopped']}", r
        self._ui = agent.labels_of(r)
        self._values = agent.values_of(r)
        self._frames = agent.frames_of(r)
        if not r["ran"]:
            return "; the app's main thread hasn't run it yet after 3 s (busy?)", r
        return "\nscreen: " + agent.screen(self._ui) + ("" if r["settled"] else " (still changing after 3 s)"), r

    def _pick(self, arg: str) -> int:
        if arg.startswith("#") and arg[1:].isdigit():
            i = int(arg[1:])
            if i >= len(self._ui):
                raise CmdError(f"no {arg} in the last `ui ls` ({len(self._ui)} elements)")
            return i
        return agent.pick(self._ls(), arg)

    def _refusal(self, label: str, e: CmdError) -> CmdError:
        """What to raise when the agent refuses an action on `label`."""
        return e

    def do_ui_ls(self):
        return agent.listing(self._ls(), self._values)

    def ui_find(self, label: str, timeout: float) -> str | None:
        """None also while the agent can't answer: the wait's own stop and exit checks report those."""
        if self._stopped_at():
            return None
        m = match.loose(label)
        try:
            r = self._request("ls", min(timeout, 2))
        except (agent.AgentDown, CmdError, OSError):
            return None
        return next((l for _, l in agent.labels_of(r) if m(l)), None)

    def do_ui_activate(self, arg=None, timeout=60):
        if not arg:
            raise CmdError("usage: tools/dine dbg ui activate <label|#N>")
        i = self._pick(arg)
        label = self._ui[i][1]
        try:
            self._agent(f"activate {i} {json.dumps(label)}")
        except CmdError as e:
            raise self._refusal(label, e) from None
        tail, r = self._settle()
        if r.get("ran") and r.get("result") is False:
            raise CmdError(f"{label!r} declined the activation (back navigation: tools/dine dbg ui back)")
        return f"activated {label!r}" + tail

    def do_ui_insert(self, arg=None, text=None, timeout=60):
        if not arg or text is None:
            raise CmdError("usage: tools/dine dbg ui insert <label|#N> <text>")
        i = self._pick(arg)
        label = self._ui[i][1]
        self._agent(f"insert {i} {json.dumps([label, text])}")
        tail, r = self._settle()
        if r.get("ran") and r.get("result") is False:
            raise CmdError(f"{label!r} takes no text (not a text field, or it can't take the focus)")
        return f"inserted {text!r} into {label!r}" + tail
