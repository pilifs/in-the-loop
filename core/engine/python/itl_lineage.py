"""Read explicitly related, caller-approved JSONL streams. No discovery or live lookups."""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from functools import partial
from hashlib import sha256

if __package__:
    from . import itl_claude, itl_codex, itl_jsonl
    from .itl_events import identity
    from .itl_session_types import Snapshot, Observation, native_handle, session_handle
else:
    import itl_claude
    import itl_codex
    import itl_jsonl
    from itl_events import identity
    from itl_session_types import Snapshot, Observation, native_handle, session_handle


@dataclass(frozen=True)
class Thread:
    """Replace this private projection on refresh. Positions remain in the original stream."""
    thread: str
    stream: str
    kind: str
    parent: str | None
    copied: int
    parent_cut: str | None
    _reading: itl_jsonl.Reading = field(repr=False)

    @property
    def cut(self):
        r = self._reading
        return native_handle("thread-cut", self.thread, r.stream, str(r.generation), r.policy, r.sha256, r.decoder)

    @property
    def snapshot(self) -> Snapshot:
        snapshot = self._reading.snapshot
        # A later marker can disqualify earlier actions. Preserve the decoder's
        # own state separately so that pending start hints still resolve in order.
        if any(reason in ("uncertain-history", "different-session") for _, reason in snapshot.gaps):
            return replace(snapshot, observations=())
        return snapshot

    @property
    def actions(self) -> dict[str, tuple[Observation, ...]]:
        """Group both ends of a named action. Keep contradictions, never pick a winner."""
        groups = {}
        for observation in self.snapshot.observations:
            groups.setdefault(observation.call, []).append(observation)
        return {key: tuple(rows) for key, rows in groups.items()}


def read_thread(client: str, session_id: str, data: bytes, *, stream: str, generation: int,
                policy: str, kind="root", parent: Thread | None = None, agent_id=None,
                previous: Thread | None = None) -> Thread:
    """Read a root, an isolated helper, or a fork with an exact pinned root prefix.

    A fork copies every complete byte through the supplied root cut, then names
    its parent in the first new record. Never infer a cutoff from a call ID.
    """
    if client not in ("claude", "codex") or kind not in ("root", "helper", "fork"):
        raise ValueError("unsupported thread reader")
    if (kind == "root") != (parent is None) or (client == "claude" and kind == "helper") != (agent_id is not None):
        raise ValueError("expected explicit thread evidence")
    if type(data) is not bytes:
        raise ValueError("expected immutable bytes")
    session = session_handle(client, session_id)
    thread = session
    owner = None
    physical = native_handle("stream", session, stream)
    copied = 0
    binding = None
    if parent is not None:
        if type(parent) is not Thread or parent.kind != "root":
            raise itl_jsonl.ReadGap("unknown-parent")
        source = parent._reading
        owner = parent.thread
        # Scope all physical streams to the root. The JSONL cursor instead
        # scopes its stream to the session, which can change across a fork.
        physical = native_handle("stream", owner, stream)
        if (source.snapshot.client != client or source.policy != native_handle("policy", policy)
                or not source.offset or source.pending_bytes or parent.stream == physical
                or any(why in ("different-session", "uncertain-history") for _, why in source.snapshot.gaps)):
            raise itl_jsonl.ReadGap("uncertain-parent")
        if agent_id is not None:
            thread = native_handle("agent", session, agent_id)
            if not thread or session != owner:
                raise itl_jsonl.ReadGap("uncertain-helper")
        elif session == owner:
            raise itl_jsonl.ReadGap("same-thread")
        if kind == "fork":
            if len(data) < source.offset or sha256(memoryview(data)[:source.offset]).hexdigest() != source.sha256:
                raise itl_jsonl.ReadGap("unverified-copy")
            copied = source.snapshot.rows
        binding = parent.cut

    prior = None
    if previous is not None:
        if type(previous) is not Thread or (previous.thread, previous.kind, previous.parent) != (thread, kind, owner):
            raise itl_jsonl.ReadGap("different-lineage")
        prior = previous._reading
    if client == "claude":
        reader = itl_claude
        decode = partial(reader.decode, copied=copied, parent=owner if kind == "fork" else None,
                         agent=thread if agent_id is not None else None)
    else:
        reader = itl_codex
        decode = partial(reader.decode, copied=copied, parent=owner, helper=kind == "helper")
    version = f"thread/v2/{reader.VERSION}/{kind}/{binding}"
    reading = itl_jsonl._read(client, session_id, data, stream, generation, policy, prior, version, decode)
    if kind == "fork" and reading.snapshot.rows == copied:
        raise itl_jsonl.ReadGap("missing-fork-marker")
    return Thread(thread, physical, kind, owner, copied, binding, reading)


