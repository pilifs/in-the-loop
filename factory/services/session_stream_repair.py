"""Disabled, single-stream custody recovery for a disposable Q174 owner. No capture or journal writes."""
from __future__ import annotations

from contextlib import closing
from dataclasses import asdict, dataclass
from hashlib import sha256
import json
import os
import re
from pathlib import Path
import sqlite3

import artifacts
import capture_store
import trace_cut
from factory.base.refs import JOURNAL, LINE, WriterError, encoded, key
from factory.landing.commit_writer import Authority
from factory.services import session_events, session_owner as owners
from factory.services.session_capture import Scanner
from factory.services.session_redaction import Seal
from factory.services.session_sources import stamp

LIMIT = 4 << 20


def need(condition, reason):
    if not condition:
        raise owners.Refused(reason)


def _isolated(owner):
    top = owners._place(owner.top)
    need(owner._lease is not None and not owner._lease.closed, "missing-lease")
    need(os.environ.get("ITL_UNDER_TEST") == "1" and os.environ.get("ITL_HOOKS") == "off"
         and os.environ.get("ITL_LANDING_RELAY") == "off"
         and Path.home() == top / "home" and artifacts.home() == top / "archive"
         and artifacts.cache_home() == top / "list-cache"
         and os.environ.get("ITL_ORIGINALS_STORE") == "dir:" + str(top / "store"),
         "requires-disposable-owner")
    owners._private(top)
    owner.alive()


def _authority(owner):
    state = owner.current()
    return key([owner.repo, owner.policies, Scanner(state.policy).fingerprint(),
                sorted(state.withdrawn), sorted(state.published), sorted(owner.providers.excluded)])


def _rows(db):
    """Logical SQLite witness. Include bindings, outstanding work, outbox order and raw chain links."""
    digest = sha256()
    tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    known = {"names", "inputs", "active", "originals", "sealed", "owed", "attempts", "preparations", "outbox"}
    need(tables <= known | {"owner"}, "unknown-custody")
    for table in sorted(tables - {"owner"}):
        digest.update(encoded(table).encode())
        query = "SELECT * FROM inputs ORDER BY name" if table == "inputs" else f"SELECT rowid,* FROM {table} ORDER BY rowid"
        for row in db.execute(query):
            values = [dict(length=len(v), digest=sha256(v).hexdigest()) if type(v) is bytes else v for v in row]
            digest.update(encoded(values).encode())
    # Generation and lease necessarily change across a cold reopen.
    identity = db.execute("SELECT repo,workspace,schema,seq,position FROM owner WHERE one=1").fetchone()
    digest.update(encoded(list(identity)).encode())
    return digest.hexdigest()


@dataclass(frozen=True, repr=False)
class Evidence:
    """Kept by the protected fixture separately from the snapshot and the mutable provider."""
    repo: str
    stream: str
    generation: int
    previous: str
    cut: str
    start: int
    end: int
    original: str
    descriptor: str
    prefix: dict
    policy: str
    custody: str

    def pin(self, snapshot):
        return key(["stream-repair", 1, snapshot, asdict(self)])

    def summary(self):
        return dict(start=self.start, end=self.end, missingBytes=self.end-self.start,
                    firstEvent=self.prefix["seq"]-1, lastEvent=self.prefix["seq"], generation=self.generation)


def _snapshot(owner, snapshot):
    need(isinstance(snapshot, (list, tuple)) and len(snapshot) == 2, "wrong-snapshot")
    folder, name = snapshot
    need(isinstance(folder, (str, Path)) and isinstance(name, str)
         and re.fullmatch("[0-9a-f]{64}", name), "wrong-snapshot")
    try:
        folder = Path(folder)
        need(folder.parent == owner.top.parent and folder.resolve() == folder, "wrong-snapshot")
    except (OSError, RuntimeError, ValueError):
        raise owners.Refused("wrong-snapshot") from None
    owners._private(folder)
    return folder, name


