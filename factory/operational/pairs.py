"""One replaceable publication in the private store. Neither it nor its checkpoint is authority."""
from __future__ import annotations

from base64 import b64decode, b64encode
import hashlib
import json
import re
import sqlite3
import time
import uuid

from factory.base.refs import encoded, key
from . import database, pairs_policy as policy, pairs_wire as wire

CHUNK = 9 * 1024
MAX_PARTS = (wire.MAX_BYTES + CHUNK - 1) // CHUNK
SCALAR = "current"
RETIRED = b"retired:"
FORMAT = "factory.pairs.publication/1"


def require(ok):
    if not ok:
        raise ValueError("invalid pairs publication")


def now():
    return time.time_ns() // 1_000_000


def _document(table, **fields):
    return encoded(dict(type=table, version=1, **fields))


def _value(table, raw):
    require(type(raw) is str and len(raw) <= 16384)
    doc = json.loads(raw)
    require(type(doc) is dict and doc.get("type") == table and type(doc.get("version")) is int
            and doc["version"] == 1 and encoded(doc) == raw)
    return doc


def _current(db, table):
    raw, = db.execute(f"SELECT doc FROM {table} WHERE key=?", (SCALAR,)).fetchone() or (None,)
    return _value(table, raw)


def _save(db, table, **fields):
    db.execute(f"INSERT OR REPLACE INTO {table} VALUES(?,?)", (SCALAR, _document(table, **fields)))


def witness(cfg):
    return cfg.path.parent / "pairs-published"


def _replace_witness(cfg, raw):
    """Only the holder of the store writer lock can stage a witness."""
    path = witness(cfg)
    staging = path.with_suffix(".next")
    try:
        # A kill may leave any prefix, even an empty file. Never promote it
        # or sweep unnamed temporary files belonging to unrelated writers.
        prior = policy.read(staging, 72, private=True)
    except FileNotFoundError:
        pass
    else:
        require(RETIRED.startswith(prior) or re.fullmatch(rb"(?:retired:)?[0-9a-f]{0,64}", prior))
        staging.unlink()
    policy.replace_file(path, raw, staging=staging)


def _manifest(db, cfg):
    """An independent digest prevents a restored database from reviving a retired epoch."""
    attempt = _current(db, "pair_attempt")
    manifest = _current(db, "pair_manifest")
    require("reading" not in manifest and attempt["state"] == "ready" and attempt["manifest"] == key(manifest))
    try:
        require(policy.read(witness(cfg), 64, private=True) == key(manifest).encode())
    except policy.Denied:
        raise ValueError("invalid publication witness") from None
    require(manifest["instance"] == database.instance(db) and manifest["contract"] == wire.CONTRACT
            and manifest["format"] == FORMAT)
    return manifest


def sealed(db, cfg):
    """The last commit of this store. It may be retired or belong to an earlier permit, so never serve it."""
    old = _current(db, "pair_manifest")
    seal = key(old).encode()
    require(policy.read(witness(cfg), 72, private=True) in (seal, RETIRED + seal))
    require(old["instance"] == database.instance(db) and old["contract"] == wire.CONTRACT and old["format"] == FORMAT)
    return old


def next_version(db, cfg, permit):
    """A failed refresh hides its version and loses none, so the same epoch goes on afterwards."""
    try:
        old = sealed(db, cfg)
        if (old["binding"] == permit.stamp and old["scope"] == permit.scope and
                type(old["serial"]) is int and 0 <= old["serial"] < wire.MAX_INTEGER
                and (old["serial"] or "reading" in old)
                and re.fullmatch("[a-f0-9]{32}", old["epoch"])):
            return old["epoch"], old["serial"] + 1
    except (ValueError, TypeError, KeyError, RecursionError, OSError, policy.Denied):
        pass
    return uuid.uuid4().hex, 1


def _retire(db, cfg):
    """Hide the previous observation, first beside the store and then in it."""
    try:
        seal = key(_current(db, "pair_manifest")).encode()
        if policy.read(witness(cfg), 72, private=True) != RETIRED + seal:
            require(policy.read(witness(cfg), 64, private=True) == seal)
            _replace_witness(cfg, RETIRED + seal)
    except (ValueError, TypeError, KeyError, RecursionError, OSError, sqlite3.Error, policy.Denied):
        witness(cfg).unlink(missing_ok=True)  # Nothing certain to go on from. The next publication starts an epoch.


def failed(db, cfg):
    _retire(db, cfg)
    with db:
        db.execute("BEGIN IMMEDIATE")
        _save(db, "pair_attempt", state="unavailable", at=now())


