"""Closed operational facts. Nothing from a private leg can name a public stream."""

import json

from . import wire


def minute(ts):
    return wire.format_protocol_ts(ts)[:16] + ":00Z"


def summary(phase, ts):
    # Use the phase assigned by the controller. Never classify commands or prose.
    if phase in ("generate", "setup", "preparing"):
        label, tool = "preparing", "build"
    elif phase in ("land", "review", "checking"):
        label, tool = "checking", "mixed"
    else:
        label, tool = "running", "proof"
    return {"v": 1, "asOf": minute(ts), "phase": label, "tool": tool}


def packet(event):
    fact = summary(event.get("phase") or event.get("step"), wire.utc_now_ms())
    return wire.ndjson_bytes([{"mirror": "itl-viewer-mirror/1", "activity": fact}])


def state(ts, phases):
    at = minute(ts)
    data = dict(asOf=at, hold=None, turn=dict(family=None, since=None), running=[],
                queued=0, queuedFamilies=0, lastLanding=dict(at=None, run=None, n=0), recentJobs=[])
    if phases:
        labels = {summary(p, ts)["phase"] for p in phases}
        phase = next(p for p in ("running", "checking", "preparing") if p in labels)
        data["activity"] = summary(phase, ts)
        if len(labels) > 1:
            data["activity"]["tool"] = "mixed"
    return data


def fresh_phases(events, now, max_age):
    # Reject old unprotected fallback records and unknown packet shapes on replay.
    for event in events:
        if not isinstance(event, dict) or event.get("mirror") != "itl-viewer-mirror/1":
            continue
        fact = event.get("activity")
        if not isinstance(fact, dict) or not wire.is_iso_datetime(fact.get("asOf")):
            continue
        if fact != summary(fact.get("phase"), fact["asOf"]):
            continue
        age = (wire.parse_iso_datetime(now) - wire.parse_iso_datetime(fact["asOf"])).total_seconds()
        if 0 <= age < min(120, max_age or 120):
            yield fact["phase"]


def verify(batch):
    """An unsigned heartbeat is allowed only if *every byte* is reproducible from public facts."""
    if len(batch.segments) != 1:
        raise wire.OutboxConflictError("protected live lane requires a single heartbeat")
    try:
        row = json.loads(batch.segments[0].content)
        data = row["data"]
        fact = data.get("activity")
        at = wire.format_protocol_ts(minute(batch.source_at))
        expected = state(at, [fact["phase"]] if fact else [])
        if fact and fact["tool"] == "mixed":
            expected["activity"]["tool"] = "mixed"
        clean = wire.prepare_batch(
            epoch=batch.epoch, lane="live", kind="live", source=dict(sha=None, at=at),
            coverage=None, previous=None, start_seq=batch.seq_from,
            items=[wire.BatchItem(type="live-state", key="live", at=at, data=expected)])
    except (ValueError, AttributeError, KeyError, TypeError) as exc:
        raise wire.OutboxConflictError("malformed protected heartbeat") from exc
    if clean.manifest_bytes != batch.manifest_bytes or clean.segments != batch.segments:
        raise wire.OutboxConflictError("protected live lane refused non-operational data")
