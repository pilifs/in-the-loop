"""Advance the writer position and every view of that transition in one commit."""

from __future__ import annotations

import json
import math
import re
import time
from datetime import datetime

from factory.base.refs import encoded, key, OID
from factory.operational import database, source

JOB = r"[A-Za-z0-9][A-Za-z0-9._-]{0,255}"
SHA = r"[a-f0-9]{64}"
TAG = r"[a-z][a-z0-9-]{0,63}"
OBSERVE, CLEAR = "JobActionObserved", "JobActionCleared"
POSITION = "repository baseline journal line seq id digest".split()
FIELDS = {
    "repositories": "repository baseline",
    "sources": "repository name",
    "positions": " ".join(POSITION) + " applied",
    "gaps": "repository reason since until",
    "action_events": "repository seq id digest job blocker kind observation previous",
    "last_by_blocker": "repository job id next_cause observation open",
    "actions": "repository seq line job reason source observed_at observation previous open clear cleared_seq",
    "changes": "repository seq line job reason source observed_at observation kind id",
    "counts": "repository observed cleared open last",
}
FIELDS = {table: set(fields.split()) | {"type", "version"} for table, fields in FIELDS.items()}


class Moved(Exception):
    """Another transaction won. Resume from its position."""


def _when(value):
    if value is None:
        return True
    if isinstance(value, str) and re.fullmatch(r"[0-9T .:+Z-]{10,40}", value):
        try:
            datetime.fromisoformat(value)
            return True
        except ValueError:
            return False
    return type(value) in (int, float) and 0 <= value < 1e12 and math.isfinite(value)


def _match(pattern, value):
    return isinstance(value, str) and bool(re.fullmatch(pattern, value))


def _valid(field, value):
    if field == "until":
        return value is None or (isinstance(value, dict) and value.keys() == set(POSITION)
                                 and all(_valid(k, v) for k, v in value.items()))
    if field == "open":
        return type(value) in (bool, int) and value >= 0
    if field in ("seq", "observed", "cleared", "last", "cleared_seq"):
        return (value is None and field == "cleared_seq") or type(value) is int and 0 <= value < 2**63
    if field in ("since", "applied", "observed_at"):
        return _when(value) and (field == "observed_at" or type(value) in (float, int))
    if field == "source":
        return value in ("keeper", "collector", "queue", "receipt")
    if field == "kind":
        return value in (OBSERVE, CLEAR)
    if field == "name":
        return value == "writer"
    if field in ("previous", "clear") and value is None:
        return True
    pattern = {"job": JOB, "line": OID, "baseline": OID, "journal": OID,
               "repository": r"[A-Za-z0-9._-]{1,128}", "reason": TAG}.get(field, SHA)
    return _match(pattern, value)


def validate(table, doc):
    if (not isinstance(doc, dict) or doc.keys() != FIELDS[table] or doc["type"] != table
            or doc["version"] != 1 or any(not _valid(k, v) for k, v in doc.items() if k not in ("type", "version"))):
        raise database.Error("bad-document")
    if table in ("actions", "last_by_blocker") and type(doc["open"]) is not bool:
        raise database.Error("bad-document")
    if table == "actions" and (doc["open"] != (doc["clear"] is None)
                               or doc["open"] != (doc["cleared_seq"] is None)):
        raise database.Error("bad-document")
    if table == "counts" and (type(doc["open"]) is not int or doc["open"] + doc["cleared"] != doc["observed"]):
        raise database.Error("bad-counts")
    return doc


def decode(table, raw, repo):
    try:
        doc = validate(table, json.loads(raw))
    except (ValueError, RecursionError, TypeError):
        raise database.Error("bad-document") from None
    if doc["repository"] != repo:
        raise database.Error("bad-scope")
    return doc


def get(db, table, repo, suffix=""):
    assert table in FIELDS
    row = db.execute(f"SELECT doc FROM {table} WHERE key=?", (repo + ":" + suffix,)).fetchone()
    return decode(table, row[0], repo) if row else None


def put(db, table, repo, suffix="", **fields):
    doc = validate(table, dict(fields, repository=repo, type=table, version=1))
    db.execute(f"INSERT INTO {table}(key, doc) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET doc=excluded.doc",
               (repo + ":" + suffix, encoded(doc)))
    return doc


def _event(at, event):
    """Only pass digests of the opaque blocker and its links across the storage boundary."""
    token, kind = event["blocker"], event["kind"]
    job = event["aggregate"].removeprefix("job/")
    if (not isinstance(token, str) or not 0 < len(token) <= 8192 or kind not in (OBSERVE, CLEAR)
            or event["schema"] != "itl-writer-event/v1" or event["aggregate"] != "job/" + job or not _match(JOB, job)
            or event["repository"] != at["repository"] or not _match(SHA, event["cause"])
            or key([event["repository"], kind, event["aggregate"], event["cause"]]) != event["id"]
            or event["id"] != at["id"]):
        raise source.Gap("invalid-action")
    fields = {}
    if kind == OBSERVE:
        row = event["observation"]
        if (row["job"] != job or row["level"] != "action" or not _match(TAG, row["reason"])
                or not _valid("source", row["source"]) or not _when(row.get("observedAt"))):
            raise source.Gap("invalid-observation")
        fields = dict(reason=row["reason"], source=row["source"], observed_at=row.get("observedAt"))
    return dict(job=job, kind=kind, blocker=key(token), cause=event["cause"], initial=key([token, None]),
                next_cause=key([token, at["id"]]), fields=fields)