def starting(db, cfg, permit):
    """A cold reader has no completed board. Advertising progress never permits a snapshot."""
    _retire(db, cfg)
    with db:
        db.execute("BEGIN IMMEDIATE")
        _save(db, "pair_attempt", state="reading", binding=permit.stamp, at=now())


def reading(db, cfg, permit, instance, epoch, serial, checkpoint):
    """Save only verified facts. Preserve the sequence of actual publications."""
    from . import pairs_checkpoint

    require(checkpoint and "implementation" in checkpoint[0])
    fields = dict(format=FORMAT, contract=wire.CONTRACT, instance=instance, binding=permit.stamp,
                  scope=permit.scope, epoch=epoch, serial=serial-1, reading=checkpoint[0])
    fields["work"] = pairs_checkpoint._pin(fields, permit.work, checkpoint[0])
    _commit(db, cfg, fields, checkpoint, [])


def publish(db, cfg, permit, instance, payload, *, checkpoint=None):
    board = wire.decode(payload)
    require(board["scope"] == permit.scope)
    digest = hashlib.sha256(payload).hexdigest()
    parts = []
    for i, off in enumerate(range(0, len(payload), CHUNK)):
        data = b64encode(payload[off:off+CHUNK]).decode()
        parts.append((f"{digest}:{i:03}", _document("pair_fragment", digest=digest, index=i, data=data)))
    fields = dict(format=FORMAT, contract=wire.CONTRACT, instance=instance, binding=permit.stamp, scope=permit.scope,
                  epoch=board["epoch"], serial=board["version"], checked=board["checkedAtMs"], expires=board["expiresAtMs"],
                  work=board["workPin"], writer=board["writerPin"], size=len(payload), count=len(parts), digest=digest)
    if checkpoint:
        require("implementation" not in checkpoint[0])
        fields["checkpoint"] = checkpoint[0]
    return _commit(db, cfg, fields, checkpoint, parts)


def _commit(db, cfg, fields, checkpoint, parts):
    pending = "reading" in fields
    seal = key(dict(fields, type="pair_manifest", version=1))
    # A crash after the digest switch but before COMMIT withholds both cuts.
    # A reader must find the exact same witness again after closing SQLite.
    _replace_witness(cfg, (RETIRED if pending else b"") + seal.encode())
    with db:
        db.execute("BEGIN IMMEDIATE")
        require(fields["instance"] == database.instance(db))
        if checkpoint:
            from . import pairs_checkpoint
            pairs_checkpoint.save(db, checkpoint)
        db.execute("DELETE FROM pair_fragment")
        db.executemany("INSERT INTO pair_fragment VALUES(?,?)", parts)
        _save(db, "pair_manifest", **fields)
        if pending:
            _save(db, "pair_attempt", state="reading", binding=fields["binding"], at=now())
        else:
            _save(db, "pair_attempt", state="ready", at=now(), manifest=seal)
    return seal


def snapshot(db, cfg, permit):
    """One already open read transaction. Reject inconsistent or superfluous chunks."""
    require(db.in_transaction and database.version(db) == database.WRITER and database.has_pairs(db))
    m = _manifest(db, cfg)
    if m["binding"] != permit.stamp or m["scope"] != permit.scope:
        raise policy.Denied()
    size, count, digest = m["size"], m["count"], m["digest"]
    require(type(size) is int and 0 < size <= wire.MAX_BYTES and type(count) is int and
            count == (size + CHUNK - 1) // CHUNK and re.fullmatch("[0-9a-f]{64}", digest))
    chunks = []
    for i, (name, raw) in enumerate(db.execute("SELECT key,doc FROM pair_fragment ORDER BY key LIMIT ?", (MAX_PARTS+1,))):
        part = _value("pair_fragment", raw)
        require(i < count and name == f"{digest}:{i:03}" and part["digest"] == digest and
                type(part["index"]) is int and part["index"] == i and type(part["data"]) is str)
        chunk = b64decode(part["data"], validate=True)
        require(len(chunk) == min(CHUNK, size-i*CHUNK))
        chunks.append(chunk)
    payload = b"".join(chunks)
    require(len(payload) == size and hashlib.sha256(payload).hexdigest() == digest)
    board = wire.decode(payload)
    for field, name in (("version", "serial"), ("checkedAtMs", "checked"), ("expiresAtMs", "expires"),
                        ("workPin", "work"), ("writerPin", "writer"), ("scope", "scope"), ("epoch", "epoch")):
        require(board[field] == m[name])
    return board, payload, key(m)
