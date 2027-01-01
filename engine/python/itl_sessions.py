"""Compare the named tools of one native session snapshot with a saved itl-tools/v1 report.

The native reader supplies only handles, positions and the facts it saw. The journal's own
reader establishes which turns came from hooks. Neither timing nor array order links the two.
See session-restructure.md. No calls to a client, a file or a journal.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from itertools import pairwise
import re

if __package__:
    from .itl_events import identity
else:
    from itl_events import identity

SCHEMA = "itl-session-tools/v1"
TOOLS = ("command_execution", "file_read", "file_change", "file_search", "web_search", "web_fetch",
         "agent_call", "tool_search", "background_dispatch", "mcp_tool_call", "manage_task", "tool")
OUTCOMES = ("completed", "failed", "cancelled", None)
NATIVE_GAPS = ("invalid-record", "unknown-record", "missing-id", "different-session",
               "uncertain-history", "invalid-result", "unmodeled-call")


def _handle(value):
    return isinstance(value, str) and re.fullmatch("[0-9a-f]{32}", value) is not None


def command_outcome(code: int, status: str | None) -> str:
    """A nonzero exit is compatible with explicit cancellation. It cannot establish cancellation alone."""
    if code == 0:
        return "completed"
    return "cancelled" if status == "cancelled" else "failed"


@dataclass(frozen=True)
class Observation:
    """One named tool start, result or completed effect. Positions start at one within the supplied snapshot."""
    row: int
    call: str                     # the handle used for this operation in the hook keys
    phase: str                    # an effect can be known without seeing the outer model call
    tool: str | None = None
    status: str | None = None
    exit: int | None = None
    block: int | None = None
    turn: str | None = None
    response: str | None = None

    def __post_init__(self):
        if type(self.row) is not int or self.row < 1 or (
                self.block is not None and (type(self.block) is not int or self.block < 1)):
            raise ValueError("invalid native position")
        if not _handle(self.call) or any(not _handle(v) for v in (self.turn, self.response) if v is not None):
            raise ValueError("invalid native handle")
        if self.phase not in ("start", "finish", "effect") or (
                self.tool not in TOOLS and not (self.phase == "finish" and self.tool is None)):
            raise ValueError("invalid native operation")
        if self.status not in OUTCOMES or self.phase == "start" and self.status is not None:
            raise ValueError("invalid native outcome")
        if self.exit is not None and (type(self.exit) is not int or not -(1 << 63) <= self.exit < 1 << 63
                                      or self.tool != "command_execution" or self.phase == "start"
                                      or self.status not in (None, command_outcome(self.exit, self.status))):
            raise ValueError("invalid command exit")


@dataclass(frozen=True)
class Snapshot:
    """One input, in record order. Unknown rows remain locatable without copying their contents."""
    client: str
    session: str
    rows: int
    observations: tuple[Observation, ...]
    gaps: tuple[tuple[int, str], ...]

    def __post_init__(self):
        if (not isinstance(self.client, str) or not re.fullmatch("[a-z][a-z0-9-]{0,31}", self.client)
                or not _handle(self.session) or type(self.rows) is not int or self.rows < 0
                or type(self.observations) is not tuple or type(self.gaps) is not tuple
                or any(type(item) is not Observation or item.row > self.rows for item in self.observations)
                or any((a.row, a.block or 0) > (b.row, b.block or 0) for a, b in pairwise(self.observations))
                or any(type(gap) is not tuple or len(gap) != 2 or type(gap[0]) is not int
                       or not 1 <= gap[0] <= self.rows or gap[1] not in NATIVE_GAPS for gap in self.gaps)):
            raise ValueError("invalid native tool snapshot")


def _hooks(report, source, gaps):
    """Select only the hook projection. A declaration using a hook's source string cannot stand in for it."""
    if not isinstance(report.get("invocations"), list):
        raise ValueError("missing invocations")
    steps, used = set(), set()
    for step in report["invocations"]:
        failure = step.get("capture_failure") if isinstance(step, dict) else None
        if (not isinstance(step, dict) or not _handle(step.get("id")) or type(step.get("gap")) is not bool
                or (failure is not None and not _handle(failure)) or not isinstance(step.get("turns"), list)):
            raise ValueError("invalid invocation")
        if step["id"] in steps:
            raise ValueError("repeated invocation")
        steps.add(step["id"])
        if step["gap"] or failure is not None:
            gaps.append({"invocation": step["id"], "why": "capture-gap"})
        for turn in step["turns"]:
            if (not isinstance(turn, dict) or not isinstance(turn.get("basis"), str)
                    or ("subagent" in turn and type(turn["subagent"]) is not bool)):
                raise ValueError("invalid turn")
            if turn["basis"] in ("declared", "client", "stdout"):
                continue
            if turn["basis"] != "hooks" or turn.get("source") != source or not isinstance(turn.get("tools"), list):
                raise ValueError("wrong hook source or invalid tools")
            # The supplied snapshot covers only the root. Still validate all the event identities.
            helper = turn.get("subagent", False)
            if helper:
                gaps.append(dict(invocation=step["id"], why="subagent-turn", tools=len(turn["tools"])))
            for item in turn["tools"]:
                if not isinstance(item, dict):
                    raise ValueError("invalid hook tool")
                start, finish, status = item.get("start"), item.get("finish"), item.get("status")
                if (start is None and finish is None or any(not _handle(v) for v in (start, finish) if v is not None)
                        or item.get("tool") not in TOOLS or status not in OUTCOMES or status and not finish
                        or item.get("exit") is not None):
                    raise ValueError("invalid hook tool")
                for event in (start, finish):
                    if event is not None:
                        if event in used:
                            raise ValueError("repeated hook event")
                        used.add(event)
                if not helper:
                    yield dict(invocation=step["id"], tool=item["tool"], start=start, finish=finish, status=status)


