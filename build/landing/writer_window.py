"""Short, anchored reads of the writer ledger. Release SQLite before decoding or using events."""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import sqlite3

from factory.base.refs import key
from factory.landing.writer_ledger import Ledger


@dataclass(frozen=True)
class Event:
    seq: int
    id: str
    kind: str
    raw: bytes

    @property
    def digest(self):
        return hashlib.sha256(self.raw).hexdigest()

    def parsed(self):
        return {"seq": self.seq, "id": self.id, "kind": self.kind, "payload": json.loads(self.raw)}


@dataclass(frozen=True)
class Window:
    journal: str | None
    indexed: Event | None      # descriptor at progress.journal, when the caller supplies a repository
    anchor: Event | None       # exact saved sequence
    endpoint: Event | None     # exact requested end, or the newest row
    events: list[Event]


def read(path: Path, *, after_seq: int, limit: int = 500, through_seq: int | None = None,
         repository: str | None = None, byte_limit: int = 4 << 20) -> Window:
    """Read up to the row or byte budget, whichever comes first. Never skip an oversized row.

    The writer's seq need not be contiguous. A missing anchor or endpoint stays missing.
    All returned payloads, including those used to verify the pin, are the original bytes.
    """
    with Ledger(path, readonly=True) as ledger:
        db = ledger.db
        if repository:  # Keep the viewer's existing lock budget.
            db.execute("PRAGMA busy_timeout=100")
        db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 8 << 20)
        db.execute("BEGIN")
        select = "SELECT seq, id, kind, CAST(payload AS BLOB) FROM events "

        def one(condition, args=()):
            row = db.execute(select + condition, args).fetchone()
            return Event(*row) if row else None

        journal = ledger.cursor()
        indexed = None
        if repository and journal:
            indexed = one("WHERE id=?", (key([repository, "develop", journal]),))
        anchor = one("WHERE seq=?", (after_seq,)) if after_seq > 0 else None
        endpoint = (one("ORDER BY seq DESC LIMIT 1") if through_seq is None
                    else one("WHERE seq=?", (through_seq,)))
        events = []
        if limit and endpoint:
            rows = db.execute(select + "WHERE seq>? AND seq<=? ORDER BY seq LIMIT ?", (after_seq, endpoint.seq, limit))
            for row in rows:
                event = Event(*row)
                byte_limit -= len(event.raw)
                if byte_limit < 0:
                    if not events:
                        raise ValueError("ledger event exceeds the window byte limit")
                    break
                events.append(event)
        return Window(journal, indexed, anchor, endpoint, events)
