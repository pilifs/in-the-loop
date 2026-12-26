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
    fields = {"seq", "kind", "subject", "ref"}
    if not valid_key(event.get("subject")) or not valid_key(event.get("ref")):
        raise ValueError("invalid observation reference")
    if kind == "retire" and event.keys() == fields:
        return
    fields.add("until")
    if not _integer(event.get("until")):
        raise ValueError("invalid observation deadline")
    if kind == "renew" and event.keys() == fields:
        return
    fields.add("status")
    if kind not in _KINDS[source] or event.get("status") not in ("known", "missing", "withheld"):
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


def _apply(source, refs, bindings, event, revision, at):
    """Change the staged tables. Return the fact that warrants a new review, if any."""
    subject, ref, kind = event["subject"], event["ref"], event["kind"]
    old = refs.get(ref)
    binding = bindings.get(subject) if source == "journal" else None
    current = binding and binding["ref"] == ref
    if kind == "retire":
        if not old or old["status"] == "withheld":
            raise ValueError("cannot retire this observation")
        del refs[ref]
        if current:
            del bindings[subject]
        return old

    until = event["until"]
    if kind == "renew":
        if not old or old["status"] != "known" or not at < old["until"] < until:
            raise ValueError("cannot renew this observation")
        refs[ref] = dict(old, until=until)
        if current and old["kind"] == "assignment":
            bindings[subject] = dict(binding, until=until)
        return None

    if until <= at:
        raise ValueError("expired observation")
    if source == "journal":
        if event["status"] != "known":
            bindings.pop(subject, None)
        elif kind == "assignment":
            owners = event["binding"]
            if current and binding["until"] > at and all(binding[k] == v for k, v in owners.items()):
                bindings[subject] = dict(binding, until=until)
                # A report sharing this reference has its own deadline.
                if old["kind"] == "assignment":
                    refs[ref] = dict(old, until=until)
                return None
            bindings[subject] = dict(owners, ref=ref, revision=revision, at=at, until=until)
    # Losing sight of a reference cannot undo its refusal, even after expiry.
    if event["status"] == "missing" and old and old["status"] == "withheld":
        return event if binding else None
    refs[ref] = dict(deepcopy(event), revision=revision, at=at)
    return event


def observe(state, batch, revision, at):
    """Apply a whole batch or none and return the effective occurrences in source order."""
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
        return []
    if after != (previous["seq"] if previous else 0):
        raise ValueError("source gap or overlap")

    # Stage only the affected source tables. Facts and bindings are replaced,
    # never edited in place, so a failed later event leaves the whole cut intact.
    current = state.get("facts", {})
    bindings = state.get("bindings", {}).copy()
    staged = {}
    changes = []
    for event in events:
        if event["kind"] == "heartbeat":
            continue
        subject = event["subject"]
        if subject not in staged:
            staged[subject] = current.get(subject, {}).get(source, {}).copy()
        changed = _apply(source, staged[subject], bindings, event, revision, at)
        if changed:
            changes.append({k: changed[k] for k in ("subject", "kind", "role") if k in changed})

    # Retiring an entry frees its place, including for a replacement in this batch.
    retained = sum(len(refs) for sources in current.values() for refs in sources.values())
    subjects = set(current)
    for subject, refs in staged.items():
        before = current.get(subject, {})
        retained += len(refs) - len(before.get(source, {}))
        if refs:
            subjects.add(subject)
        elif before.keys() == {source}:
            subjects.remove(subject)
    if retained > 2048 or len(subjects) > 128:
        raise ValueError("too many observation references or subjects")

    for subject, refs in staged.items():
        sources = state.setdefault("facts", {}).setdefault(subject, {})
        saved = sources.setdefault(source, {})
        saved.clear()
        saved.update(refs)
        if not saved:
            del sources[source]
            if not sources:
                del state["facts"][subject]
    if source == "journal" and staged:
        state["bindings"] = bindings
    state.setdefault("positions", {})[source] = position
    return changes