def _state(native, hooks, *, conflicted=False):
    """Absence of an outcome differs from a known failure, even with both ends on record."""
    phases = [o.phase for o in native]
    if conflicted or len(hooks) > 1 or phases not in (["start"], ["finish"], ["start", "finish"], ["effect"]):
        return "conflict"
    # The result of a named call can arrive in a later turn. Keep both positions and turn handles.
    for field in ("tool", "response"):
        if len({getattr(o, field) for o in native if getattr(o, field) is not None}) > 1:
            return "conflict"
    if not hooks:
        return "native-only"
    hook, = hooks
    if any(o.tool and o.tool != hook["tool"] for o in native):
        return "conflict"
    end = native[-1]
    outcome = end.status
    if outcome is None and end.exit is not None:
        outcome = command_outcome(end.exit, None)
    if hook["status"] and outcome and hook["status"] != outcome:
        return "conflict"
    if (not hook["start"] or not hook["finish"] or not hook["status"] or not end.status
            or phases == ["finish"]):
        return "partial"
    return "agree"


def compare(snapshot: Snapshot, report: dict | None = None) -> dict:
    """Compare supplied evidence only. Reject a mismatched session or unreadable report before returning any result."""
    if type(snapshot) is not Snapshot:
        raise ValueError("expected a native tool snapshot")
    source = "hook/" + snapshot.client
    gaps = [dict(row=row, why=why) for row, why in snapshot.gaps]
    if not snapshot.rows:
        gaps.append({"why": "empty-snapshot"})
    head = None
    if report is None:
        gaps.append({"why": "no-hook-report"})
    else:
        if (not isinstance(report, dict) or report.get("schema") != "itl-tools/v1"
                or report.get("session") != snapshot.session or not isinstance(report.get("head"), str)
                or not re.fullmatch("[0-9a-f]{64}", report["head"])):
            raise ValueError("expected a pinned tool report for this session")
        head = report["head"]

    native, hooks, conflicted = defaultdict(list), defaultdict(list), set()
    for observation in snapshot.observations:
        native[observation.call].append(observation)
    # A hook can have either end alone. When both exist both must belong to the same operation.
    owners = {identity(source, f"{call}/{end}"): (call, end) for call in native for end in ("start", "finish")}
    tools = []
    if report is not None:
        for item in _hooks(report, source, gaps):
            ends = [(end, owners.get(item[end])) for end in ("start", "finish") if item[end]]
            known = {owner[0] for _, owner in ends if owner}
            if not known:
                tools.append(dict(state="hook-only", native=[], hooks=[item]))
                continue
            if len(known) > 1 or any(not owner or owner[1] != end for end, owner in ends):
                gaps.append(dict(invocation=item["invocation"], why="inconsistent-hook-ends"))
                conflicted.update(known)
            if len(known) == 1:
                call, = known
                hooks[call].append(item)
            else:
                tools.append(dict(state="conflict", native=[], hooks=[item]))
    for call, seen in native.items():
        tools.append(dict(state=_state(seen, hooks[call], conflicted=call in conflicted),
                          native=[asdict(o) for o in seen], hooks=hooks[call]))
    return dict(schema=SCHEMA, session=snapshot.session, client=snapshot.client, rows=snapshot.rows, head=head,
                tools=tools, counts=dict(Counter(tool["state"] for tool in tools)), gaps=gaps)
