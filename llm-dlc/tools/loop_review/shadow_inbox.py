"""Durable local inbox rehearsal. The destination row itself is the effect.

Never use a review digest or a numbered alias to identify a logical action.
Only the caller can bind that alias to a stable occurrence and version.
No provider, network, live inbox or publication adapter is involved.
"""
from collections import Counter
from contextlib import contextmanager
from dataclasses import dataclass
from functools import cached_property
import json
import os
from pathlib import Path
import sqlite3

from . import digest, encode, outbox

ACTION = "itl-shadow-inbox-flag/v1"


def _name(value):
    if not isinstance(value, str) or not value:
        raise ValueError("expected a nonempty destination or occurrence")
    return value


def _key(destination, occurrence, version):
    if type(version) is not int or not 1 <= version < 2**63:
        raise ValueError("expected a positive action version")
    return digest(encode([ACTION, _name(destination), _name(occurrence), version]))


@dataclass(frozen=True)
class Action:
    destination: str
    occurrence: str
    version: int
    before: bool
    flagged: bool
    notification: str

    @cached_property
    def key(self):
        return _key(self.destination, self.occurrence, self.version)

    def request(self):
        from .bundle import unhex
        unhex(self.notification)
        if type(self.before) is not bool or type(self.flagged) is not bool:
            raise ValueError("expected Boolean delivery flags")
        return dict(effect=self.key, operation=ACTION, destination=self.destination, occurrence=self.occurrence,
                    version=self.version, notification=self.notification, before=self.before, flagged=self.flagged)


@dataclass(frozen=True)
class Review:
    """One local experiment. Bindings and audit coordinates are private."""
    destination: str
    original: str
    batch: int
    rows: tuple[tuple[str, str, Action], ...]
    excluded: int

    @cached_property
    def pin(self):
        return digest(encode([ACTION, self.original, self.batch, self.excluded,
                              [[job, audit, action.request()] for job, audit, action in self.rows]]))

    def plan(self):
        return dict(reviewSha256=self.pin, batch=self.batch, requests=[a.request() for _, _, a in self.rows])


def bind(report, destination, occurrences, *, batch=16):
    """For a controlled fixture, supply job -> (logical occurrence, version, notification digest).

    Each alias is local to its review. Real projections should use opened()
    to recover the attempt identity from checked source evidence.
    """
    selected = outbox.plan(report, batch)
    rows, seen = [], set()
    jobs = [entry["job"] for entry in selected["requests"]]
    if len(set(jobs)) != len(jobs):
        raise ValueError("ambiguous job alias")
    for entry in selected["requests"]:
        job = entry["job"]
        if job not in occurrences:
            raise ValueError("missing occurrence binding")
        occurrence, version, notice = occurrences[job]
        action = Action(destination, occurrence, version, entry["before"], entry["flagged"], notice)
        action.request()
        if occurrence in seen:
            raise ValueError("repeated occurrence")
        seen.add(occurrence)
        rows.append((job, entry["effect"], action))
    if len(occurrences) != len(rows):
        raise ValueError("unmatched occurrence binding")
    return Review(destination, selected["reviewSha256"], batch, tuple(rows), len(report["rows"]) - len(rows))


def opened(package, openings, *, publisher, destination, versions=None, batch=16, proposal=None):
    """Identify the original job attempt even after renumbering and resealing."""
    from . import bundle, files

    if publisher is None:
        raise ValueError("pin the publisher independently")
    report, evidence = bundle.inspect(package, openings, publisher=publisher)
    if proposal is not None:
        report = files.reproduce(proposal, package["history"], report["historySha256"])
    versions = dict(versions or {})
    identities = {}
    for row in outbox.plan(report, batch)["requests"]:
        job = row["job"]
        record = evidence["opened"].get(job)
        if not record or not record["notification"]:
            raise ValueError(f"open the source attempt and notification for {job}")
        fact = record["fact"]
        occurrence = digest(encode(["factory-attempt/v1", _name(fact["id"]), _name(fact.get("attempt"))]))
        identities[job] = (occurrence, versions.pop(occurrence, 1), record["notification"]["notificationSha256"])
    if versions:
        raise ValueError("version for an unknown occurrence")
    return bind(report, destination, identities, batch=batch)