def missing(owner, snapshot):
    """Read the missing byte and event range without relying on the survival of any supplement."""
    with owner.lock:
        _isolated(owner)
        need(owner.paused, "requires-paused-restore")
        folder, name = _snapshot(owner, snapshot)
        _, manifest, _ = owners._chain([(folder, name)])
        boundary = manifest["boundary"]
        prefix = owner.journal.read()
        need(boundary["repo"] == owner.repo and owners.extends(boundary["journal"], prefix), "wrong-journal")
        after = owner.inspect()["journal"]["after"]
        tail = list(prefix.view.events.values())[boundary["journal"]["seq"]:]
        need([event["kind"] for event in tail] == ["CutObserved", "CutSealed"]
             and [event["id"] for event in tail] == after, "unsupported-range")
        new = prefix.view.cut(after[1])
        need(new.get("previous") and new["observation"] == after[0], "missing-predecessor")
        old = owner.lookup(new["previous"])
        need(old.stream == new["stream"] and old.generation == new["generation"]
             and old.boundary < new["boundary"], "different-stream")
        owner.alive()
        return dict(start=old.boundary, end=new["boundary"], missingBytes=new["boundary"]-old.boundary,
                    firstEvent=prefix.seq-1, lastEvent=prefix.seq, generation=old.generation)


def retain(owner, cut):
    """Exercise only. Retain an actual suffix and a witness while its original owner still has it."""
    with owner.lock:
        _isolated(owner)
        owner.guard()
        seal = owner.lookup(cut)
        previous = owner.lookup(seal.previous)
        held = owner.db.execute("SELECT * FROM sealed WHERE cut=?", (cut,)).fetchone()
        source = owner.db.execute("SELECT * FROM inputs WHERE cut=?", (cut,)).fetchone()
        need(source and source["name"] == held["name"] and source["size"] == seal.boundary,
             "incomplete-source")
        row = owner.db.execute("SELECT * FROM originals WHERE name=? AND digest=?",
                               (held["name"], source["digest"])).fetchone()
        need(row and row["prior"] and len(row["suffix"]) == seal.boundary - previous.boundary
             and 0 < seal.boundary <= LIMIT and owner._covered(held["name"], source["digest"]),
             "unverified-original")
        prefix = owner.journal.read()
        need(prefix.view.heads.get(seal.stream) == cut, "different-head")
        evidence = Evidence(owner.repo, seal.stream, seal.generation, previous.cut, cut, previous.boundary,
                            seal.boundary, source["digest"], held["descriptor"], owners.position(prefix),
                            _authority(owner), _rows(owner.db))
        return evidence, row["suffix"]


def _original(db, name, expected, size):
    current = db.execute("SELECT rowid,* FROM originals WHERE name=? AND digest=?", (name, expected)).fetchone()
    need(current and current["size"] == size, "missing-prior-original")
    prior, pieces = current["rowid"], []
    while True:
        pieces.append(current["suffix"])
        size -= len(current["suffix"])
        need(size >= 0, "wrong-prior-length")
        if current["prior"] is None:
            break
        current = db.execute("SELECT rowid,* FROM originals WHERE rowid=? AND name=? AND rowid<?",
                             (current["prior"], name, current["rowid"])).fetchone()
        need(current and current["size"] == size, "broken-original-chain")
    body = b"".join(reversed(pieces))
    need(not size and sha256(body).hexdigest() == expected, "wrong-prior-original")
    return prior, body


def _source(owner, name, evidence, raw, identity):
    item = owner.providers.list().get(name)
    need(item and not item.restricted, "missing-source")
    version = stamp(item.path)
    need(list(version[:2]) == identity and version[2] >= evidence.end, "source-replaced")
    with item.path.open("rb") as stream:
        # Later bytes are not part of this cut, even if already present when restoring.
        need(stream.read(evidence.end) == raw and stamp(item.path) == version, "source-diverged")


def _range(owner, boundary, prefix, e):
    need(owner.repo == e.repo == boundary["repo"] and owner.generation > boundary["generation"],
         "wrong-owner")
    need(owners.position(prefix) == e.prefix and owners.extends(boundary["journal"], prefix), "wrong-journal")
    tail = list(prefix.view.events.values())[boundary["journal"]["seq"]:]
    need([row["kind"] for row in tail] == ["CutObserved", "CutSealed"], "unsupported-range")
    seal = Seal(**prefix.view.cut(e.cut))
    old = owner.lookup(e.previous)
    need([row["id"] for row in tail] == [seal.observation, seal.cut] and prefix.view.heads[e.stream] == e.cut
         and seal.previous == old.cut and old.stream == seal.stream == e.stream
         and old.generation == seal.generation == e.generation and old.session == seal.session
         and old.boundary == e.start and seal.boundary == e.end and 0 < e.start < e.end <= LIMIT
         and old.decisions == seal.decisions == owner.current().policy.edition
         and old.normalizer == seal.normalizer and old.redaction == seal.redaction, "different-stream")
    try:
        owner._allowed(seal, owner.current())
    except session_events.Gap:
        raise owners.Refused("prior-denial") from None
    return seal, tail


