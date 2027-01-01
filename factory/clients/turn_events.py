"""What a client's own stream says, as agent turn events (engine/python/turns.md). Codex and Antigravity so far.

    rows = decode("codex", lines, session=..., number=1, attempt=..., given=..., end=(0, "success"))
    report = itl_turns.explain(rows)

It reads a stream that was kept, starts nothing and writes nowhere. The launcher doesn't use it yet: what it prints and
records stays as it is. The events keep a client's conversation and the SHA-256 of the prompt. They keep no command,
path, output, reply or item ID of the client. Calls are numbered in the order in which the stream first names them.
"""
from __future__ import annotations

from collections.abc import Iterable
from decimal import Decimal
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
for folder in ("engine/python", "llm-dlc/tools"):
    if str(ROOT / folder) not in sys.path:
        sys.path.append(str(ROOT / folder))

import client_events  # noqa: E402
import itl_turns  # noqa: E402

# Codex prints nothing about a compaction in the middle of a turn. Its own log has it, which isn't read here.
OBSERVES = {"codex": ["progress", "tools", "tool-outcomes", "usage", "cost"],
            "agy": ["progress", "tools", "tool-outcomes", "compaction", "usage", "cost"]}
# How the launcher names an end (agent_client.Turn.ending). Any other name is a failure.
OUTCOMES = {"success": "answered", "error_cancelled": "cancelled", "error_timeout": "cancelled",
            "error_mismatched_thread": "mismatched"}
AGY_ENDS = {"DONE": "completed", "ERROR": "failed", "CANCELED": "cancelled"}
MISSED = object()  # as an END: nobody saw it, and the launcher recorded that


