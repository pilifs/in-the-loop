"""Public offline session readers and comparison with a supplied itl-tools/v1 report.

The native reader supplies only handles, positions and the facts it saw. The journal's own
reader establishes which turns came from hooks. Neither timing nor array order links the two.
No client or store is consulted at import. Only discover scans a caller-supplied frozen project.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from dataclasses import asdict
import re

if __package__:
    from .itl_events import identity
    from .itl_session_types import NATIVE_GAPS, OUTCOMES, TOOLS, Observation, Snapshot, command_outcome, is_handle
    from .itl_claude import claude
    from .itl_codex import codex
    from .itl_jsonl import Reading, ReadGap, read_jsonl
    from .itl_session_sources import Root, Selection, discover
    from .itl_antigravity import Reading as AntigravityReading, antigravity
    from .itl_lineage import Thread, claude_helper_events, read_thread, reconcile
    from .itl_responses import responses
    from .itl_turns import explain, row
    from .itl_attempts import AttemptLink, compare_attempts
    from .itl_session_index import Commit, family, pin, refresh, refresh_selection
else:
    from itl_events import identity
    from itl_session_types import NATIVE_GAPS, OUTCOMES, TOOLS, Observation, Snapshot, command_outcome, is_handle
    from itl_claude import claude
    from itl_codex import codex
    from itl_jsonl import Reading, ReadGap, read_jsonl
    from itl_session_sources import Root, Selection, discover
    from itl_antigravity import Reading as AntigravityReading, antigravity
    from itl_lineage import Thread, claude_helper_events, read_thread, reconcile
    from itl_responses import responses
    from itl_turns import explain, row
    from itl_attempts import AttemptLink, compare_attempts
    from itl_session_index import Commit, family, pin, refresh, refresh_selection

__all__ = ["Observation", "Snapshot", "command_outcome", "NATIVE_GAPS", "claude", "codex",
           "Reading", "ReadGap", "read_jsonl", "compare",
           "Root", "Selection", "discover", "AntigravityReading", "antigravity",
           "Thread", "read_thread", "reconcile", "claude_helper_events", "responses",
           "identity", "row", "explain", "AttemptLink", "compare_attempts",
           "Commit", "family", "pin", "refresh", "refresh_selection"]
SCHEMA = "itl-session-tools/v1"


def _hooks(report, source, gaps):
    """Select only the hook projection. A declaration using a hook's source string cannot stand in for it."""
    if not isinstance(report.get("invocations"), list):
        raise ValueError("missing invocations")
    steps, used = set(), set()
    for step in report["invocations"]:
        failure = step.get("capture_failure") if isinstance(step, dict) else None
        if (not isinstance(step, dict) or not is_handle(step.get("id")) or type(step.get("gap")) is not bool
                or (failure is not None and not is_handle(failure)) or not isinstance(step.get("turns"), list)):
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
                if (start is None and finish is None or any(not is_handle(v) for v in (start, finish) if v is not None)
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
