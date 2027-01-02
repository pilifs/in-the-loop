"""Compare approved launcher events and native cuts offline. No discovery, writing or dispatch."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from hashlib import sha256
import re

if __package__:
    from . import itl_jsonl, itl_turns
    from .itl_lineage import Thread, reconcile
    from .itl_session_types import Snapshot, is_handle, native_handle, session_handle
    from .itl_sessions import compare
else:
    import itl_jsonl
    import itl_turns
    from itl_lineage import Thread, reconcile
    from itl_session_types import Snapshot, is_handle, native_handle, session_handle
    from itl_sessions import compare


@dataclass(frozen=True, order=True)
class AttemptLink:
    """An explicit claim from the launcher owner. The attempt is the reservation event ID."""
    attempt: str
    thread: str
    stream: str
    cut: str

    def __post_init__(self):
        if not all(is_handle(key) for key in (self.attempt, self.thread, self.stream, self.cut)):
            raise ValueError("expected scoped handles")


def _launches(data):
    if type(data) is not bytes:
        raise ValueError("expected immutable launcher bytes")
    if len(data) > itl_jsonl._MAX_BYTES or data.count(b"\n") > itl_jsonl._MAX_ROWS:
        raise itl_jsonl.ReadGap("launcher-too-large")
    end = data.rfind(b"\n") + 1
    if len(data) - end > itl_jsonl._MAX_RECORD:
        raise itl_jsonl.ReadGap("record-too-large")
    gaps = [] if end == len(data) else [dict(why="unfinished-launcher-row")]
    rows = []
    for n, event in enumerate(itl_jsonl._rows(data, 0, end), 1):
        if not isinstance(event, dict) or not isinstance(event.get("source"), str):
            gaps.append(dict(row=n, why="unreadable-launcher-row"))
        elif event["source"].startswith(itl_turns.SOURCE):
            rows.append(event)
        else:
            gaps.append(dict(row=n, why="unknown-launcher-source"))
    report = itl_turns.explain(rows)
    gaps.extend(dict(why="launcher-gap") for _ in report["gaps"])
    return report["attempts"], gaps


def _family(threads):
    current, children = {}, defaultdict(list)
    for item in threads:
        if type(item) is not Thread:
            raise ValueError("expected a thread reading")
        prior = current.setdefault(item.thread, item)
        if item != prior:
            raise itl_jsonl.ReadGap("conflicting-thread")
        if item.parent is not None:
            children[item.parent].append(item)
    for parent, group in children.items():
        if parent not in current:
            raise itl_jsonl.ReadGap("missing-parent")
        reconcile(current[parent], *group)
    return current


def _link(attempt, claims, current):
    if not claims:
        return "unknown", None
    if len(claims) != 1:
        return "conflict", None
    claim, = claims
    item = current.get(claim.thread)
    if not item or item.stream != claim.stream or item.cut != claim.cut:
        return "unavailable", None
    if (attempt["partial"] or not attempt["launched"] or not item.snapshot.rows
            or any(why in ("uncertain-history", "different-session") for _, why in item.snapshot.gaps)):
        return "unavailable", None
    client = attempt["client"]
    conversation = attempt["conversation"]
    if (client != item.snapshot.client or
            conversation and session_handle(client, conversation) != item.snapshot.session):
        return "conflict", None
    return "bound", item


def compare_attempts(data: bytes, threads, *, bindings=(), reports=()) -> dict:
    """Read one supplied launcher cut. Only the caller can establish a binding.

    Hook reports compare at the session level. A whole session can span
    several attempts. Never assign its tools to an attempt by proximity.
    """
    current = _family(threads)
    launches, gaps = _launches(data)
    claims = defaultdict(set)
    for link in bindings:
        if type(link) is not AttemptLink:
            raise ValueError("expected an explicit attempt binding")
        claims[link.attempt].add(link)
    attempts, unmatched, comparisons = [], [], []
    for attempt in launches:
        source = itl_turns.SOURCE + attempt["client"]
        ident = itl_turns.identity(source, attempt["attempt"] + "/0")
        state, thread = _link(attempt, claims.pop(ident, ()), current)
        if not thread:
            unmatched.append(dict(kind="attempt", id=ident, why=state))
        if not attempt["launched"] and attempt["outcome"] != "not-started":
            gaps.append(dict(attempt=ident, why="unobserved-launch"))
        if attempt["end"] != "confirmed":
            gaps.append(dict(attempt=ident, why="unconfirmed-end"))
        for tool in attempt["tools"] or ():
            if not tool["started"] or tool["outcome"] is None:
                unmatched.append(dict(kind="launcher-tool", attempt=ident,
                                      call=native_handle("attempt-call", ident, tool["call"]),
                                      started=tool["started"], outcome=tool["outcome"]))
        attempts.append(dict(id=ident, state=state, thread=thread and thread.thread,
                             stream=thread and thread.stream, cut=thread and thread.cut,
                             launched=attempt["launched"], end=attempt["end"], outcome=attempt["outcome"],
                             partial=attempt["partial"], compactions=attempt["compactions"],
                             cancel_requested=attempt["cancelRequested"]))
    for ident in sorted(claims):
        unmatched.append(dict(kind="binding", id=ident, why="missing-attempt"))

    # S1 can compare a report only with a root conversation. Claude helpers
    # share the session and require separate, pinned agent evidence.
    roots = {t.snapshot.session: t for t in current.values() if t.kind == "root"}
    seen = set()
    for report in reports:
        session = report.get("session") if type(report) is dict else None
        if (not is_handle(session) or session in seen or report.get("schema") != "itl-tools/v1"
                or not isinstance(report.get("head"), str) or not re.fullmatch("[0-9a-f]{64}", report["head"])
                or not isinstance(report.get("invocations"), list)):
            raise ValueError("expected one pinned report per session")
        seen.add(session)
        root = roots.get(session)
        if root is None:
            # Never infer a local owner for a report without a supplied root.
            # Validate its own hook identities and preserve the unmatched ends.
            sources = [turn.get("source") for step in report["invocations"] if isinstance(step, dict)
                       for turn in (step["turns"] if isinstance(step.get("turns"), list) else ())
                       if isinstance(turn, dict) and turn.get("basis") == "hooks"]
            source = sources[0] if sources else "hook/unknown"
            if source not in ("hook/claude", "hook/codex", "hook/agy", "hook/unknown"):
                raise ValueError("unsupported hook source")
            summary = compare(Snapshot(source[5:], session, 0, (), ()), report)
            unmatched.append(dict(kind="report", id=session, why="missing-root"))
        else:
            summary = compare(root.snapshot, report)
            comparisons.append(dict(thread=root.thread, stream=root.stream, cut=root.cut,
                                    head=summary["head"], counts=summary["counts"]))
        gaps.extend(dict(thread=session, why=g["why"]) for g in summary["gaps"]
                    if root or g["why"] != "empty-snapshot")
        for tool in summary["tools"]:
            if tool["state"] in ("native-only", "conflict") and tool["native"]:
                unmatched.append(dict(kind="native", thread=session, head=summary["head"],
                                      call=tool["native"][0]["call"], state=tool["state"]))
            for hook in tool["hooks"]:
                if tool["state"] in ("hook-only", "conflict") or not hook["start"] or not hook["finish"]:
                    unmatched.append(dict(kind="hook", thread=session, head=summary["head"],
                                          start=hook["start"], finish=hook["finish"], state=tool["state"]))
    return dict(version="attempts/v1", launcher=sha256(data).hexdigest(), attempts=attempts,
                comparisons=comparisons, unmatched=unmatched, gaps=gaps)
