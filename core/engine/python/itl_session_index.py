"""Disposable SQLite projection of a complete set of authorized, invented readings.

The host supplies the entire current selection on every refresh. A missing reading never
licenses reuse of an old answer. No discovery, dispatch, retention or permission decisions.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from hashlib import sha256
import json
import re
import sqlite3

if __package__:
    from . import itl_antigravity, itl_jsonl
    from .itl_session_types import is_handle
else:
    import itl_antigravity
    import itl_jsonl
    from itl_session_types import is_handle


@dataclass(frozen=True)
class Commit:
    """One Git object with independently supplied candidate maker pins. No implicit attribution."""
    oid: str
    tree: str
    parents: tuple[str, ...] = ()
    makers: tuple[str, ...] = ()

    def __post_init__(self):
        if (type(self.oid) is not str or len(self.oid) not in (40, 64)
                or type(self.parents) is not tuple or type(self.makers) is not tuple
                or not all(_hex(key, len(self.oid)) for key in (self.oid, self.tree, *self.parents))
                or not all(_hex(pin, 64) for pin in self.makers)):
            raise ValueError("invalid commit or maker pin")


def _hex(key, length):
    return type(key) is str and len(key) == length and re.fullmatch("[0-9a-f]+", key) is not None


def _json(value):
    return json.dumps(value, ensure_ascii=True, separators=(",", ":"), sort_keys=True)


def _source(reading):
    # Project public metadata only. In particular, omit the JSONL decoder's private resume state.
    if type(reading) not in (itl_jsonl.Reading, itl_antigravity.Reading):
        raise ValueError("expected a core reading")
    data = dict(snapshot=asdict(reading.snapshot), stream=reading.stream, generation=reading.generation,
                policy=reading.policy, decoder=reading.decoder)
    if type(reading) is itl_jsonl.Reading:
        data.update(offset=reading.offset, sha256=reading.sha256, pending_bytes=reading.pending_bytes)
    else:
        data.update(database_sha256=reading.database_sha256, positions=[asdict(p) for p in reading.positions],
                    companion=asdict(reading.companion))
    body = _json(data)
    return sha256(body.encode()).hexdigest(), body


def pin(reading) -> str:
    """Identify this projection, including the stream, policy, decoder, positions and gaps."""
    return _source(reading)[0]


def _inputs(readings, commits, unavailable):
    sources, objects, links = {}, {}, set()
    for stream in unavailable:
        if not is_handle(stream) or stream in sources:
            raise ValueError("invalid or duplicate unavailable stream")
        sources[stream] = (None, None)
    for reading in readings:
        record = _source(reading)
        if reading.stream in sources:
            raise ValueError("ambiguous stream selection")
        sources[reading.stream] = record
    for commit in commits:
        if type(commit) is not Commit or commit.oid in objects:
            raise ValueError("invalid or duplicate commit")
        objects[commit.oid] = (commit.tree, _json(commit.parents))
        links.update((commit.oid, key) for key in commit.makers)
    return sources, objects, links


def _update(db, sources, objects, links):
    # Replace changed projections as units. A late marker can invalidate earlier facts.
    old = dict(db.execute("SELECT stream, pin FROM sources"))
    db.executemany("DELETE FROM sources WHERE stream=?", [(s,) for s in old.keys() - sources.keys()])
    db.executemany("INSERT OR REPLACE INTO sources VALUES (?, ?, ?)",
                   ((s, key, body) for s, (key, body) in sources.items() if s not in old or old[s] != key))
    prior = {oid: (tree, parents) for oid, tree, parents in db.execute("SELECT oid, tree, parents FROM commits")}
    db.executemany("DELETE FROM commits WHERE oid=?", [(oid,) for oid in prior.keys() - objects.keys()])
    db.executemany("INSERT OR REPLACE INTO commits VALUES (?, ?, ?)",
                   ((oid, *value) for oid, value in objects.items() if prior.get(oid) != value))
    bound = set(db.execute("SELECT oid, pin FROM makers"))
    db.executemany("DELETE FROM makers WHERE oid=? AND pin=?", bound - links)
    db.executemany("INSERT INTO makers VALUES (?, ?)", links - bound)


def _answer(db):
    # A claim for a prior cut must not float to a later cut of the same source.
    sources = {}
    for stream, key, body in db.execute("SELECT stream, pin, body FROM sources ORDER BY stream"):
        sources[stream] = dict(pin=key, **json.loads(body)) if key else dict(gap="unavailable")
    commits = {}
    for oid, tree, parents, key, stream in db.execute("""
            SELECT c.oid, c.tree, c.parents, m.pin, s.stream FROM commits c
            LEFT JOIN makers m ON c.oid=m.oid LEFT JOIN sources s ON s.pin=m.pin
            ORDER BY c.oid, m.pin"""):
        if oid not in commits:
            commits[oid] = dict(tree=tree, parents=json.loads(parents), claims={})
        if key:
            commits[oid]["claims"][key] = stream
    for commit in commits.values():
        claims = commit["claims"]
        if len(claims) > 1:
            state = "conflict"
        elif not claims:
            state = "unknown"
        else:
            state = "unavailable" if None in claims.values() else "bound"
        commit["state"] = state
        commit["maker"] = next(iter(claims.values())) if state == "bound" else None
    return dict(sources=sources, commits=commits)


def refresh(db: sqlite3.Connection, readings, commits=(), *, unavailable=()) -> dict:
    """Use an idle, dedicated SQLite connection and trusted results of the Core readers.

    Supply every approved source and commit again, including any remaining explicit bindings.
    Omitting a previous binding withdraws it. Name unavailable streams by opaque handle only.
    Return the new view after committing its facts and positions together, or raise on failure.
    """
    if db.in_transaction:
        raise ValueError("expected an idle index connection")
    inputs = _inputs(readings, commits, unavailable)
    db.execute("BEGIN IMMEDIATE")
    try:
        db.execute("CREATE TABLE IF NOT EXISTS sources(stream TEXT PRIMARY KEY, pin TEXT UNIQUE, body TEXT)")
        db.execute("CREATE TABLE IF NOT EXISTS commits(oid TEXT PRIMARY KEY, tree TEXT, parents TEXT)")
        db.execute("CREATE TABLE IF NOT EXISTS makers(oid TEXT, pin TEXT, PRIMARY KEY(oid, pin))")
        _update(db, *inputs)
        view = _answer(db)
        db.execute("COMMIT")
    except BaseException:
        if db.in_transaction:
            db.execute("ROLLBACK")
        raise
    return view
