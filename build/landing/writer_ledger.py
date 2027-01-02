"""The host's recoverable event index and independently leased deliveries."""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import time
from urllib.parse import quote
import uuid

from factory.base.refs import encoded


def fact_document(repository, kind, aggregate, cause, fields):
    """Build the exact v1 event without opening the ledger or scheduling a delivery."""
    identity = hashlib.sha256(encoded([repository, kind, aggregate, cause]).encode()).hexdigest()
    return {
        **fields,
        "schema": "itl-writer-event/v1",
        "id": identity,
        "kind": kind,
        "aggregate": aggregate,
        "repository": repository,
        "cause": cause,
    }


class Ledger:
    def __init__(self, path: Path, *, readonly: bool = False):
        self.path = Path(path)
        self.readonly = bool(readonly)
        if self.readonly:
            self.db = sqlite3.connect(
                f"file://{quote(os.fsencode(self.path.absolute()))}?mode=ro",  # Path.as_uri loads all of urllib.request
                uri=True,
                timeout=10,
                isolation_level=None,
            )
            self.db.row_factory = sqlite3.Row
            self.db.execute("PRAGMA query_only=ON")
            return
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.path, timeout=30, isolation_level=None)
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
            CREATE INDEX IF NOT EXISTS event_command ON events(json_extract(payload,'$.command'));
            CREATE INDEX IF NOT EXISTS event_run ON events(COALESCE(json_extract(payload,'$.run'),json_extract(payload,'$.payload.run')));
            CREATE INDEX IF NOT EXISTS event_revision ON events(COALESCE(json_extract(payload,'$.after'),json_extract(payload,'$.revision'),json_extract(payload,'$.payload.target')));
            CREATE TABLE IF NOT EXISTS deliveries(
                event TEXT NOT NULL REFERENCES events(id), consumer TEXT NOT NULL,
                state TEXT NOT NULL DEFAULT 'pending', token TEXT, expiry REAL, tries INTEGER NOT NULL DEFAULT 0,
                due REAL NOT NULL DEFAULT 0, detail TEXT, created REAL NOT NULL,
                PRIMARY KEY(event,consumer));
            CREATE INDEX IF NOT EXISTS due_work ON deliveries(consumer,state,due);
            CREATE TABLE IF NOT EXISTS commands(
                id TEXT PRIMARY KEY, kind TEXT NOT NULL, aggregate TEXT NOT NULL, generation INTEGER NOT NULL,
                payload TEXT NOT NULL, state TEXT NOT NULL, answer TEXT);
            CREATE TABLE IF NOT EXISTS selections(
                aggregate TEXT PRIMARY KEY, generation INTEGER NOT NULL, command TEXT NOT NULL REFERENCES commands(id));
            CREATE TABLE IF NOT EXISTS views(
                aggregate TEXT PRIMARY KEY, seq INTEGER NOT NULL, payload TEXT NOT NULL);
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
        self.db.execute(
            """INSERT INTO attempts VALUES (?,?,?,?)
            ON CONFLICT(id) DO UPDATE SET state=excluded.state,detail=excluded.detail
            WHERE attempts.state NOT IN ('accepted','satisfied')""",
            (request["attempt"], request["submission"], state, encoded(detail)),
        )

    def insert_event(self, event, consumers):
        identity, kind, payload = event["id"], event["kind"], encoded(event)
        inserted = self.db.execute("INSERT OR IGNORE INTO events(id,kind,payload) VALUES (?,?,?)", (identity, kind, payload))
        prior = self.db.execute("SELECT payload FROM events WHERE id=?", (identity,)).fetchone()
        if prior["payload"] != payload:
            raise ValueError("event identity already names different evidence")
        self.db.executemany(
            "INSERT OR IGNORE INTO deliveries(event,consumer,created) VALUES (?,?,?)",
            [(identity, c, time.time()) for c in consumers],
        )
        self.project(event)
        # Only the first insert owns the source observation. A replay can
        # restore deliveries without attributing this event to a new caller.
        return inserted.lastrowid if inserted.rowcount else None

    def project(self, event):
        if event["kind"] not in {
            "ViewPublished",
            "InterventionWindow",
            "TracePublished",
            "TraceWithdrawn",
            "MainAdvanced",
            "DevelopCheckpointPublished",
            "AgentLegStarted",
            "AgentLegEnded",
            "QueueModeChanged",
        }:
            return
        self.db.execute(
            """INSERT INTO views SELECT ?,seq,? FROM events WHERE id=?
            ON CONFLICT(aggregate) DO UPDATE SET seq=excluded.seq,payload=excluded.payload WHERE views.seq<excluded.seq
            AND COALESCE(json_extract(excluded.payload,'$.generation'),0)>=COALESCE(json_extract(views.payload,'$.generation'),0)""",
            (event["aggregate"], encoded(event), event["id"]),
        )

    def rebuild(self):
        with self.transaction():
            self.db.execute("DELETE FROM views")
            for row in self.db.execute("SELECT payload FROM events ORDER BY seq"):
                self.project(json.loads(row[0]))
        return self.db.execute("SELECT count(*) FROM views").fetchone()[0]

    def selected(self, aggregate):
        row = self.db.execute("SELECT generation,command FROM selections WHERE aggregate=?", (aggregate,)).fetchone()
        return dict(row) if row else {"generation": 0, "command": None}

    def command(self, identity):
        row = self.db.execute("SELECT * FROM commands WHERE id=?", (identity,)).fetchone()
        if not row:
            return None
        return {
            **dict(row),
            "payload": json.loads(row["payload"]),
            "answer": json.loads(row["answer"]) if row["answer"] else None,
        }

    def issue(
        self, repository, identity, kind, aggregate, payload, consumers, *, expected=None, select=True, extra_events=(), supersede=None, immediate=False
    ):
        """The command and its work survive a crash together. Existing keys never change meaning."""
        # A leg's completion records its wake and poll in its own transaction.
        with contextlib.nullcontext() if self.db.in_transaction else self.transaction():
            former = self.command(identity)
            if former:
                if (former["kind"], former["aggregate"], former["payload"]) != (kind, aggregate, payload):
                    raise ValueError("command identity already names different inputs")
                return former
            current = self.selected(aggregate)
            if expected is not None and current["generation"] != expected:
                raise ValueError("command generation is stale")
            if supersede is not None:
                previous = self.command(supersede)
                if (not select or current["command"] != supersede or not previous
                        or previous["kind"] != kind or previous["state"] not in ("recorded", "preparing")):
                    raise ValueError("the selected command is no longer awaiting launch")
                self.answer(supersede, "cancelled", {
                    "state": "cancelled", "run": previous["payload"]["run"], "supersededBy": identity,
                })
            generation = current["generation"] + 1
            self.db.execute(
                "INSERT INTO commands VALUES (?,?,?,?,?,'recorded',NULL)",
                (identity, kind, aggregate, generation, encoded(payload)),
            )
            if select:
                self.db.execute("INSERT OR REPLACE INTO selections VALUES (?,?,?)", (aggregate, generation, identity))
            event = {
                "schema": "itl-writer-event/v1",
                "kind": kind,
                "repository": repository,
                "aggregate": aggregate,
                "command": identity,
                "generation": generation,
                "payload": payload,
            }
            event["id"] = hashlib.sha256(encoded([repository, kind, identity]).encode()).hexdigest()
            self.insert_event(event, consumers)
            for extra, deliveries in extra_events:
                self.insert_event(extra, deliveries)
            if supersede is not None:
                self.cover_command(supersede, "launch", {"state": "superseded", "successor": identity})
            if immediate:
                if consumers or not select:
                    raise ValueError("only a selection without deliveries can complete upon issue")
                return self.answer(identity, "completed", {"state": "selected", "generation": generation, "command": identity})
            return self.command(identity)

    def cover(self, event, consumer, detail):
        """A matching receipt completes unclaimed work. Never take a lease from its owner."""
        return self.db.execute(
            """UPDATE deliveries SET state='done',due=0,detail=?
            WHERE event=? AND consumer=? AND state IN ('pending','waiting','retry','blocked')""",
            (encoded(detail), event, consumer),
        ).rowcount == 1

    def cover_command(self, command, consumer, detail):
        for event in self.lookup(command=command):
            self.cover(event["id"], consumer, detail)

    def answer(self, identity, state, answer):
        command = self.command(identity)
        if command["state"] == "completed":
            if command["answer"] != answer:
                raise ValueError("a completed command already has a different receipt")
            return command
        self.db.execute("UPDATE commands SET state=?,answer=? WHERE id=?", (state, encoded(answer), identity))
        return self.command(identity)

    def fact(self, repository, kind, aggregate, cause, fields, consumers=()):
        doc = fact_document(repository, kind, aggregate, cause, fields)
        self.insert_event(doc, consumers)
        return doc

    def advance(self, previous, descriptor, event, consumers):
        with self.transaction():
            if self.cursor() != previous:
                return False
            self.insert_event(event, consumers)
            if event.get("attempt"):
                self.observe_attempt(event, event["state"], {"descriptor": descriptor, "commit": event["after"]})
            self.db.execute("INSERT OR REPLACE INTO progress VALUES ('journal',?)", (descriptor,))
        return True

    def claim(self, consumer, *, seconds=120, now=None, event=None):
        now = time.time() if now is None else now
        if seconds <= 0:
            raise ValueError("a delivery lease must have a positive duration")
        with contextlib.nullcontext() if self.db.in_transaction else self.transaction():
            # A test inventory render takes the current line as input. Let its
            # receipt become visible before another worker checks the same line.
            if consumer == "test-costs" and self.db.execute(
                "SELECT 1 FROM deliveries WHERE consumer=? AND state='leased' AND expiry>? LIMIT 1",
                (consumer, now),
            ).fetchone():
                return None
            row = self.db.execute(
                """SELECT d.event,d.tries,d.detail,e.payload FROM deliveries d JOIN events e ON d.event=e.id
                WHERE consumer=? AND ((state IN ('pending','retry') AND due<=?) OR (state='leased' AND expiry<=?))
                AND (? IS NULL OR d.event=?) ORDER BY e.seq LIMIT 1""",
                (consumer, now, now, event, event),
            ).fetchone()
            if not row:
                return None
            return self._lease(consumer, row, now, seconds)

    def _lease(self, consumer, row, now, seconds):
        token = uuid.uuid4().hex
        self.db.execute(
            """UPDATE deliveries SET state='leased',token=?,expiry=?,tries=tries+1
            WHERE event=? AND consumer=?""",
            (token, now + seconds, row["event"], consumer),
        )
        return {
            "event": json.loads(row["payload"]),
            "consumer": consumer,
            "token": token,
            "try": row["tries"] + 1,
            "previous": json.loads(row["detail"]) if row["detail"] else {},
            "expiry": now + seconds,
        }

    def claim_reviews(self, seconds, *, now=None):
        """Lease one ready brief atomically. Pre-batching and unscoped commands stand alone."""
        now = time.time() if now is None else now
        with self.transaction():
            first = self.claim("review", seconds=seconds, now=now)
            if not first:
                return []
            brief = first["event"]["payload"].get("brief")
            if not brief:
                return [first]
            others = self.db.execute("""
                SELECT d.event,d.tries,d.detail,e.payload FROM deliveries d JOIN events e ON e.id=d.event
                WHERE d.consumer='review' AND json_extract(e.payload,'$.payload.brief')=?
                  AND ((d.state IN ('pending','retry') AND d.due<=?) OR (d.state='leased' AND d.expiry<=?))
                ORDER BY e.seq""", (brief, now, now)).fetchall()
            return [first, *(self._lease("review", row, now, seconds) for row in others)]

    def renew(self, lease, seconds, *, now=None):
        """Only a live token can renew. Never reclaim an expired or reassigned delivery."""
        now = time.time() if now is None else now
        return self.db.execute(
            """UPDATE deliveries SET expiry=?
               WHERE event=? AND consumer=? AND state='leased' AND token=? AND expiry>?""",
            (now + seconds, lease["event"]["id"], lease["consumer"], lease["token"], now),
        ).rowcount == 1

    def settle(self, lease, state, detail, *, delay=0, now=None):
        if state not in {"done", "retry", "blocked", "waiting"}:
            raise ValueError("unknown delivery outcome")
        now = time.time() if now is None else now
        changed = self.db.execute(
            """UPDATE deliveries SET state=?,token=NULL,expiry=NULL,due=?,detail=?
            WHERE event=? AND consumer=? AND state='leased' AND token=? AND expiry>?""",
            (state, now + delay, encoded(detail), lease["event"]["id"], lease["consumer"], lease["token"], now),
        )
        return changed.rowcount == 1

    def release_lease(self, lease):
        changed = self.db.execute(
            """UPDATE deliveries SET state='pending',token=NULL,expiry=NULL,due=0,tries=MAX(0,tries-1)
            WHERE event=? AND consumer=? AND state='leased' AND token=?""",
            (lease["event"]["id"], lease["consumer"], lease["token"]),
        )
        return changed.rowcount == 1

    def retry(self, event, consumer, *, include_leased=False):
        states = "('retry','blocked','waiting','leased')" if include_leased else "('retry','blocked','waiting')"
        return bool(
            self.db.execute(
                f"""UPDATE deliveries SET state='pending',token=NULL,expiry=NULL,due=0,
                detail=CASE WHEN consumer='public-transfer' THEN json_remove(detail,'$.consecutiveFailures') ELSE detail END
                WHERE event=? AND consumer=? AND state IN {states}""",
                (event, consumer),
            ).rowcount
        )

    def consumer_progress(self, consumer=None):
        rows = self.db.execute(
            """
            WITH work AS (
                SELECT d.consumer,d.state,e.seq,e.id FROM deliveries d JOIN events e ON d.event=e.id
                WHERE (? IS NULL OR d.consumer=?)
            ), gaps AS (
                SELECT consumer, max(seq) AS last, min(CASE WHEN state!='done' THEN seq END) AS first_open,
                       sum(state!='done') AS outstanding FROM work GROUP BY consumer
            )
            SELECT g.consumer,g.outstanding,seen.id AS observedThrough,opened.id AS nextOutstanding,
                   (SELECT id FROM work WHERE consumer=g.consumer AND state='done'
                    AND (g.first_open IS NULL OR seq<g.first_open) ORDER BY seq DESC LIMIT 1) AS settledThrough
            FROM gaps g JOIN events seen ON seen.seq=g.last LEFT JOIN events opened ON opened.seq=g.first_open
            ORDER BY g.consumer""",
            (consumer, consumer),
        )
        result = [dict(row) for row in rows]
        if consumer and not result:
            return [
                {
                    "consumer": consumer,
                    "outstanding": 0,
                    "observedThrough": None,
                    "nextOutstanding": None,
                    "settledThrough": None,
                }
            ]
        return result

    def lookup(self, *, event=None, command=None, run=None, commit=None, consumer=None, deliveries=False,
               include_metrics=True):
        columns = {
            "e.id": event,
            "json_extract(e.payload,'$.command')": command,
            "COALESCE(json_extract(e.payload,'$.run'),json_extract(e.payload,'$.payload.run'))": run,
            "COALESCE(json_extract(e.payload,'$.after'),json_extract(e.payload,'$.revision'),json_extract(e.payload,'$.payload.target'))": commit,
        }
        conditions = {column: value for column, value in columns.items() if value is not None}
        if consumer and deliveries:
            conditions["d.consumer"] = consumer
        clauses = [column + "=?" for column in conditions]
        if deliveries and not include_metrics:
            # Only the integration service owns this projection, including recovery.
            # Exclude it before decoding private delivery details or counting work.
            clauses.append("d.consumer != 'metrics'")
        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        if deliveries:
            query = """SELECT d.event,e.kind,d.consumer,d.state,d.tries,d.created,d.due,d.expiry,d.detail
                FROM events e JOIN deliveries d ON d.event=e.id"""
            rows = self.db.execute(query + where + " ORDER BY e.seq,d.consumer", tuple(conditions.values()))
            return [{**dict(row), "detail": json.loads(row["detail"]) if row["detail"] else None} for row in rows]
        rows = self.db.execute("SELECT e.payload FROM events e" + where + " ORDER BY e.seq", tuple(conditions.values()))
        return [json.loads(row[0]) for row in rows]

    def status(self, event=None):
        return self.lookup(event=event, deliveries=True)

    def scan_events(self, *, after_seq: int = 0, limit: int = 500):
        """Read-only ordered scan of ledger events strictly after after_seq."""
        rows = self.db.execute(
            "SELECT seq, id, kind, payload FROM events WHERE seq > ? ORDER BY seq LIMIT ?",
            (int(after_seq), int(limit)),
        ).fetchall()
        return [
            {
                "seq": int(row["seq"]),
                "id": row["id"],
                "kind": row["kind"],
                "payload": json.loads(row["payload"]),
            }
            for row in rows
        ]

    def event_at(self, seq: int):
        """Read-only lookup of one event by exact seq."""
        row = self.db.execute(
            "SELECT seq, id, kind, payload FROM events WHERE seq = ?",
            (int(seq),),
        ).fetchone()
        if row is None:
            return None
        return {
            "seq": int(row["seq"]),
            "id": row["id"],
            "kind": row["kind"],
            "payload": json.loads(row["payload"]),
        }

    def last_event(self):
        """Read-only lookup of the newest event in the ledger."""
        row = self.db.execute(
            "SELECT seq, id, kind, payload FROM events ORDER BY seq DESC LIMIT 1"
        ).fetchone()
        if row is None:
            return None
        return {
            "seq": int(row["seq"]),
            "id": row["id"],
            "kind": row["kind"],
            "payload": json.loads(row["payload"]),
        }

    def views_snapshot(self, *, prefix: str | None = None):
        """Read-only snapshot of materialized views, optionally filtered by aggregate prefix."""
        if prefix is None:
            rows = self.db.execute(
                "SELECT aggregate, seq, payload FROM views ORDER BY aggregate"
            ).fetchall()
        else:
            rows = self.db.execute(
                "SELECT aggregate, seq, payload FROM views WHERE aggregate LIKE ? ORDER BY aggregate",
                (prefix + "%",),
            ).fetchall()
        return {
            row["aggregate"]: {"seq": int(row["seq"]), "payload": json.loads(row["payload"])}
            for row in rows
        }