class Trace:
    """The events of one attempt, from its reservation on. An attempt without an end stays open."""

    def __init__(self, client: str, *, session: str, number: int, attempt: str, given: dict, turn: str | None = None):
        if client not in OBSERVES:
            raise ValueError(f"no decoder for the stream of {client}")
        self.client, self.attempt, self.resumed = client, attempt, given.get("resumed")
        self.rows: list[dict] = []
        self.conversation = None
        self.messages = self.calls = 0
        self.open: dict[tuple, tuple[str, str] | None] = {}
        self.closed = False  # the client has said how its turn ended
        self.strange = False  # it came back with another conversation, of which nothing belongs here
        known = {"model": given.get("model"), "effort": given.get("effort"), "resumes": self.resumed,
                 "prompt": (given.get("prompt") or {}).get("sha256")}
        self.add("TurnReserved", occurred=given.get("started"), turn=turn or f"{session}/{number}", session=session,
                 number=number, observes=list(OBSERVES[client]), **{k: v for k, v in known.items() if v})

    def add(self, kind: str, **facts) -> str:
        made = itl_turns.row(self.client, self.attempt, len(self.rows), kind, **facts)
        self.rows.append(made)
        return itl_turns.identity(made["source"], made["key"])

    def launched(self) -> None:
        self.add("TurnLaunched")

    def hear(self, event: dict) -> None:
        """Take in one event of the client's stream. What isn't known here adds nothing."""
        if not self.strange:
            (self._codex if self.client == "codex" else self._agy)(event)

    def cost(self, usd: float) -> None:
        """What this attempt alone cost, as the launcher worked it out (agent_client.Turn.result)."""
        self.add("CostReported", scope="attempt", usd=format(round(Decimal(str(usd)), 9).normalize(), "f"), basis="estimate")

    def not_started(self) -> None:
        """Its process could not be started. Instead of `launched`."""
        self.add("TurnSettled", outcome="not-started", basis="host")

    def settle(self, code: int | None, subtype: str) -> None:
        """The end that the launcher saw, by the name that it gives it."""
        self.add("TurnSettled", outcome=OUTCOMES.get(subtype, "failed"), basis="client" if self.closed else "host",
                 **({} if code is None else {"exit": code}))

    def missed(self) -> None:
        self.add("TurnSettled", outcome="unknown", basis="reconciled")

    def _bind(self, conversation) -> None:
        if not isinstance(conversation, str) or conversation == self.conversation:
            return
        if (self.conversation or self.resumed) not in (None, conversation):  # the launcher stops such a turn
            self.strange = True
            return
        self.add("ConversationBound", conversation=conversation, resumed=self.resumed is not None)
        self.conversation = conversation

    def _spoke(self) -> None:
        self.messages += 1
        self.add("TurnProgressed", messages=self.messages)

    def _tool(self, tool: str, handle: tuple | None, opening: bool, outcome: str | None, code=None) -> None:
        opened = None if opening or handle is None else self.open.pop(handle, None)
        if opened is None:
            self.calls += 1
        call, start = opened or (str(self.calls), None)
        if opening:
            start = self.add("ToolStarted", call=call, tool=tool)
            if handle is not None:  # two open calls of one name can't be told apart, so neither gets an end
                self.open[handle] = None if handle in self.open else (call, start)
            return
        self.add("ToolEnded", call=call, tool=tool, start=start, **({"exit": code} if type(code) is int else {}),
                 outcome=outcome if outcome in ("completed", "failed", "cancelled") else "unknown")

    def _used(self, reported, *, fresh: str, **names: str) -> None:
        """Both clients give the running counts of the whole conversation."""
        self.closed = True
        counts = {ours: reported[theirs] for ours, theirs in {"input": fresh, **names}.items()
                  if type(reported.get(theirs)) is int and reported[theirs] >= 0} if isinstance(reported, dict) else {}
        if self.client == "codex" and "input" in counts:  # its input holds the cached part as well
            fresh_part = counts.pop("input") - counts.get("cache_read", 0)
            if "cache_read" in counts and fresh_part >= 0:  # without that part nobody knows how much was fresh
                counts["input"] = fresh_part
        self.add("UsageReported", scope="conversation", tokens=counts)

    def _codex(self, event: dict) -> None:
        kind, item = event.get("type"), event.get("item")
        if kind == "thread.started":
            self._bind(event.get("thread_id"))
        elif kind in ("item.started", "item.completed") and isinstance(item, dict):
            what, ident = item.get("type"), item.get("id")
            if what in client_events.TOOLS:
                self._tool(what, (what, ident) if isinstance(ident, str) and ident else None, kind == "item.started",
                           item.get("status"), item.get("exit_code"))
            elif kind == "item.completed" and what == "agent_message":
                self._spoke()
        elif kind == "turn.completed":
            self._used(event.get("usage"), fresh="input_tokens", cache_read="cached_input_tokens",
                       cache_write="cache_write_input_tokens", output="output_tokens", reasoning="reasoning_output_tokens")
        elif kind == "turn.failed":
            self.closed = True

    def _agy(self, event: dict) -> None:
        kind = event.get("event")
        body = event.get(kind) if kind in ("init", "step_update", "result") else None
        if not isinstance(body, dict):
            body = {}
        named = event.get("conversation_id") or body.get("conversation_id")
        if kind in ("init", "result"):
            self._bind(named)
        if self.strange:
            return
        if kind == "result":
            # It gives no count of what it wrote into a cache.
            self._used(body.get("usage"), fresh="input_tokens", cache_read="cache_read_tokens", output="output_tokens",
                       reasoning="thinking_tokens")
        elif kind == "step_update" and named in (None, self.conversation):  # another conversation's step isn't ours
            what, index = body.get("step_type"), body.get("step_index")
            handle = (what, index) if type(index) is int else None
            if step := client_events.agy_step(body):
                name, state, outcome = step
                self._tool(client_events.AGY_TOOLS[name], handle, state == "ACTIVE", outcome)
            elif what == "tool":  # a tool that we have no name for still ran
                self._tool("other", handle, body.get("state") == "ACTIVE", AGY_ENDS.get(body.get("state")))
            elif what == "agent_response" and body.get("state") == "DONE":
                self._spoke()
            elif what == "checkpoint" and body.get("state") == "DONE":
                self.add("ContextCompacted", trigger="auto")


def decode(client: str, lines: Iterable[str], *, end=None, usd: float | None = None, **about) -> list[dict]:
    """The events of an attempt whose stream was kept. END is the exit status and the launcher's name for the end,
    MISSED, or None if nothing is known of one. A line that can't be read is passed over, as the launcher does."""
    trace = Trace(client, **about)
    trace.launched()
    for line in lines:
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if isinstance(event, dict):
            trace.hear(event)
    if usd is not None:
        trace.cost(usd)
    if end is MISSED:
        trace.missed()
    elif end:
        trace.settle(*end)
    return trace.rows
