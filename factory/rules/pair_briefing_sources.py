"""Reduce invented observations to private facts. No source is opened here.

Each source owns a cursor. Its occurrences are ordered by sequence, even when two
arrivals share a clock reading and a reference. Keep one observation per subject,
source and stable reference, including unresolved gaps, refusals and expired facts.
Only the register chooses the roster and dependencies. An observation never grants
permission.
"""
from copy import deepcopy
import re

from factory.base.refs import key


_KINDS = {
    "journal": ("assignment", "report", "advice"),
    "writer": ("writer",),
    "job": ("job",),
    "watcher": ("watcher",),
    "queue": ("queue",),
    "list": ("queue",),
    "group": ("group",),
    "metric": ("metric",),
}
SOURCES = tuple(_KINDS)
_MAX = 2**53 - 1


def valid_key(value):
    return isinstance(value, str) and re.fullmatch(r"[a-z][a-z0-9-]{0,31}", value) is not None


def _integer(value, minimum=1):
    return type(value) is int and minimum <= value <= _MAX


def _check(event, source, seq):
    if not isinstance(event, dict) or not _integer(event.get("seq")) or event["seq"] != seq:
        raise ValueError("expected the next source occurrence")
    kind = event.get("kind")
    if kind == "heartbeat" and event.keys() == {"seq", "kind"}:
        return
    fields = {"seq", "kind", "subject", "status", "until", "ref"}
    if (kind not in _KINDS[source] or event.get("status") not in ("known", "missing", "withheld")
            or not valid_key(event.get("subject")) or not valid_key(event.get("ref"))
            or not _integer(event.get("until"))):
        raise ValueError("invalid source observation")
    if kind in ("report", "advice"):
        fields.add("role")
        if event.get("role") not in ("worker", "reviewer"):
            raise ValueError("unknown reporting role")
    if kind == "assignment":
        if event["subject"] == "general":
            raise ValueError("only pairs have assignments")
        if event["status"] == "known":
            fields.add("binding")
            binding = event.get("binding")
            if (not isinstance(binding, dict) or binding.keys() != {"worker", "reviewer", "round"}
                    or not valid_key(binding["worker"]) or not valid_key(binding["reviewer"])
                    or binding["worker"] == binding["reviewer"]
                    or binding["round"] is not None and not valid_key(binding["round"])):
                raise ValueError("invalid assignment")
    if event.keys() != fields:
        raise ValueError("unexpected source fields")


def observe(state, batch, revision, at):
    """Apply a whole batch or none. The caller checks the register's base revision."""
    if (not isinstance(batch, dict) or batch.keys() != {"op", "base", "source", "after", "events"}
            or batch["op"] != "observe" or batch["source"] not in SOURCES
            or not _integer(batch["base"], 0) or not _integer(batch["after"], 0)
            or not _integer(revision) or not _integer(at)
            or not isinstance(batch["events"], list) or not 1 <= len(batch["events"]) <= 128):
        raise ValueError("invalid observation batch")
    source, after, events = batch["source"], batch["after"], batch["events"]
    for seq, event in enumerate(events, after + 1):
        _check(event, source, seq)

    previous = state.get("positions", {}).get(source)
    position = {"seq": events[-1]["seq"], "digest": key([source, after, events])}
    if previous == position:
        return
    if after != (previous["seq"] if previous else 0):
        raise ValueError("source gap or overlap")
    facts = [event for event in events if event["kind"] != "heartbeat"]
    if any(event["until"] <= at for event in facts):
        raise ValueError("expired observation")
    current = state.get("facts", {})
    if len(current.keys() | {event["subject"] for event in facts}) > 128:
        raise ValueError("too many observation subjects")
    retained = sum(len(refs) for sources in current.values() for refs in sources.values())
    incoming = {(event["subject"], event["ref"]) for event in facts}
    if retained + sum(ref not in current.get(subject, {}).get(source, {}) for subject, ref in incoming) > 2048:
        raise ValueError("too many observation references")

    for event in facts:
        subject, ref = event["subject"], event["ref"]
        refs = state.setdefault("facts", {}).setdefault(subject, {}).setdefault(source, {})
        # Losing sight of a reference cannot undo its refusal, even after expiry.
        if event["status"] != "missing" or refs.get(ref, {}).get("status") != "withheld":
            refs[ref] = dict(deepcopy(event), revision=revision, at=at)
        if source == "journal":
            bindings = state.setdefault("bindings", {})
            if event["status"] != "known":
                bindings.pop(subject, None)
            elif event["kind"] == "assignment":
                bindings[subject] = dict(event["binding"], revision=revision, at=at, until=event["until"])
    state.setdefault("positions", {})[source] = position