@contextlib.contextmanager
def snapshot(authority):
    """Read a stable SQLite boundary without creating a side file in the writer.

    Another process makes the copy. When a process closes any descriptor of a file, Linux drops all the POSIX locks
    it holds there, SQLite's included (https://sqlite.org/howtocorrupt.html). The maintenance service used to copy the
    ledger itself, beside its own open connections. The next command to finish then took itself for the last user and
    deleted the write-ahead log that the service was still writing to."""
    import subprocess
    from factory.base.places import scratch
    from factory.base.refs import WriterError

    # Even a mode=ro open on a WAL database can create or update its shared memory.
    # Open a private copy for the preview. Never apply a decision from the copy.
    src = authority.directory / "events.sqlite"
    wal = src.with_name(src.name + "-wal")

    def version():
        files = {}
        for path in (src, wal):
            # Checkpointing can remove the WAL between any two system calls.
            with contextlib.suppress(FileNotFoundError):
                st = path.stat()
                files[path] = st.st_dev, st.st_ino, st.st_size, st.st_ctime_ns
        return files

    for attempt in range(3):
        if attempt:
            time.sleep(0.02)
        # Never reuse a WAL left by a previous attempt.
        with scratch("writer-retention-") as folder:
            before = version()
            if src not in before or not src.is_file() or src.with_name(src.name + "-journal").exists():
                raise WriterError("preview needs a recovered command ledger")
            copied = subprocess.run(["cp", "--", *map(str, before), str(folder)],
                                    stdin=subprocess.DEVNULL, capture_output=True, text=True)
            if before != version():
                continue
            if copied.returncode:
                raise WriterError("could not copy the command ledger: " + copied.stderr.strip()[-300:])
            with Ledger(Path(folder) / src.name, readonly=True) as ledger:
                yield ledger
            return
    raise WriterError("the command ledger changed while taking the preview")
