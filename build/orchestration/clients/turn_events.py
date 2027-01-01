"""What a client's own stream says, as agent turn events (engine/python/turns.md). Claude Code, Codex, Antigravity and the
offline workers, whose kept stream is the one that the loops read.

    rows = decode("codex", lines, session=..., number=1, attempt=..., given=..., end=(0, "success"))
    report = itl_turns.explain(rows)

It starts nothing and writes nowhere. turn_recording.py uses it in a launch, if the operator asks for that. The events keep a client's conversation and the SHA-256 of the prompt. They keep no command,
path, output, reply or item ID of the client. Calls are numbered in the order in which the stream first names them.
"""
from __future__ import annotations

from collections.abc import Iterable
from decimal import Decimal
import json

from engine.python import itl_turns
from factory.clients import tool_steps

# Codex prints nothing about a compaction in the middle of a turn. Only whoever reads its own log as well can see one (LOG).
LOG = ("codex",)
OBSERVES = {"codex": ["progress", "tools", "tool-outcomes", "usage", "cost"],
            **dict.fromkeys(("claude", "agy", "opencode", "pi"), ["progress", "tools", "tool-outcomes", "compaction", "usage", "cost"])}
# How the launcher names an end (agent_client.Turn.ending). Any other name is a failure.
OUTCOMES = {"success": "answered", "error_cancelled": "cancelled", "error_timeout": "cancelled",
            "error_mismatched_thread": "mismatched"}
STOPPED = (130, 143)  # the exit status of a program that SIGINT or SIGTERM ended
AGY_ENDS = {"DONE": "completed", "ERROR": "failed", "CANCELED": "cancelled"}
MISSED = object()  # as an END: nobody saw it, and the launcher recorded that


