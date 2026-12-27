"""A disposable, versioned projection. Only the currently open reader owns these pages."""
from collections.abc import Mapping
from contextlib import closing, contextmanager
import json
import os
from pathlib import Path
import sqlite3

from factory.base.places import scratch
from factory.services import session_events as cuts, session_parts as parts


@contextmanager
def index():
    # Never accept a pathname or reuse a previous index, even after a clean shutdown.
    with scratch("session-index-") as folder:
        path = Path(folder) / "projection"
        os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_RDWR, 0o600))
        with closing(sqlite3.connect(path)) as db:
            db.executescript("""
                PRAGMA page_size=4096;
                PRAGMA max_page_count=65536;
                PRAGMA cache_size=-2048;
                PRAGMA trusted_schema=OFF;
                CREATE TABLE facts(bucket TEXT, k BLOB, seq INTEGER, born INTEGER, v BLOB,
                                   PRIMARY KEY(bucket,k,seq)) WITHOUT ROWID;
                CREATE INDEX by_insertion ON facts(bucket,born);
                CREATE TABLE checkpoints(seq INTEGER PRIMARY KEY, head TEXT, digest TEXT, batches INTEGER);
            """)
            yield db


def _decode(data):
    # V1 uses tuples for permission keys, representation identities and winner ranks.
    value = json.loads(data)
    return tuple(value) if type(value) is list else value


class _Table(Mapping):
    """Look up the last change through the selected sequence. NULL records removal."""

    def __init__(self, view, name):
        self.view = view
        self.name = name

    def __getitem__(self, name):
        row = self.view.db.execute(
            "SELECT v FROM facts WHERE bucket=? AND k=? AND seq<=? ORDER BY seq DESC LIMIT 1",
            (self.name, cuts._encode(name), self.view.seq)).fetchone()
        if not row or row[0] is None:
            raise KeyError(name)
        return _decode(row[0])

    def __contains__(self, name):
        row = self.view.db.execute(
            "SELECT v IS NOT NULL FROM facts WHERE bucket=? AND k=? AND seq<=? ORDER BY seq DESC LIMIT 1",
            (self.name, cuts._encode(name), self.view.seq)).fetchone()
        return bool(row and row[0])

    def __iter__(self):
        # Stream independent records. Joins need revision order, events need insertion order.
        order = "k" if self.name == "_winners" else "born"
        rows = self.view.db.execute(f"""
            SELECT k FROM facts a WHERE bucket=? AND seq<=? AND v IS NOT NULL AND NOT EXISTS (
                SELECT 1 FROM facts b WHERE b.bucket=a.bucket AND b.k=a.k AND b.seq>a.seq AND b.seq<=?)
            ORDER BY {order}""", (self.name, self.view.seq, self.view.seq))
        for (name,) in rows:
            yield _decode(name)

    def __len__(self):
        return sum(1 for _ in self)

    def __setitem__(self, name, value):
        cuts._require(self.view.writing, "immutable session view")
        # A replacement keeps dict insertion order. A deletion clears that order for a later insert.
        self.view.db.execute("""
            INSERT INTO facts VALUES (:bucket,:k,:seq,CASE WHEN :v IS NOT NULL THEN COALESCE(
                (SELECT born FROM facts WHERE bucket=:bucket AND k=:k ORDER BY seq DESC LIMIT 1), :seq) END,:v)
            """, dict(bucket=self.name, k=cuts._encode(name), seq=self.view.seq,
                      v=None if value is None else cuts._encode(value)))

    def add(self, name):
        self[name] = True

    def pop(self, name, default):
        value = self.get(name, default)
        if value is not default:
            self[name] = None
        return value


class View(cuts.View):
    """A prefix sees the same rows after a later append. Roll back a whole invalid batch."""

    def __init__(self, db, repo, seq, *, writing=False):
        super().__init__(repo)
        self.pending, self.reserved, self.manifests = {}, {}, {}
        for name, field in vars(self).items():
            if isinstance(field, (dict, set)):
                setattr(self, name, _Table(self, name))
        self.db, self.seq, self.writing = db, seq, writing

    def joins(self):
        yield from self._joins(self._winners.items())

    def record(self, identity):
        """Return the actual envelope, including the compact manifest for a wide preparation."""
        item = self.events[identity]
        return self.manifests[identity] if item["version"] == 2 else item

    def add(self, event):
        cuts._require(self.writing, "immutable session view")
        item = parts.validate(event)
        cuts._require(item["data"]["repo"] == self.repo, "different repository")
        if item["id"] in self.events:
            cuts._require(self.record(item["id"]) == item, "event identity reused", cuts.Conflict)
            return None
        self.seq += 1
        if item["kind"] == parts.MANIFEST:
            self._apply(parts.assemble(self, item))
        else:
            cuts._require(item["id"] not in self.pending, "reserved preparation identity", cuts.Conflict)
            if item["kind"] == parts.PART:
                parts.stage(self, item)
            else:
                if item["kind"] == "CutBindingPrepared":
                    cuts._require(item["data"]["attempt"] not in self.reserved, "unfinished attempt", cuts.Conflict)
                self._apply(item)
        return item
