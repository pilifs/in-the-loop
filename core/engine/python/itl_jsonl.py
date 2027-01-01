"""Bounded, in-memory catch-up from a caller-authorized immutable JSONL snapshot.

Check the complete prefix on every read. Decode only new complete records. No file discovery,
journal, stored cursor or effect. A Reading is private, trusted state in the caller's process.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from hashlib import sha256
import json
import math

if __package__:
    from . import itl_claude, itl_codex
    from .itl_session_types import Snapshot, native_handle, session_handle
else:
    import itl_claude
    import itl_codex
    from itl_session_types import Snapshot, native_handle, session_handle

_READERS = {"claude": itl_claude, "codex": itl_codex}
_MAX_BYTES = 64 * 1024 * 1024
_MAX_ROWS = 100_000
_MAX_RECORD = 4 * 1024 * 1024


class ReadGap(ValueError):
    """Cannot extend this boundary. Keep the earlier reading separate from the new input."""


@dataclass(frozen=True)
class Reading:
    """Progress through the last LF, including malformed lines. No bytes from the partial tail."""
    snapshot: Snapshot
    stream: str
    generation: int
    policy: str
    decoder: str
    offset: int
    sha256: str
    pending_bytes: int
    _hints: tuple[tuple[int, str | None], ...] = field(repr=False)


def _object(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate field")
    return obj


def _invalid(value):
    raise ValueError("non-finite number")


def _float(text):
    value = float(text)
    if not math.isfinite(value):
        raise ValueError("non-finite number")
    return value


def _rows(data, start, end):
    while start < end:
        stop = data.index(b"\n", start, end)
        if stop - start > _MAX_RECORD:
            raise ReadGap("record-too-large")
        try:
            row = json.loads(data[start:stop].decode("utf-8"), object_pairs_hook=_object,
                             parse_constant=_invalid, parse_float=_float)
        except (ValueError, RecursionError):
            # Keep the physical line in the count. Never relay a decoder's exception or input text.
            row = None
        yield row
        start = stop + 1


def read_jsonl(client: str, session_id: str, data: bytes, *, stream: str, generation: int,
               policy: str, previous: Reading | None = None) -> Reading:
    """Read one approved root stream. Pass the full bytes again, including the old complete prefix.

    The host chooses a distinct stream per repository, workspace and source, tracks rotation
    and rechecks access. The policy identifier and stream are hashed before leaving this call.
    Always replace the prior projection as a whole, since later rows can invalidate earlier facts.
    """
    if type(client) is not str or client not in _READERS:
        raise ValueError("unsupported session reader")
    reader = _READERS[client]
    return _read(client, session_id, data, stream, generation, policy, previous, reader.VERSION, reader.decode)


def _read(client, session_id, data, stream, generation, policy, previous, version, decode):
    """A decoder can share the framing and resume checks without sharing its cursor."""
    if type(data) is not bytes or type(generation) is not int or generation < 0:
        raise ValueError("expected immutable bytes and a nonnegative generation")
    session = session_handle(client, session_id)
    source = native_handle("stream", session, stream)
    rules = native_handle("policy", policy)
    if not source or not rules:
        raise ValueError("expected a stream and policy")
    if len(data) > _MAX_BYTES:
        raise ReadGap("source-too-large")

    start, digest = 0, sha256()
    if previous is not None:
        if type(previous) is not Reading or type(previous.snapshot) is not Snapshot:
            raise ValueError("expected an earlier reading")
        if (previous.stream != source or previous.snapshot.client != client
                or previous.snapshot.session != session):
            raise ReadGap("different-source")
        if type(previous.generation) is not int or previous.generation != generation:
            raise ReadGap("different-generation")
        if previous.policy != rules:
            raise ReadGap("different-policy")
        if previous.decoder != version:
            raise ReadGap("different-decoder")
        start = previous.offset
        if type(start) is not int or start < 0:
            raise ReadGap("invalid-position")
        if start > len(data):
            raise ReadGap("truncated-prefix")
        digest.update(memoryview(data)[:start])
        if digest.hexdigest() != previous.sha256:
            raise ReadGap("changed-prefix")
        if (start and data[start - 1:start] != b"\n") or data.count(b"\n", 0, start) != previous.snapshot.rows:
            raise ReadGap("invalid-position")

    end = data.rfind(b"\n") + 1
    if len(data) - end > _MAX_RECORD:
        raise ReadGap("record-too-large")
    if (previous.snapshot.rows if previous else 0) + data.count(b"\n", start, end) > _MAX_ROWS:
        raise ReadGap("too-many-rows")
    if previous is not None and start == end:
        return replace(previous, pending_bytes=len(data) - end)
    digest.update(memoryview(data)[start:end])
    snapshot, hints = decode(session_id, _rows(data, start, end), previous)
    return Reading(snapshot, source, generation, rules, version, end, digest.hexdigest(), len(data) - end, hints)
