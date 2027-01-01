"""Read one invented Antigravity root from a frozen SQLite image and its JSONL companion.

Only the database supplies operations. The companion checks coverage, never fills a hole or
decides which call completed. See antigravity.md for the synthetic schema and trust boundary.
"""
from __future__ import annotations

from collections import defaultdict
from contextlib import closing
from dataclasses import dataclass
from hashlib import sha256
import sqlite3

if __package__:
    from . import itl_jsonl as jsonl
    from .itl_session_types import Observation, Snapshot, native_handle, session_handle
else:
    import itl_jsonl as jsonl
    from itl_session_types import Observation, Snapshot, native_handle, session_handle


VERSION = "agy-snapshot/v1"
_TOOLS = {"run_command": "command_execution", "read_file": "file_read", "write_file": "file_change"}


@dataclass(frozen=True)
class Position:
    """Database key at a one-based Snapshot row, with the corroborating physical line if unique."""
    step: int
    line: int | None


@dataclass(frozen=True)
class Gap:
    why: str
    step: int | None = None
    line: int | None = None


@dataclass(frozen=True)
class Companion:
    rows: int
    offset: int
    sha256: str
    pending_bytes: int
    gaps: tuple[Gap, ...]


@dataclass(frozen=True)
class Reading:
    snapshot: Snapshot
    positions: tuple[Position, ...]
    database_sha256: str
    companion: Companion
    stream: str
    generation: int
    policy: str
    decoder: str = VERSION


def _steps(image):
    """A single ordered query on a private, immutable copy of the supplied database."""
    # sqlite3 can report MemoryError for a zero-byte deserialize request.
    if not image or not hasattr(sqlite3.Connection, "deserialize"):
        raise jsonl.ReadGap("unavailable-database")
    try:
        with closing(sqlite3.connect(":memory:")) as db:
            db.deserialize(image)
            db.execute("PRAGMA query_only = ON")
            last = -1
            for step, body in db.execute("SELECT step_index, body FROM steps ORDER BY step_index"):
                if type(step) is not int or step <= last:
                    raise jsonl.ReadGap("invalid-database-position")
                last = step
                # Each body is one UTF-8 JSON record. Use the same strict decoder as the companion.
                if not isinstance(body, str) or "\n" in body:
                    yield step, None
                    continue
                data = body.encode() + b"\n"
                yield step, next(jsonl._rows(data, 0, len(data)))
    except sqlite3.Error:
        raise jsonl.ReadGap("unavailable-database") from None


def _fact(record, session_id, session, row):
    """Normalize only the facts in this fixture's vocabulary. Never carry through arbitrary text."""
    if not isinstance(record, dict):
        return None, "invalid-record"
    if record.get("conversation_id") != session_id:
        return None, "different-session"
    if record.get("parent_id") is not None or record.get("root_conversation_id", session_id) != session_id:
        return None, "uncertain-history"
    kind = record.get("kind")
    if kind == "checkpoint":
        if any(record.get(k) is not None for k in ("tool_call_id", "name", "status", "exit_code")):
            return None, "invalid-record"
        return None, None
    if kind not in ("call", "result"):
        return None, "unknown-record"
    call = native_handle("call", session, record.get("tool_call_id"))
    if not call:
        return None, "missing-id"
    name = record.get("name")
    if not isinstance(name, str) or name not in _TOOLS:
        return None, "unmodeled-call"
    phase = "start" if kind == "call" else "finish"
    try:
        return Observation(row, call, phase, _TOOLS[name], record.get("status"), record.get("exit_code")), None
    except ValueError:
        return None, "invalid-result"


def _snapshot(database, session_id, session):
    facts, gaps, calls = {}, [], defaultdict(list)
    for row, (step, record) in enumerate(_steps(database), 1):
        if row > jsonl._MAX_ROWS:
            raise jsonl.ReadGap("too-many-rows")
        observation, why = _fact(record, session_id, session, row)
        if isinstance(record, dict) and "step_index" in record and (
                type(record["step_index"]) is not int or record["step_index"] != step):
            observation, why = None, "invalid-record"
        facts[step] = row, observation, why
        if why:
            gaps.append((row, why))
        elif observation:
            calls[observation.call].append(observation)

    # A repeated ID is ambiguous even when adjacent rows look like plausible pairs.
    observations = []
    for group in calls.values():
        if [o.phase for o in group] != ["start", "finish"] or group[0].tool != group[-1].tool:
            gaps.extend((o.row, "uncertain-history") for o in group)
            if len(group) != 1:
                continue
        observations.extend(group)
    observations.sort(key=lambda o: o.row)
    return Snapshot("agy", session, len(facts), tuple(observations), tuple(sorted(gaps))), facts


def _companion(data, session_id, session, facts):
    end = data.rfind(b"\n") + 1
    if len(data) - end > jsonl._MAX_RECORD:
        raise jsonl.ReadGap("record-too-large")
    count = data.count(b"\n")
    if count > jsonl._MAX_ROWS:
        raise jsonl.ReadGap("too-many-rows")
    gaps, seen, matches = [], set(), {}
    for line, record in enumerate(jsonl._rows(data, 0, end), 1):
        step = record.get("step_index") if isinstance(record, dict) else None
        if type(step) is not int or not 0 <= step < 1 << 63:
            gaps.append(Gap("invalid-record", line=line))
            continue
        if step in seen:
            matches.pop(step, None)
            gaps.append(Gap("duplicate-step", step, line))
            continue
        seen.add(step)
        if step not in facts:
            gaps.append(Gap("extra-step", step, line))
            continue
        row, expected, error = facts[step]
        actual, why = _fact(record, session_id, session, row)
        if why or error or actual != expected:
            gaps.append(Gap(why or "step-conflict", step, line))
        else:
            matches[step] = line
    gaps.extend(Gap("missing-step", step) for step in facts if step not in seen)
    if end < len(data):
        gaps.append(Gap("incomplete-line", line=count + 1))
    positions = tuple(Position(step, matches.get(step)) for step in facts)
    prefix = sha256(memoryview(data)[:end]).hexdigest()
    return positions, Companion(count, end, prefix, len(data) - end, tuple(gaps))


def antigravity(session_id: str, database: bytes, companion: bytes, *, stream: str,
                generation: int, policy: str) -> Reading:
    """Read both supplied snapshots afresh. The host pins one allowed source pair and generation."""
    if type(database) is not bytes or type(companion) is not bytes or type(generation) is not int or generation < 0:
        raise ValueError("expected immutable bytes and a nonnegative generation")
    if max(len(database), len(companion)) > jsonl._MAX_BYTES:
        raise jsonl.ReadGap("source-too-large")
    session = session_handle("agy", session_id)
    source, rules = native_handle("stream", session, stream), native_handle("policy", policy)
    if not source or not rules:
        raise ValueError("expected a stream and policy")
    snapshot, facts = _snapshot(database, session_id, session)
    positions, coverage = _companion(companion, session_id, session, facts)
    return Reading(snapshot, positions, sha256(database).hexdigest(), coverage, source, generation, rules)