def _descriptor(owner, folder, files, previous, seal, e, raw):
    store = owner.store
    state_file = store.stream(e.stream) / "state.json"
    relative = str(state_file.relative_to(owner.top))
    need(relative in files and owners._digest(state_file) == files[relative], "different-cursor")
    cursor = json.loads(state_file.read_bytes())
    need(cursor["checkpointSha256"] == capture_store.checkpoint_digest(cursor)
         and cursor["sourceBytes"] == e.end and cursor["sourceSha256"] == e.original
         and cursor["pendingSourceBytes"] == 0 and cursor["cutId"] == e.descriptor
         and cursor["generation"] == previous["generation"] and cursor["sha256"] == seal.digest,
         "different-cursor")
    args = previous["session"], seal.digest, e.descriptor
    held = capture_store.CaptureStore(folder / "archive/trace-cuts").restore(*args, return_plain=False)
    restored = store.restore(*args, return_plain=False)
    need(held and held == restored, "missing-descriptor")
    cut = held[0]
    need((cut["sourceEnd"], cut["generation"], cut["bytes"], cut["stream"], cut["scanner"]) ==
         (e.end, previous["generation"], seal.length, e.stream, previous["scanner"]),
         "different-descriptor")
    scanner = Scanner(owner.current().policy)
    marker = key(scanner.id_of("public-ip", "capture-marker-namespace"))
    need(cut["scanner"] == scanner.fingerprint() and cut["normalizer"] == capture_store.NORMALIZER
         and cut["policySelection"] == capture_store.policy_selection(scanner, marker), "different-policy")
    normalized, offsets, safe, parser, unknown = capture_store.normalize_suffix(raw)
    need(offsets and offsets[-1] == len(raw) and safe == len(offsets) and not any(unknown.values())
         and encoded(parser) == encoded(cursor["parser"]), "incomplete-records")
    rendered = b"".join(scanner(trace_cut.serialize(row)) for row in normalized if row is not None)
    need(len(rendered) == seal.length and sha256(rendered).hexdigest() == seal.digest, "wrong-rendition")
    return cursor["sourceIdentity"]


def _store(owner, previous, seal, events, prior, suffix, e):
    db = owner.db
    db.execute("INSERT INTO originals VALUES(?,?,?,?,?)", (previous["name"], e.end, e.original, prior, suffix))
    db.execute("INSERT INTO sealed VALUES(?,?,?,?,?,?,?,?)",
               (e.cut, previous["name"], e.descriptor, previous["session"], e.stream, encoded(asdict(seal)),
                previous["scanner"], previous["generation"]))
    updated = db.execute("UPDATE inputs SET size=?, digest=?, cut=? WHERE name=? AND cut=?",
                         (e.end, e.original, e.cut, previous["name"], e.previous))
    need(updated.rowcount == 1, "wrong-original-input")
    # Already in the independently verified journal. Never enqueue these as new observations.
    db.executemany("INSERT INTO outbox VALUES(?,?,1)", [(row["id"], encoded(row)) for row in events])
    updated = db.execute("UPDATE owner SET seq=?,position=? WHERE one=1 AND generation=?",
                         (e.prefix["seq"], encoded(e.prefix), owner.generation))
    need(updated.rowcount == 1, "owner-changed")


def _check_git(owner, boundary, view):
    if boundary["git"]:
        authority = Authority(owner.workspace)
        need({name:authority.ref(name) for name in (JOURNAL, LINE)} == boundary["git"], "git-moved")
        for revision in view.bindings:
            binding = view.required(revision)
            receipt, _ = authority.read(binding["landing"])
            row = owner.db.execute("SELECT * FROM preparations WHERE revision=?", (revision,)).fetchone()
            need(row and receipt["repository"] == owner.repo and receipt["after"] == binding["line"]
                 and authority.ancestor(binding["landing"], boundary["git"][JOURNAL])
                 and authority.ancestor(revision, binding["line"])
                 and json.loads(row["details"])["pins"] == binding["pins"], "unverified-binding")
    else:
        need(not view.bindings, "missing-git")