def reconcile(root: Thread, *children: Thread) -> dict:
    """One current cut per thread. Retrying the same cut adds no actions or gaps."""
    if type(root) is not Thread or root.kind != "root":
        raise itl_jsonl.ReadGap("expected-root")
    cuts, actions, gaps, streams = {}, {}, [], set()
    for item in (root, *children):
        if type(item) is not Thread:
            raise itl_jsonl.ReadGap("expected-thread")
        if item.kind == "root":
            if item.cut != root.cut:
                raise itl_jsonl.ReadGap("conflicting-root")
        elif item.parent != root.thread or item.parent_cut != root.cut:
            raise itl_jsonl.ReadGap("different-parent")
        if item.thread in cuts:
            if item.cut != cuts[item.thread]:
                raise itl_jsonl.ReadGap("conflicting-thread")
            continue
        if item.stream in streams:
            raise itl_jsonl.ReadGap("conflicting-stream")
        streams.add(item.stream)
        cuts[item.thread] = item.cut
        gaps.extend((item.thread, row, why) for row, why in item.snapshot.gaps)
        for call, observations in item.actions.items():
            actions[item.thread, call] = observations
            phases = tuple(o.phase for o in observations)
            if phases not in (("start",), ("start", "finish"), ("effect",)):
                gaps.append((item.thread, observations[0].row, "ambiguous-call"))
    return dict(cuts=cuts, actions=actions, gaps=tuple(gaps))


def claude_helper_events(thread: Thread, report: dict, events) -> dict[str, str]:
    """Check both tool events at the supplied report's exact head before using its agent binding."""
    if type(thread) is not Thread or thread.kind != "helper" or thread.snapshot.client != "claude":
        raise ValueError("expected a Claude helper")
    if __package__:
        from .itl_sessions import compare
    else:
        from itl_sessions import compare
    if not isinstance(report, dict):
        raise ValueError("expected a pinned report")
    compared = compare(thread.snapshot, report)
    pairs = {}
    for item in compared["tools"]:
        if item["state"] not in ("partial", "agree") or not item["hooks"]:
            continue
        hook, = item["hooks"]
        if hook["start"] and hook["finish"]:
            pairs[item["native"][0]["call"]] = (hook["start"], hook["finish"])
    ids = [event for pair in pairs.values() for event in pair]
    rows = {}
    for start in range(0, len(ids), 4096):
        rows.update(events.lookup(ids[start:start + 4096], at=compared["head"]))

    def matches(call, end, event):
        row = rows.get(event)
        key = f"{call}/{end}"
        return (isinstance(row, dict) and row.get("id") == event == identity("hook/claude", key)
                and row.get("source") == "hook/claude" and row.get("key") == key
                and row.get("kind") == ("ToolStarted" if end == "start" else "ToolFinished")
                and isinstance(row.get("data"), dict) and row["data"].get("agent") == thread.thread)

    return {call: "confirmed" if call in pairs and all(matches(call, end, event)
            for end, event in zip(("start", "finish"), pairs[call])) else "unknown" for call in thread.actions}
