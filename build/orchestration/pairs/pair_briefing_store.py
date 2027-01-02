"""Synthetic advisor register. Its projection is disposable and has no live data path."""
from __future__ import annotations

from base64 import b64decode, b64encode
import json
import os
from pathlib import Path
import re
import stat
import time
import uuid

from factory.base.refs import encoded, key
from factory.operational import database
from factory.operational.pairs_policy import Denied, read as private_read, replace_file

BATCH = 64 << 10
STATE = 4 << 20
VIEW = 256 << 10
CHUNK = 9 << 10  # base64 still fits a 16 KiB document
MAX = (1 << 53) - 1
UNAVAILABLE = {"schema": "pairs.briefing-error/1", "code": "unavailable"}
WITHHELD = dict(UNAVAILABLE, code="withheld")


def _now():
    return time.time_ns() // 1_000_000


def _require(ok):
    if not ok:
        raise database.Error("invalid-fixture")


def _fixture(name, *, create=False):
    _require(type(name) is str and re.fullmatch("[a-z][a-z0-9-]{0,31}", name))
    root = Path.home() / ".cache/in-the-loop/pairs-briefing-fixtures"
    path = root / name / database.LOCATION
    cfg = database.Config(path, (), 60)
    with database._errors():
        database._check(path, create=create)
        for directory in (root, root / name):
            info = directory.lstat()
            _require(info.st_uid == os.geteuid() and stat.S_IMODE(info.st_mode) == 0o700)
        witness = path.with_name("briefing-witness")
        _require((database._file(witness) is None) == create)
    return cfg, witness


def _witness(path):
    try:
        return private_read(path, 256, private=True).decode("ascii")
    except (OSError, Denied, UnicodeError):
        raise database.Error("invalid-witness") from None


def _seal(path, value):
    replace_file(path, value.encode("ascii"), staging=path.with_suffix(".next"))


def _doc(table, **fields):
    return encoded(dict(type=table, version=1, **fields))


def _save(db, table, name, value, limit):
    data = encoded(value).encode("ascii")
    _require(type(value) is dict and len(data) <= limit)
    rows = ((f"{name}/{i:03}", _doc(table, data=b64encode(data[offset:offset+CHUNK]).decode()))
            for i, offset in enumerate(range(0, len(data), CHUNK)))
    db.executemany(f"INSERT INTO {table} VALUES(?,?)", rows)
    return key(value)