def _fold(db, at, action):
    repo, seq, event_id = at["repository"], at["seq"], at["id"]
    previous = get(db, "last_by_blocker", repo, action["blocker"])
    observed, job = action["kind"] == OBSERVE, action["job"]
    if not previous and not observed:
        raise source.Gap("orphan-clear")
    if (action["cause"] != (previous["next_cause"] if previous else action["initial"])
            or previous and (previous["job"] != job or previous["open"] == observed)):
        raise source.Gap("broken-action-chain")
    prior, number = (previous["id"] if previous else None), f"{seq:019}"
    if observed:
        observation = event_id
        fields = action["fields"]
        put(db, "actions", repo, number, seq=seq, line=at["line"], job=job, **fields, observation=observation,
            previous=prior, open=True, clear=None, cleared_seq=None)
    else:
        observation = previous["observation"]
        original = get(db, "action_events", repo, observation)
        if not original:
            raise database.Error("missing-observation")
        index = f"{original['seq']:019}"
        row = get(db, "actions", repo, index)
        if not row or row["observation"] != observation or not row["open"] or row["job"] != job:
            raise database.Error("missing-observation")
        fields = {k: row[k] for k in ("reason", "source", "observed_at")}
        put(db, "actions", repo, index, **{**row, "open": False, "clear": event_id, "cleared_seq": seq})
    put(db, "action_events", repo, event_id, seq=seq, id=event_id, digest=at["digest"], job=job,
        blocker=action["blocker"], kind=action["kind"], observation=observation, previous=prior)
    put(db, "last_by_blocker", repo, action["blocker"], job=job, id=event_id, next_cause=action["next_cause"],
        observation=observation, open=observed)
    put(db, "changes", repo, number, seq=seq, line=at["line"] if observed else row["line"], job=job, **fields, observation=observation,
        kind=action["kind"], id=event_id)
    counts = get(db, "counts", repo)
    put(db, "counts", repo, last=seq, observed=counts["observed"] + observed, cleared=counts["cleared"] + (not observed),
        open=counts["open"] + (1 if observed else -1))


def apply(db, instance, saved, at, event, started):
    """Parse the changes before taking SQLite's write lock. One admission can change many files."""
    from factory.operational import admissions, catalog

    action = prepared = None
    if isinstance(event, admissions.Delta):
        # Replaying the committed endpoint must not try to apply its before-images a second time.
        if not saved or at["seq"] > saved["seq"]:
            if get(db, "positions", at["repository"]) != saved:
                raise Moved
            prepared = catalog.prepare(db, at, event.entries)
    elif event is not None:
        try:
            action = _event(at, event)
        except (KeyError, TypeError, ValueError, AttributeError):
            raise source.Gap("invalid-action") from None
    repo = at["repository"]
    with db:
        db.execute("BEGIN IMMEDIATE")
        current = get(db, "positions", repo)
        if database.instance(db) != instance:
            raise Moved
        if action and (seen := get(db, "action_events", repo, at["id"])):
            if seen["digest"] != at["digest"] or seen["seq"] != at["seq"]:
                raise source.Gap("conflicting-event")
            if not current or current["seq"] < seen["seq"]:
                raise database.Error("inconsistent-position")
            return current
        if saved != current:
            raise Moved
        if current:
            if at["baseline"] != current["baseline"] or at["seq"] < current["seq"]:
                raise source.Gap("source-regressed")
            if at["seq"] == current["seq"]:
                if action or any(at[k] != current[k] for k in POSITION):
                    raise source.Gap("conflicting-event")
                return current
        else:
            put(db, "repositories", repo, baseline=at["baseline"])
            put(db, "sources", repo, name="writer")
            put(db, "counts", repo, observed=0, cleared=0, open=0, last=0)
        if action:
            _fold(db, at, action)
        if prepared is not None:
            catalog.apply(db, at, prepared)
        return put(db, "positions", repo, **{k: at[k] for k in POSITION[1:]}, applied=started)


def catch_up(db, root, repo, *, check=lambda: None, target=None):
    """One pin, streamed through the reducer. Revalidate from the last safe row after an interruption."""
    from factory.operational import catalog

    instance = database.instance(db)
    saved = get(db, "positions", repo)
    if saved and not catalog.counts(db, repo):
        raise database.Error("rebuild-required")
    gap = get(db, "gaps", repo)
    until = gap and gap["until"]
    started = time.time()
    try:
        # A restore ending at the last good row cannot erase an already observed bad interval.
        if until:
            source.pin(root, until)
        # Maintenance can replay into scratch at a previously verified, older pin.
        head = source.pin(root, saved) if target is None else target
        if head["repository"] != repo:
            raise source.Gap("repository-changed")
        if until and head["seq"] < until["seq"]:
            raise source.Gap("missing-endpoint")
        until = {k: head[k] for k in POSITION}
        for at, event in source.transitions(root, saved, head, canonical=True):
            check()
            if at["repository"] != repo or at["baseline"] != head["baseline"]:
                raise source.Gap("repository-changed")
            saved = apply(db, instance, saved, at, event, started)
        if not saved or any(saved[k] != head[k] for k in POSITION):
            raise source.Gap("missing-endpoint")
    except source.Gap as error:
        reason = str(error) if _match(TAG, str(error)) else "broken-source"
        with db:
            db.execute("BEGIN IMMEDIATE")
            if database.instance(db) != instance or get(db, "positions", repo) != saved:
                raise Moved from None
            gap = get(db, "gaps", repo)
            if not gap or gap["until"] != until:
                put(db, "gaps", repo, reason=reason, since=gap["since"] if gap else started, until=until)
        raise
    if get(db, "gaps", repo):
        with db:
            db.execute("BEGIN IMMEDIATE")
            if database.instance(db) != instance or get(db, "positions", repo) != saved:
                raise Moved
            db.execute("DELETE FROM gaps WHERE key=?", (repo + ":",))
    return head