class Trace:
    """The events of one attempt, from its reservation on. An attempt without an end stays open."""

    def __init__(self, client: str, *, session: str, number: int, attempt: str, given: dict, turn: str | None = None,
                 evidence: list[dict] | None = None, clock=lambda: None, log: bool = False):
        """CLOCK gives the time of an event, if it is heard as it happens. LOG says that the client's own log is read too."""
        if client not in OBSERVES:
            raise ValueError(f"no decoder for the stream of {client}")
        self.client, self.attempt, self.resumed = client, attempt, given.get("resumed")
        self.rows: list[dict] = []
        self.next = 0  # the position of the next event
        self.clock = clock
        self.conversation = None  # bound by the client's own word
        self.named = session if client == "claude" else self.resumed  # the one that this turn belongs to, as far as anything said so
        self.messages = self.calls = 0
        self.open: dict[tuple, tuple[str, str] | None] = {}
        self.names: dict[str, str] = {}  # the tool of each call, where its end doesn't say it
        self.results: list[bool] = []  # of Claude Code: whether each result is an answer
        self.unanswered = False  # it began again after a result, and that part has none yet
        self.closed = False  # the client has said how its turn ended
        self.strange = False  # it came back with another conversation, of which nothing belongs here
        known = {"model": given.get("model"), "effort": given.get("effort"), "resumes": self.resumed,
                 "prompt": (given.get("prompt") or {}).get("sha256")}
        self.add("TurnReserved", occurred=given.get("started"), turn=turn or f"{session}/{number}", session=session,
                 number=number,
                 observes=[*OBSERVES[client], *(["compaction"] if log and client in LOG else [])], **{k: v for k, v in known.items() if v},
                 **({"evidence": evidence} if evidence else {}))

    @classmethod
    def again(cls, reserved: dict, after: int | None = None) -> "Trace":
        """The trace of a recorded reservation, to go on with. AFTER is how many events of it are there, if they stay as they
        are. Without it the events are made anew from the reservation on."""
        data = reserved["data"]
        made = cls(data["client"], session=data["session"], number=data["number"], attempt=data["attempt"], turn=data["turn"],
                   evidence=data.get("evidence"), log="compaction" in data["observes"],
                   given=dict(model=data.get("model"), effort=data.get("effort"), resumed=data.get("resumes"),
                              prompt={"sha256": data.get("prompt")}, started=reserved.get("occurred")))
        if after is not None:
            made.rows, made.next = [], after
        return made

    def lost(self) -> None:
        """Leave out a position, so that a reader notices that events are missing here."""
        self.next += 1

    def add(self, kind: str, **facts) -> str:
        facts.setdefault("occurred", self.clock())
        made = itl_turns.row(self.client, self.attempt, self.next, kind, **facts)
        self.rows.append(made)
        self.next += 1
        return itl_turns.identity(made["source"], made["key"])

    def launched(self) -> None:
        self.add("TurnLaunched")

    def hear(self, event: dict) -> None:
        """Take in one event of the client's stream. What isn't known here adds nothing."""
        if not self.strange:
            {"codex": self._codex, "agy": self._agy, "claude": self._claude}.get(self.client, self._worker)(event)

    def cost(self, usd: float) -> None:
        """What this attempt alone cost, as the launcher worked it out (agent_client.Turn.result). For Claude Code that is the
        rise of the client's own total (session_costs.py)."""
        self.add("CostReported", scope="attempt", usd=_written(usd), basis="client" if self.client == "claude" else "estimate")

    def not_started(self) -> None:
        """Its process could not be started. Instead of `launched`."""
        self.add("TurnSettled", outcome="not-started", basis="host")

    def settle(self, code: int | None, subtype: str) -> None:
        """The end that the launcher saw, by the name that it gives it."""
        self.add("TurnSettled", outcome=OUTCOMES.get(subtype, "failed"), basis="client" if self.closed else "host",
                 **({} if code is None else {"exit": code}))

    def said(self, code: int | None) -> str:
        """The end of a turn of Claude Code, as the launcher would name it. Its loop sees the results and the exit status."""
        if self.strange:
            return "error_mismatched_thread"
        if self.results and not self.unanswered:
            return "success" if all(self.results) else "error_during_execution"
        return "error_cancelled" if code in STOPPED else "error_no_result"

    def missed(self) -> None:
        self.add("TurnSettled", outcome="unknown", basis="reconciled")

    def _ours(self, *conversations) -> bool:
        """Whether all these names, as far as they are there, are the one conversation of this turn."""
        for conversation in filter(None, conversations):
            if conversation != (self.named or conversation):
                return False
            self.named = conversation
        return True

    def _bind(self, conversation) -> None:
        if conversation and conversation != self.conversation:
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
            self.strange = not self._ours(event.get("thread_id"))  # the launcher stops such a turn
            if not self.strange:
                self._bind(event.get("thread_id"))
        elif kind in ("item.started", "item.completed") and isinstance(item, dict):
            what, ident = item.get("type"), item.get("id")
            if what in tool_steps.TOOLS:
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
        envelope, inner = event.get("conversation_id"), body.get("conversation_id")
        if not self._ours(envelope, inner):
            # A step of another conversation isn't ours. A turn that begins or ends as another one is none that we know.
            self.strange = kind != "step_update"
            return
        if kind == "init":
            self._bind(envelope or inner)
        elif kind == "result":
            self._bind(inner)  # its envelope alone binds nothing (agy_client._read_agy_stream)
            # Nobody has confirmed that its count of cache writes runs on like the others, so that one is left out.
            self._used(body.get("usage"), fresh="input_tokens", cache_read="cache_read_tokens", output="output_tokens",
                       reasoning="thinking_tokens")
        elif kind == "step_update":
            what, index, info = body.get("step_type"), body.get("step_index"), body.get("tool_info")
            tool = body.get("tool_name") or (info.get("name") if isinstance(info, dict) else None)
            handle = (str(tool), index) if type(index) is int else None
            if step := tool_steps.agy_step(body):
                name, state, outcome = step
                self._tool(tool_steps.AGY_TOOLS[name], handle, state == "ACTIVE", outcome)
            elif what == "tool":  # a tool that we have no name for still ran
                self._tool("other", handle, body.get("state") == "ACTIVE", AGY_ENDS.get(body.get("state")))
            elif what == "agent_response" and body.get("state") == "DONE":
                self._spoke()
            elif what == "checkpoint" and body.get("state") == "DONE":
                self.add("ContextCompacted", trigger="auto")

    def _claude(self, event: dict) -> None:
        if event.get("parent_tool_use_id") is not None:
            return  # a subagent's. The call that started it is one of this turn
        kind = event.get("type")
        if not self._ours(event.get("session_id")):
            self.strange = True
            return
        if kind == "system" and event.get("subtype") == "init":
            self._bind(event.get("session_id"))
            if self.results:  # a background task has ended, and the agent goes on in the same turn
                self.closed, self.unanswered = False, True
                # Nobody has confirmed what the next result counts. So the tokens stay unknown from here on.
                self.add("UsageReported", scope="attempt", tokens={})
        elif kind == "system" and event.get("subtype") == "compact_boundary":
            about = event.get("compact_metadata")
            trigger = about.get("trigger") if isinstance(about, dict) else None
            self.add("ContextCompacted", trigger=trigger if trigger in ("auto", "manual") else "unknown")
        elif kind in ("assistant", "user"):
            said = event.get("message")
            content = said.get("content") if isinstance(said, dict) else None
            for block in filter(lambda block: isinstance(block, dict), content if isinstance(content, list) else ()):
                ident = block.get("id" if kind == "assistant" else "tool_use_id")
                handle = ("tool", ident) if isinstance(ident, str) and ident else None
                if kind == "assistant" and block.get("type") == "tool_use":
                    tool = tool_steps.claude_tool(block.get("name"), block.get("input"))
                    if handle:
                        self.names[ident] = tool
                    self._tool(tool, handle, True, None)
                elif kind == "user" and block.get("type") == "tool_result":
                    failed = block.get("is_error")
                    self._tool(self.names.get(ident, "tool") if handle else "tool", handle, False,
                               "failed" if failed is True else "completed" if failed is False else None)
                elif kind == "assistant" and block.get("type") == "text":
                    self._spoke()
        elif kind == "result":
            self.closed, self.unanswered = True, False
            self.results.append(event.get("subtype") == "success" and event.get("is_error") is not True)
            # Its cost is the session's so far, and the share of a turn that was killed may be missing there. So it isn't used.
            if len(self.results) == 1:
                self.add("UsageReported", scope="attempt", tokens=self._like_claude(event))

    def _worker(self, event: dict) -> None:
        kind, thread = event.get("type"), event.get("thread_id")
        if not self._ours(thread):
            self.strange = True
            return
        if kind == "system":
            if event.get("subtype") == "init":
                self._bind(thread)
            elif event.get("subtype") == "compact_boundary":
                self.add("ContextCompacted", trigger="manual")
        elif kind in ("assistant", "user"):
            said = event.get("message")
            content = said.get("content") if isinstance(said, dict) else None
            for block in filter(lambda block: isinstance(block, dict), content if isinstance(content, list) else ()):
                if block.get("type") == "tool_use":  # its one tool, under a digest as its ID
                    self.names[block.get("id")] = "command_execution"
                    self._tool("command_execution", ("tool", block.get("id")), True, None)
                elif block.get("type") == "tool_result":
                    self._tool("command_execution", ("tool", block.get("tool_use_id")), False, "failed" if block.get("is_error") else "completed")
                elif block.get("type") == "text":
                    self._spoke()
        elif kind == "result":
            self._settled(event)

    def _settled(self, event: dict) -> None:
        """The worker counts each turn for itself. Of a turn that failed, only the result says how its tools ended."""
        self.closed = True
        calls, results = list(self.names), event.get("tool_results")
        for position, result in enumerate(results if isinstance(results, list) else (), 1):
            at = result.get("call", position) if isinstance(result, dict) else None
            if type(at) is int and 0 < at <= len(calls) and ("tool", calls[at - 1]) in self.open:
                self._tool("command_execution", ("tool", calls[at - 1]), False, result.get("status"), result.get("exit_code"))
        self.add("UsageReported", scope="attempt", tokens=self._like_claude(event))
        usd = event.get("turn_cost_usd")
        if type(usd) in (int, float):
            told = event.get("reported_cost_source") in ("client", "provider") and usd == event.get("reported_cost_usd")
            self.add("CostReported", scope="attempt", usd=_written(usd), basis="client" if told else "estimate")

    @staticmethod
    def _like_claude(event: dict) -> dict:
        """The counts of one turn under Claude Code's names, where the input is without what was written into a cache."""
        used = event.get("usage") if isinstance(event.get("usage"), dict) else {}
        counts = {ours: used[theirs] for ours, theirs in dict(
            input="input_tokens", cache_read="cache_read_input_tokens", cache_write="cache_creation_input_tokens",
            output="output_tokens", reasoning="reasoning_output_tokens").items() if type(used.get(theirs)) is int and used[theirs] >= 0}
        if "input" in counts and "cache_write" in counts:
            counts["input"] += counts["cache_write"]
        else:
            counts.pop("input", None)
        return counts


def _written(usd: float) -> str:
    return format(round(Decimal(str(usd)), 9).normalize(), "f")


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