def _load(db, table, name, limit):
    parts = []
    rows = db.execute(f"SELECT key,doc FROM {table} WHERE key >= ? AND key < ? ORDER BY key LIMIT ?",
                      (name + "/", name + "0", (limit + CHUNK - 1) // CHUNK + 1))
    for i, (label, raw) in enumerate(rows):
        _require(label == f"{name}/{i:03}")
        row = json.loads(raw)
        _require(type(row) is dict and type(row.get("data")) is str and raw == _doc(table, data=row["data"]))
        data = b64decode(row["data"], validate=True)
        _require(0 < len(data) <= CHUNK and (not parts or len(parts[-1]) == CHUNK))
        parts.append(data)
    raw = b"".join(parts)
    _require(0 < len(raw) <= limit)
    value = json.loads(raw)
    _require(type(value) is dict and encoded(value).encode() == raw)
    return value


def _cursor(db):
    row = db.execute("SELECT doc FROM advisor_cursor WHERE key='current'").fetchone()
    _require(row)
    doc = json.loads(row[0])
    _require(type(doc) is dict and type(doc.get("cut")) is dict and row[0] == _doc("advisor_cursor", cut=doc["cut"]))
    cut = doc["cut"]
    _require(cut.get("instance") == database.instance(db))
    return cut


def _status(cut):
    return {field: cut[field] for field in ("scope", "epoch", "revision", "version", "positions")}


def _publish(db, witness, cut, state, view, pending):
    db.execute("DELETE FROM advisor_projection")
    cut["state"] = _save(db, "advisor_projection", "state", state, STATE)
    cut["view"] = _save(db, "advisor_projection", "view", view, VIEW)
    cut["positions"] = {name: position["seq"] for name, position in state.get("positions", {}).items()}
    db.execute("INSERT OR REPLACE INTO advisor_cursor VALUES('current',?)", (_doc("advisor_cursor", cut=cut),))
    seal = key(cut)
    _require(not pending or _witness(witness) == pending)
    # While SQLite commits, neither the previous nor the new cut is readable.
    _seal(witness, (pending or "pending:0:" + key(None) + ":" + key(None)) + ":" + seal)
    db.commit()
    _seal(witness, seal)
    return _status(cut)


def create(name):
    cfg, witness = _fixture(name, create=True)
    database.init(cfg)
    with database.writer(cfg, "local", False) as db, db:
        db.execute("BEGIN IMMEDIATE")
        database._create_tables(db, ("advisor_register", "advisor_projection", "advisor_cursor"))
        cut = dict(instance=database.instance(db), scope=uuid.uuid4().hex, epoch=uuid.uuid4().hex,
                   revision=0, version=0, at=0, tail=None)
        return _publish(db, witness, cut, {}, UNAVAILABLE, "")


def _event(db, revision):
    event = _load(db, "advisor_register", str(revision), BATCH + 256)
    _require(event.get("revision") == revision)
    return event


def _resume(db, cut, apply, rebuild):
    if rebuild:
        state, previous = {}, None
        for revision in range(1, cut["revision"] + 1):
            event = _event(db, revision)
            _require(event.get("previous") == previous)
            previous = key(event)
            state = apply(state, event["batch"], revision, event["at"])
        _require(previous == cut["tail"])
        cut.update(epoch=uuid.uuid4().hex, version=0)
        return state
    if cut["revision"]:
        _require(key(_event(db, cut["revision"])) == cut["tail"])
    state = _load(db, "advisor_projection", "state", STATE)
    _require(key(state) == cut["state"])
    _view(db, cut)
    return state


def _view(db, cut):
    view = _load(db, "advisor_projection", "view", VIEW)
    _require(key(view) == cut["view"])
    return view


def _check(view, cut):
    if view in (UNAVAILABLE, WITHHELD):
        return
    _require(type(view) is dict and view.get("schema") == "pairs.briefing/1"
             and all(view.get(field) == cut[field] for field in ("scope", "epoch", "version"))
             and type(view["version"]) is int and type(view.get("checkedAtMs")) is int
             and view["checkedAtMs"] == cut["at"] and type(view.get("expiresAtMs")) is int
             and cut["at"] < view["expiresAtMs"] <= min(MAX, cut["at"] + 60_000))


def _interrupted(seal, prior):
    marker = re.fullmatch(r"pending:([0-9]{1,16}):([a-f0-9]{64}):([a-f0-9]{64})(?::([a-f0-9]{64}))?", seal)
    _require(marker)
    if marker[4] == prior:
        return None  # COMMIT completed. Use the new cut.
    received, digest = int(marker[1]), marker[2]
    _require(marker[3] == key([prior, received, digest]))
    return received, digest


def update(name, batch, apply, project, *, rebuild=False, clock=_now):
    """Apply only a new occurrence. An explicit rebuild replays accepted inputs at their original times."""
    cfg, witness = _fixture(name)
    with database.writer(cfg, "local", False) as db, db:
        db.execute("BEGIN IMMEDIATE")
        observed = _witness(witness)
        cut = _cursor(db)
        prior = key(cut)
        if batch is not None:
            _require(type(batch) is dict and len(encoded(batch)) <= BATCH)
            if type(batch.get("base")) is not int or batch["base"] != cut["revision"]:
                raise database.Error("conflict")
        at = clock()
        _require(type(at) is int and 0 < at <= MAX and at >= cut["at"])
        # After COMMIT the new cut can be used even if its final seal failed.
        # Before COMMIT require an exact retry and preserve the original time.
        received = at
        digest = key([batch, rebuild])
        if observed != prior:
            interrupted = _interrupted(observed, prior)
            if interrupted and not (rebuild and batch is None):
                received, expected = interrupted
                if expected != digest:
                    raise database.Error("interrupted")
                _require(cut["at"] <= received <= at)
        pending = f"pending:{received}:{digest}:" + key([prior, received, digest])
        state = _resume(db, cut, apply, rebuild)
        if batch is not None:
            cut["revision"] += 1
            event = dict(previous=cut["tail"], revision=cut["revision"], at=received, batch=batch)
            cut["tail"] = _save(db, "advisor_register", str(cut["revision"]), event, BATCH + 256)
            state = apply(state, batch, cut["revision"], received)
        _require(len(encoded(state)) <= STATE)
        _require(_witness(witness) == observed)
        _seal(witness, pending)
        cut.update(at=at, version=cut["version"] + 1)
        _require(cut["version"] <= MAX and cut["revision"] <= MAX)
        view = project(state, cut["scope"], cut["epoch"], cut["version"], at)
        _check(view, cut)
        if view == WITHHELD and not cut.get("withheld"):
            cut.update(epoch=uuid.uuid4().hex, version=0)
        cut["withheld"] = view == WITHHELD
        return _publish(db, witness, cut, state, view, pending)


def _snapshot(name, *, clock=None, validate=None):
    cfg, witness = _fixture(name)
    seal = _witness(witness)
    with database.reader(cfg) as db, db:
        db.execute("BEGIN")
        cut = _cursor(db)
        if key(cut) != seal:
            _interrupted(seal, key(cut))
            raise database.Error("interrupted")
        view = _view(db, cut) if clock is not None else None
    if view is not None:
        _check(view, cut)
        if view not in (WITHHELD, UNAVAILABLE):
            if validate is not None:
                validate(view, cut["at"])
            now = clock()
            _require(type(now) is int and cut["at"] <= now < view["expiresAtMs"])
    _require(_witness(witness) == seal)
    return cut, view


def status(name):
    cut, _ = _snapshot(name)
    return _status(cut)


def read(name, *, clock=_now, validate=None):
    """No catch-up, replay or renewal. Recheck time after the snapshot closes."""
    try:
        _require(callable(clock))
        _, view = _snapshot(name, clock=clock, validate=validate)
        return view
    except (database.Error, ValueError, TypeError, KeyError, RecursionError, OSError):
        return UNAVAILABLE.copy()