class Inbox:
    """Trusted local SQLite file. Each transaction checks the destination's fence.

    Journal issue, immutable row and journal acknowledgement commit separately.
    A read uses the same journal and destination snapshot throughout.
    """

    def __init__(self, path):
        self.path = Path(path).absolute()

    @classmethod
    def create(cls, path):
        store = cls(path)
        os.close(os.open(store.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
        with store._transaction(write=True) as db:
            db.execute("CREATE TABLE owner (id INTEGER PRIMARY KEY CHECK(id=1), generation INTEGER, pin TEXT)")
            db.execute("INSERT INTO owner VALUES(1, 0, NULL)")
            db.execute("CREATE TABLE events (pin TEXT, position INTEGER, raw BLOB, PRIMARY KEY(pin, position))")
            db.execute("CREATE TABLE tips (pin TEXT PRIMARY KEY, position INTEGER, head TEXT)")
            db.execute("""CREATE TABLE intents (effect TEXT PRIMARY KEY, destination TEXT, occurrence TEXT,
                         version INTEGER, payload TEXT, UNIQUE(destination, occurrence, version))""")
            db.execute("""CREATE TABLE actions (effect TEXT PRIMARY KEY, raw BLOB,
                         origin TEXT, issued TEXT, generation INTEGER)""")
        return store

    @contextmanager
    def _transaction(self, *, write=False):
        # Opening a missing sink must never create an empty replacement.
        suffix = "?mode=rw" if write else "?mode=ro"
        db = sqlite3.connect(self.path.as_uri() + suffix, uri=True, isolation_level=None)
        try:
            db.execute("PRAGMA synchronous=FULL")
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield db
            db.commit()
        finally:
            db.close()

    def grant(self, review, *, expected):
        """A supervisor compares and advances a local generation, binding one plan."""
        if type(expected) is not int or not 0 <= expected < 2**63-1:
            raise ValueError("invalid generation")
        with self._transaction(write=True) as db:
            update = db.execute("UPDATE owner SET generation=generation+1, pin=? WHERE id=1 AND generation=?",
                                (review.pin, expected))
            if update.rowcount != 1:
                raise ValueError("stale supervisor")
        return expected + 1

    @staticmethod
    def _load(db, review):
        pin = review.pin
        events = []
        for i, raw in db.execute("SELECT position, raw FROM events WHERE pin=? ORDER BY position", (pin,)):
            event = json.loads(raw)
            if i != len(events) + 1 or encode(event) != raw:
                raise ValueError("invalid journal position or bytes")
            events.append(event)
        journal = outbox.Journal(review.plan(), events)
        tip = db.execute("SELECT position, head FROM tips WHERE pin=?", (pin,)).fetchone()
        if (events or tip) and journal.position != tip:
            raise ValueError("journal differs from the stored head")
        rows, inventory = [], {}
        issued = journal.done + len(journal.pending)
        for index, (job, audit, action) in enumerate(review.rows):
            output = encode(action.request()) + b"\n"
            intent = db.execute("SELECT payload FROM intents WHERE effect=?", (action.key,)).fetchone()
            received = db.execute("SELECT raw, origin, issued, generation FROM actions WHERE effect=?",
                                  (action.key,)).fetchone()
            receipt = None
            if (index < issued or received) and not intent:
                raise ValueError("missing durable intent")
            if intent and intent[0] != digest(output):
                status = "conflict"
            elif received:
                raw, origin, head, generation = received
                if raw != output:
                    raise ValueError("recorded bytes differ from the original request")
                receipt = dict(origin=origin, issued=head, generation=generation, sha256=digest(raw))
                status = "recorded"
                if index < issued:
                    inventory[action.key] = digest(raw)
            elif db.execute("""SELECT 1 FROM intents WHERE destination=? AND occurrence=? AND version>?
                               LIMIT 1""", (action.destination, action.occurrence, action.version)).fetchone():
                status = "superseded"
            else:
                status = "reserved" if intent else "absent"
            rows.append(dict(job=job, audit=audit, key=action.key, requested=digest(output),
                             issued=index < issued, status=status, receipt=receipt))
        missing = journal.missing(inventory)
        return journal, inventory, missing, rows

    def inspect(self, review):
        """A read-only comparison. A stored match can precede issue on this plan."""
        with self._transaction() as db:
            generation, active = db.execute("SELECT generation, pin FROM owner WHERE id=1").fetchone()
            journal, inventory, missing, rows = self._load(db, review)
            return dict(review=review.pin, generation=generation, active=active == review.pin,
                        head=journal.head, acknowledged=journal.done, visible=len(inventory),
                        pending=len(journal.pending), missing=len(missing), excluded=review.excluded,
                        counts=dict(Counter(row["status"] for row in rows)), rows=rows)

    def step(self, review, generation):
        """Commit at most one transition. After any lost reply re-read before retrying."""
        with self._transaction(write=True) as db:
            pin = review.pin
            owner = db.execute("SELECT generation, pin FROM owner WHERE id=1").fetchone()
            if type(generation) is not int or owner != (generation, pin):
                raise ValueError("stale writer or different plan")
            journal, inventory, missing, rows = self._load(db, review)
            if any(r["status"] in ("conflict", "superseded") for r in rows):
                raise ValueError("conflicting or superseded action, reconcile before continuing")
            if journal.done == len(rows):
                return "complete"
            if missing:
                for request in missing:
                    db.execute("INSERT INTO actions VALUES(?,?,?,?,?)",
                               (request["effect"], encode(request) + b"\n", pin, journal.head, generation))
                return "recorded"
            pending = journal.pending
            observed = {r["effect"]: inventory[r["effect"]] for r in pending} if pending else None
            event = journal.proposal(observed)
            journal.apply(event)
            for request in event.get("requests", ()):
                # Reserve identity and payload with the issue, even if the
                # worker stops before writing a single destination row.
                db.execute("""INSERT INTO intents VALUES(?,?,?,?,?) ON CONFLICT(effect) DO NOTHING""",
                           (request["effect"], request["destination"], request["occurrence"],
                            request["version"], digest(encode(request) + b"\n")))
            db.execute("INSERT INTO events VALUES(?,?,?)", (pin, event["position"], encode(event)))
            db.execute("INSERT OR REPLACE INTO tips VALUES(?,?,?)", (pin, *journal.position))
            return "acknowledged" if pending else "issued"
