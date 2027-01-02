"""Disposable SQLite projection of a complete set of authorized, invented readings.

The host supplies the entire current selection on every refresh. A missing reading never
licenses reuse of an old answer. No discovery, dispatch, retention or permission decisions.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from hashlib import sha256
import json
import re
import sqlite3

if __package__:
    from . import itl_antigravity, itl_jsonl
    from .itl_attempts import compare_attempts
    from .itl_lineage import Thread, read_thread, reconcile
    from .itl_session_sources import Selection
    from .itl_responses import responses
    from .itl_session_types import is_handle
else:
    import itl_antigravity
    import itl_jsonl
    from itl_attempts import compare_attempts
    from itl_lineage import Thread, read_thread, reconcile
    from itl_session_sources import Selection
    from itl_responses import responses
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


@dataclass(frozen=True)
class _Member:
    thread: Thread
    body: str = field(repr=False)

    @property
    def stream(self):
        return self.thread.stream


def family(root: tuple[Thread, bytes], *children: tuple[Thread, bytes]) -> tuple[_Member, ...]:
    """Reconcile one supplied family and check response evidence against each exact cut.

    Return separate, immutable source projections for refresh and pin. The input bytes
    are discarded. Copied rows remain positions in the fork but supply no new facts.
    """
    pairs = (root, *children)
    result = reconcile(*(thread for thread, _ in pairs))
    if len(result["cuts"]) > 1 and root[0]._reading.pending_bytes:
        raise itl_jsonl.ReadGap("uncertain-parent")
    gaps = {key: [] for key in result["cuts"]}
    for key, row, why in result["gaps"]:
        gaps[key].append((row, why))
    members = {}
    for thread, data in pairs:
        accounting = responses(thread, data)
        cursor = thread._reading
        body = _json(dict(
            stream=thread.stream, generation=cursor.generation, policy=cursor.policy, decoder=cursor.decoder,
            offset=cursor.offset, sha256=cursor.sha256, pending_bytes=cursor.pending_bytes,
            snapshot=asdict(thread.snapshot), accounting=accounting,
            lineage=dict(thread=thread.thread, kind=thread.kind, cut=thread.cut, parent=thread.parent,
                         parent_cut=thread.parent_cut, copied=thread.copied, gaps=gaps[thread.thread])))
        # S2 identifies a cut by the complete prefix. Two different pending lengths
        # still describe different current views. Never let iteration order choose one.
        if thread.thread in members and members[thread.thread].body != body:
            raise itl_jsonl.ReadGap("conflicting-thread")
        members[thread.thread] = _Member(thread, body)
    return tuple(members.values())


def _source(reading):
    # Project public metadata only. In particular, omit the JSONL decoder's private resume state.
    if type(reading) is _Member:
        return sha256(reading.body.encode()).hexdigest(), reading.body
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
    roots, children, threads = {}, {}, {}
    for reading in readings:
        if type(reading) is _Member:
            thread = reading.thread
            if thread.thread in threads:
                raise itl_jsonl.ReadGap("conflicting-thread")
            threads[thread.thread] = thread
            if thread.kind == "root":
                roots[thread.cut] = thread
            else:
                children.setdefault(thread.parent_cut, []).append(thread)
        record = _source(reading)
        if reading.stream in sources:
            raise ValueError("ambiguous stream selection")
        sources[reading.stream] = record
    # Callers can select or combine members from separate reads. Recheck the
    # resulting relationships before replacing even one source in the database.
    for cut, group in children.items():
        if cut not in roots:
            raise itl_jsonl.ReadGap("missing-parent")
        # A cut covers the complete prefix only. A newer partial tail with the
        # same digest cannot serve as a parent under read_thread's contract.
        if roots[cut]._reading.pending_bytes:
            raise itl_jsonl.ReadGap("uncertain-parent")
        reconcile(roots[cut], *group)
    for commit in commits:
        if type(commit) is not Commit or commit.oid in objects:
            raise ValueError("invalid or duplicate commit")
        objects[commit.oid] = (commit.tree, _json(commit.parents))
        links.update((commit.oid, key) for key in commit.makers)
    return sources, objects, links, threads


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


def _projections(db, projections):
    """Replace auxiliary views in the same transaction, including explicit omissions."""
    db.execute("CREATE TABLE IF NOT EXISTS projections(name TEXT PRIMARY KEY, body TEXT NOT NULL)")
    old = dict(db.execute("SELECT name, body FROM projections"))
    db.executemany("DELETE FROM projections WHERE name=?", [(k,) for k in old.keys() - projections.keys()])
    for name, value in projections.items():
        body = _json(value)
        if old.get(name) != body:
            db.execute("INSERT OR REPLACE INTO projections VALUES (?, ?)", (name, body))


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
    view = dict(sources=sources, commits=commits)
    for key, body in db.execute("SELECT name, body FROM projections"):
        view[key] = json.loads(body)
    return view


def refresh(db: sqlite3.Connection, readings, commits=(), *, unavailable=(),
            launcher: bytes | None = None, bindings=(), reports=()) -> dict:
    """Use an idle, dedicated SQLite connection and trusted results of the Core readers.

    Supply every approved source and commit again, including any remaining explicit bindings.
    Omitting a previous binding withdraws it. Name unavailable streams by opaque handle only.
    Supply the full frozen launcher bytes again, with current claims and pinned reports.
    Return the new view after committing its facts and positions together, or raise on failure.
    """
    return _refresh(db, readings, commits, unavailable, launcher, bindings, reports, {})


def refresh_selection(db: sqlite3.Connection, selection: Selection, inputs: dict, commits=(), *,
                      policy: str, databases=None, launcher=None, bindings=(), reports=()) -> dict:
    """Project only the roots of a complete, trusted discovery result.

    Map each selected stream to (native session ID, frozen file bytes). For each agy
    companion, supply the independently approved SQLite image in databases by stream.
    Never reopen a path or promote a hint to authority. Keep selection for the next scan,
    even after a ReadGap. Helpers require separate authorization outside root discovery.
    """
    if type(selection) is not Selection:
        raise ValueError("expected a source selection")
    if not selection.complete or selection.missing:
        raise itl_jsonl.ReadGap("incomplete-selection")
    databases = {} if databases is None else databases
    streams = {root.stream for root in selection.roots}
    companions = {root.stream for root in selection.roots if root.client == "agy"}
    if (type(inputs) is not dict or inputs.keys() != streams or len(streams) != len(selection.roots)
            or type(databases) is not dict or databases.keys() != companions):
        raise itl_jsonl.ReadGap("different-selection")

    members = []
    for root in selection.roots:
        item = inputs[root.stream]
        if type(item) is not tuple or len(item) != 2 or type(item[1]) is not bytes:
            raise ValueError("expected a session and immutable source bytes")
        name, data = item
        if len(data) != root.size or sha256(data).hexdigest() != root.sha256:
            raise itl_jsonl.ReadGap("changed-input")
        scope = dict(stream=root.source, generation=root.generation, policy=policy)
        if root.client == "agy":
            reading = itl_antigravity.antigravity(name, databases[root.stream], data, **scope)
            members.append(reading)
        else:
            thread = read_thread(root.client, name, data, **scope)
            reading = thread._reading
            members.extend(family((thread, data)))
        if (reading.stream != root.stream or reading.snapshot.session != root.session
                or reading.policy != root.policy or reading.snapshot.client != root.client):
            raise itl_jsonl.ReadGap("different-selection")

    reports = tuple(reports)
    sessions = {root.session for root in selection.roots}
    if any(type(r) is not dict or not is_handle(r.get("session")) or r["session"] not in sessions
           for r in reports):
        raise itl_jsonl.ReadGap("unselected-report")
    return _refresh(db, members, commits, (), launcher, bindings, reports, {"selection": asdict(selection)})


def _refresh(db, readings, commits, unavailable, launcher, bindings, reports, projections):
    if db.in_transaction:
        raise ValueError("expected an idle index connection")
    sources, objects, links, threads = _inputs(readings, commits, unavailable)
    if launcher is None:
        if tuple(bindings) or tuple(reports):
            raise ValueError("expected a launcher cut")
    else:
        # Never accept a comparison made against another set of threads.
        current = [threads[key] for key in sorted(threads)]
        reports = list(reports)
        if all(type(r) is dict and is_handle(r.get("session")) for r in reports):
            reports.sort(key=lambda r: r["session"])
        projections["launcher"] = compare_attempts(launcher, current, bindings=bindings, reports=reports)
    db.execute("BEGIN IMMEDIATE")
    try:
        db.execute("CREATE TABLE IF NOT EXISTS sources(stream TEXT PRIMARY KEY, pin TEXT UNIQUE, body TEXT)")
        db.execute("CREATE TABLE IF NOT EXISTS commits(oid TEXT PRIMARY KEY, tree TEXT, parents TEXT)")
        db.execute("CREATE TABLE IF NOT EXISTS makers(oid TEXT, pin TEXT, PRIMARY KEY(oid, pin))")
        _update(db, sources, objects, links)
        _projections(db, projections)
        view = _answer(db)
        db.execute("COMMIT")
    except BaseException:
        if db.in_transaction:
            db.execute("ROLLBACK")
        raise
    return view