def repair(owner, snapshot, evidence, suffix, *, pin):
    """The existing restore has already run. A separate, ordinary establish is still mandatory."""
    with owner.lock:
        _isolated(owner)
        need(owner.paused and not owner.db.in_transaction, "requires-paused-restore")
        folder, name = _snapshot(owner, snapshot)
        need(type(evidence) is Evidence and type(evidence.start) is int and type(evidence.end) is int
             and type(evidence.generation) is int, "wrong-repair-pin")
        try:
            need(evidence.pin(name) == pin, "wrong-repair-pin")
            need(0 < evidence.start < evidence.end <= LIMIT and type(suffix) is bytes
                 and len(suffix) == evidence.end - evidence.start, "missing-protected-suffix")
            return _checked(owner, folder, name, evidence, suffix)
        except (owners.Fenced, owners.Refused):
            raise
        except (WriterError, OSError, KeyError, ValueError, TypeError):
            raise owners.Refused("incomplete-evidence") from None


def _checked(owner, folder, name, evidence, suffix):
    """Translate the owner's SQL generation trigger before general storage errors."""
    try:
        return owner._ours(_recover, owner, folder, name, evidence, suffix)
    except sqlite3.Error:
        raise owners.Refused("incomplete-evidence") from None


def _prefix(owner):
    prefix = owner.journal.read()
    owners._history(owner.db, owner.policies, owner.current, prefix.view)
    return prefix


def _recover(owner, folder, name, e, suffix):
    _, manifest, _ = owners._chain([(folder, name)])
    boundary = manifest["boundary"]
    files = {path:digest for path, _, digest in manifest["files"]}
    owners._check(folder)
    with closing(owners._connect(folder / "custody.sqlite", readonly=True)) as original:
        baseline = _rows(original)
        previous = original.execute("SELECT * FROM sealed WHERE cut=?", (e.previous,)).fetchone()
        need(previous and previous["stream"] == e.stream, "wrong-prior")
        item = original.execute("SELECT * FROM inputs WHERE cut=?", (e.previous,)).fetchone()
        need(item and item["size"] == e.start and item["name"] == previous["name"], "wrong-input")
        prior, raw = _original(original, item["name"], item["digest"], e.start)
    raw += suffix
    need(sha256(raw).hexdigest() == e.original, "protected-bytes-differ")
    db = owner.db
    with db:
        db.execute("BEGIN IMMEDIATE")
        owner.alive()
        current = _rows(db)
        need(current in (baseline, e.custody), "custody-drift")
        need(_authority(owner) == e.policy, "authority-changed")
        prefix = _prefix(owner)
        seal, events = _range(owner, boundary, prefix, e)
        identity = _descriptor(owner, folder, files, previous, seal, e, raw)
        _source(owner, item["name"], e, raw, identity)
        _check_git(owner, boundary, prefix.view)
        report = owner.inspect()
        expected = [] if current == e.custody else [row["id"] for row in events]
        journal = report["journal"]
        need(journal["after"] == expected and not any(journal[k] for k in
             ("unsent", "lost", "reordered", "conflicting", "acknowledged", "adopted")), "journal-incomplete")
        need(not any(report["cuts"][k] for k in ("missing", "unnamed", "damaged")), "missing-dependency")
        if current == baseline:
            owner.fault("before-repair")
            owner.alive()
            _store(owner, previous, seal, events, prior, suffix, e)
            owner.fault("before-repair-commit")
        need(_rows(db) == e.custody, "incomplete-restoration")
        owner.verify(e.cut)
        _source(owner, item["name"], e, raw, identity)
        _check_git(owner, boundary, prefix.view)
        latest = owner.journal.read()
        need(_authority(owner) == e.policy and latest.head == prefix.head
             and owners.position(latest) == e.prefix, "boundary-moved")
        cursor = owner.store.stream(e.stream) / "state.json"
        need(owners._digest(cursor) == files[str(cursor.relative_to(owner.top))], "cursor-moved")
        owner.alive()
    if current == baseline:
        owner.fault("after-repair")
    return dict(e.summary(), restored=current == baseline, paused=True)
