"""The host's recoverable event index and independently leased deliveries."""
from __future__ import annotations

import contextlib
import json
from pathlib import Path
import sqlite3
import time
import uuid


def encoded(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False)


class Ledger:
    def __init__(self, path: Path):
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, timeout=30, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS progress(name TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS attempts(
                id TEXT PRIMARY KEY, submission TEXT NOT NULL, state TEXT NOT NULL, detail TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS events(
                seq INTEGER PRIMARY KEY, id TEXT UNIQUE NOT NULL, kind TEXT NOT NULL, payload TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS deliveries(
                event TEXT NOT NULL REFERENCES events(id), consumer TEXT NOT NULL,
                state TEXT NOT NULL DEFAULT 'pending', token TEXT, expiry REAL, tries INTEGER NOT NULL DEFAULT 0,
                due REAL NOT NULL DEFAULT 0, detail TEXT, created REAL NOT NULL,
                PRIMARY KEY(event,consumer));
            CREATE INDEX IF NOT EXISTS due_work ON deliveries(consumer,state,due);
        """)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.db.close()

    @contextlib.contextmanager
    def transaction(self):
        self.db.execute("BEGIN IMMEDIATE")
        try:
            yield
            self.db.execute("COMMIT")
        except BaseException:
            self.db.rollback()
            raise

    def cursor(self):
        row = self.db.execute("SELECT value FROM progress WHERE name='journal'").fetchone()
        return row["value"] if row else None

    def observe_attempt(self, request, state, detail):
        self.db.execute("""INSERT INTO attempts VALUES (?,?,?,?)
            ON CONFLICT(id) DO UPDATE SET state=excluded.state,detail=excluded.detail
            WHERE attempts.state NOT IN ('accepted','satisfied')""",
                        (request["attempt"], request["submission"], state, encoded(detail)))

    def insert_event(self, event, consumers):
        identity, kind, payload = event["id"], event["kind"], encoded(event)
        self.db.execute("INSERT OR IGNORE INTO events(id,kind,payload) VALUES (?,?,?)", (identity, kind, payload))
        prior = self.db.execute("SELECT payload FROM events WHERE id=?", (identity,)).fetchone()
        if prior["payload"] != payload:
            raise ValueError("event identity already names different evidence")
        self.db.executemany("INSERT OR IGNORE INTO deliveries(event,consumer,created) VALUES (?,?,?)",
                            [(identity, c, time.time()) for c in consumers])

    def advance(self, previous, descriptor, event, consumers):
        with self.transaction():
            if self.cursor() != previous:
                return False
            self.insert_event(event, consumers)
            if event.get("attempt"):
                self.observe_attempt(event, event["state"], {"descriptor": descriptor, "commit": event["after"]})
            self.db.execute("INSERT OR REPLACE INTO progress VALUES ('journal',?)", (descriptor,))
        return True

    def claim(self, consumer, *, seconds=120, now=None):
        now = time.time() if now is None else now
        if seconds <= 0:
            raise ValueError("a delivery lease must have a positive duration")
        with self.transaction():
            row = self.db.execute("""SELECT d.event,d.tries,e.payload FROM deliveries d JOIN events e ON d.event=e.id
                WHERE consumer=? AND ((state IN ('pending','retry') AND due<=?) OR (state='leased' AND expiry<=?))
                ORDER BY e.seq LIMIT 1""", (consumer, now, now)).fetchone()
            if not row:
                return None
            token = uuid.uuid4().hex
            self.db.execute("""UPDATE deliveries SET state='leased',token=?,expiry=?,tries=tries+1
                WHERE event=? AND consumer=?""", (token, now + seconds, row["event"], consumer))
            return {"event": json.loads(row["payload"]), "consumer": consumer, "token": token,
                    "try": row["tries"] + 1, "expiry": now + seconds}

    def settle(self, lease, state, detail, *, delay=0, now=None):
        if state not in {"done", "retry", "blocked"}:
            raise ValueError("unknown delivery outcome")
        now = time.time() if now is None else now
        changed = self.db.execute("""UPDATE deliveries SET state=?,token=NULL,expiry=NULL,due=?,detail=?
            WHERE event=? AND consumer=? AND state='leased' AND token=? AND expiry>?""",
            (state, now + delay, encoded(detail), lease["event"]["id"], lease["consumer"], lease["token"], now))
        return changed.rowcount == 1

    def retry(self, event, consumer):
        return bool(self.db.execute("""UPDATE deliveries SET state='pending',due=0
            WHERE event=? AND consumer=? AND state IN ('retry','blocked')""", (event, consumer)).rowcount)

    def status(self, event=None):
        query = """SELECT d.event,e.kind,d.consumer,d.state,d.tries,d.created,d.due,d.expiry,d.detail
            FROM deliveries d JOIN events e ON d.event=e.id"""
        args = ()
        if event:
            query, args = query + " WHERE d.event=?", (event,)
        rows = self.db.execute(query + " ORDER BY e.seq,d.consumer", args)
        return [{**dict(row), "detail": json.loads(row["detail"]) if row["detail"] else None} for row in rows]
