"""Private, disposable observations and durable local review numbers. No publication gate imports this."""
from __future__ import annotations

from collections import defaultdict
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import stat

import held_results

STATES = {"warning", "masked", "error", "reviewed", "approved", "check", "unresolved", "restoration eligible",
          "published", "withdrawn", "unpublished", "resealed", "withheld", "unknown", "open", "historical", "not checked",
          "seen", "snoozed", "reopened"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS coverage(
    scope TEXT PRIMARY KEY, at TEXT NOT NULL, targets INTEGER, omissions TEXT, stamp TEXT, cold INTEGER);
CREATE TABLE IF NOT EXISTS items(
    id INTEGER PRIMARY KEY, namespace TEXT, kind TEXT, identity TEXT, marker TEXT,
    first TEXT, last TEXT, facts TEXT, version INTEGER DEFAULT 0,
    UNIQUE(namespace,kind,identity));
CREATE INDEX IF NOT EXISTS by_marker ON items(marker);
CREATE INDEX IF NOT EXISTS by_kind ON items(kind);
CREATE TABLE IF NOT EXISTS targets(
    id INTEGER PRIMARY KEY, scope TEXT, session TEXT, locator TEXT, source TEXT, digest TEXT,
    current INTEGER, delivery TEXT, served TEXT, UNIQUE(scope,session,source,digest));
CREATE INDEX IF NOT EXISTS by_session ON targets(session,digest);
CREATE TABLE IF NOT EXISTS links(
    target INTEGER REFERENCES targets(id), item INTEGER REFERENCES items(id), observed TEXT, policy TEXT,
    PRIMARY KEY(target,item,observed));
CREATE INDEX IF NOT EXISTS by_item ON links(item,target);
PRAGMA user_version=1;
"""


class Missing(Exception):
    """A lookup failed without disclosing its input."""


def _actions(db):
    # Part 2 databases remain readable before the first action. No alteration to the observed items table.
    db.execute("""CREATE TABLE IF NOT EXISTS actions(
        id TEXT PRIMARY KEY, verb TEXT, inverse TEXT, request TEXT, at TEXT, actor INTEGER)""")
    db.execute("""CREATE TABLE IF NOT EXISTS action_items(
        action TEXT REFERENCES actions(id), item INTEGER REFERENCES items(id), expected INTEGER,
        before TEXT, after TEXT, PRIMARY KEY(action,item))""")
    db.execute("CREATE INDEX IF NOT EXISTS history ON action_items(item,expected)")
    db.execute("CREATE TABLE IF NOT EXISTS counter(slot INTEGER PRIMARY KEY, last INTEGER)")
    db.execute("CREATE TABLE IF NOT EXISTS signals(item INTEGER PRIMARY KEY REFERENCES items(id), facts TEXT)")
    db.execute("""CREATE TABLE IF NOT EXISTS attention(
        item INTEGER PRIMARY KEY REFERENCES items(id), state TEXT, reminder TEXT, urgent INTEGER)""")


def schedule(db, item):
    row = db.execute("SELECT state,reminder,urgent FROM attention WHERE item=?", (item,)).fetchone()
    return tuple(row) if row else ("open", None, False)


def _history(db, item):
    changes = []
    for row in db.execute("""SELECT a.id,a.at,a.verb,a.inverse,m.before,m.after FROM action_items m
                             JOIN actions a ON m.action=a.id WHERE m.item=? ORDER BY m.expected DESC""", (item,)):
        if (not re.fullmatch(r"A[1-9][0-9]{0,22}", row["id"]) or row["verb"] not in ("undo", "seen", "reopen", "snooze")
                or row["inverse"] and not re.fullmatch(r"A[1-9][0-9]{0,22}", row["inverse"])):
            raise ValueError("invalid action")
        changes.append(dict(id=row["id"], at=datetime.fromisoformat(row["at"]).isoformat(), action=row["verb"],
                            undoOf=row["inverse"], before=_setting(json.loads(row["before"])),
                            after=_setting(json.loads(row["after"]))))
    return changes


def _setting(setting):
    mode, reminder, urgent = setting
    if mode not in ("open", "reopened", "seen", "snoozed") or bool(reminder) != (mode == "snoozed"):
        raise ValueError("invalid schedule")
    return dict(attention=mode, reminder=datetime.strptime(reminder, "%Y-%m-%d").date().isoformat() if reminder else None,  # noqa: DTZ007  Only its day is read.
                newEvidence=bool(urgent))


def _signals(db, item, facts, previous, lost):
    """Only compare what was checked. A new scope or a longer copy says nothing about an earlier decision."""
    current = {key: facts[key] for key in ("policy", "observed", "delivery")}
    if facts["historical"] and previous:
        for key in ("observed", "policy"):
            current[key] = previous[key]
    current["missing"] = bool(not facts["available"] and (lost or previous.get("missing")))
    if previous == current:
        return False
    db.execute("INSERT OR REPLACE INTO signals VALUES(?,?)", (item, json.dumps(current)))
    if previous and (current["policy"] != previous["policy"] or
                     (set(current["observed"]) - set(previous["observed"])) & {"error", "warning"} or
                     (set(current["delivery"]) - set(previous["delivery"])) & {"published", "resealed", "withdrawn", "withheld"} or
                     (current["missing"] and not previous.get("missing"))):
        db.execute("UPDATE attention SET urgent=1 WHERE item=?", (item,))
    return True


def now():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def file(root, state=None):
    if state is None:
        state = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "llm-traces"
    return state / "review" / (digest(held_results.repository(root)) + ".sqlite")


def scope(root):
    return digest(str(Path(root).resolve()))


def stamp(root, path):
    """A cheap warning for drift since refresh. Only the policy process judges decisions."""
    stamps = []
    for source in (root / "llm-dlc/allowlist.json", root / "llm-dlc/reviewed-findings.json",
                   path.parent.parent / "facts/publications.jsonl"):
        try:
            st = source.stat()
            stamps.append((st.st_dev, st.st_ino, st.st_ctime_ns, st.st_size))
        except FileNotFoundError:
            stamps.append(None)
    return digest(str(stamps))


@contextmanager
def connect(path, *, write=False, create=False):
    """Readers never create an empty index or upgrade an unfamiliar file."""
    if create:
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        try:
            os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
        except FileExistsError:
            pass
    st = path.lstat()
    if not stat.S_ISREG(st.st_mode) or st.st_uid != os.getuid() or st.st_mode & 0o077:
        raise Missing("Private review file unavailable.")
    writable = write or create
    db = sqlite3.connect(path.as_uri() + ("?mode=rw" if writable else "?mode=ro"), uri=True, timeout=5 if writable else 0.2)
    try:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA foreign_keys=ON")
        if writable:
            db.execute("PRAGMA secure_delete=ON")
        with db:
            db.execute("BEGIN IMMEDIATE" if writable else "BEGIN")
            # Concurrent first refreshes must inspect schema and version in the same transaction.
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version == 0 and not db.execute("SELECT 1 FROM sqlite_schema").fetchone():
                if not create:
                    raise FileNotFoundError
                for statement in SCHEMA.split(";"):
                    if statement.strip():
                        db.execute(statement)
            elif version != 1:
                raise Missing("Unsupported review index. Use a compatible reader.")
            if writable:
                _actions(db)
            yield db
    finally:
        db.close()


@dataclass(frozen=True)
class Target:
    session: str             # digest of the entire session ID
    locator: str | None      # exact session ID for targeted reads, omitted for holds
    source: str              # log, transcript key digest, or metadata role
    digest: str              # exact bytes observed


@dataclass(frozen=True)
class Hit:
    kind: str
    identity: str            # keyed full name, or unresolved marker prefix
    marker: str | None
    observed: str
    policy: str


def _summary(rows, workspace):
    current = [r for r in rows if r["current"] and r["scope"] == workspace]
    older = [r for r in rows if r["current"] and r["scope"] != workspace and r["policy"] == "check"]
    return dict(observed=sorted({r["observed"] for r in current or rows}),
                policy=sorted({r["policy"] for r in current}) or ["not checked"],
                earlierCheck=max((r["at"] for r in older), default=None) if not current else None,
                everObserved=sorted({r["observed"] for r in rows}),
                delivery=sorted({r["delivery"] for r in rows}),
                sessions=len({r["session"] for r in rows}),
                snapshots=len({(r["session"], r["digest"]) for r in rows if r["source"].startswith(("log", "transcript"))}),
                targets=len({r["id"] for r in rows}),
                available=len({r["id"] for r in current if r["locator"]
                               and r["delivery"] not in ("withdrawn", "withheld")}),
                historical=not current)


def replace(db, workspace, namespace, at, observations, omissions, stamp, cold, deliveries, private, missing=()):
    """One transaction owns the new view. Keep links to evidence outside this refresh's scope."""
    db.execute("UPDATE targets SET current=0 WHERE scope=?", (workspace,))
    for sid in private:
        db.execute("UPDATE targets SET locator=NULL WHERE session=?", (sid,))
    for (sid, named), (status, served) in deliveries.items():
        db.execute("UPDATE targets SET delivery=?,served=? WHERE session=? AND digest=? AND source IN ('log','transcript')",
                   (status, served, sid, named))
    ids = {}
    ambiguous = {(h.kind, h.marker) for _, hits in observations for h in hits if h.policy == "unresolved"}
    for target, hits in observations:
        delivery, served = deliveries.get((target.session, target.digest), ("unknown", None)) \
            if target.source in ("log", "transcript") else ("unknown", None)
        tid, = db.execute("""INSERT INTO targets(scope,session,locator,source,digest,current,delivery,served)
            VALUES(?,?,?,?,?,1,?,?) ON CONFLICT(scope,session,source,digest) DO UPDATE SET
            current=1,locator=excluded.locator,
            delivery=CASE WHEN excluded.delivery='unknown' THEN delivery ELSE excluded.delivery END,
            served=CASE WHEN excluded.delivery='unknown' THEN served ELSE excluded.served END RETURNING id""",
            (workspace, target.session, target.locator, target.source, target.digest, delivery, served)).fetchone()
        db.execute("DELETE FROM links WHERE target=?", (tid,))
        for hit in hits:
            key = (hit.kind, hit.identity)
            if key not in ids:
                if hit.marker and hit.identity != hit.marker and (hit.kind, hit.marker) not in ambiguous:
                    # Keep an unresolved item's number when its exact identity becomes known.
                    db.execute("""UPDATE OR IGNORE items SET identity=? WHERE namespace=? AND kind=? AND identity=?
                                  AND NOT EXISTS (SELECT 1 FROM items WHERE namespace=? AND kind=? AND marker=? AND identity!=marker)""",
                               (hit.identity, namespace, hit.kind, hit.marker, namespace, hit.kind, hit.marker))
                ids[key], = db.execute("""INSERT INTO items(namespace,kind,identity,marker,first,last)
                    VALUES(?,?,?,?,?,?) ON CONFLICT(namespace,kind,identity) DO UPDATE SET last=excluded.last RETURNING id""",
                    (namespace, hit.kind, hit.identity, hit.marker, at, at)).fetchone()
            db.execute("INSERT OR REPLACE INTO links VALUES(?,?,?,?)", (tid, ids[key], hit.observed, hit.policy))

    grouped = defaultdict(list)
    for row in db.execute("""SELECT t.*,l.item,l.observed,l.policy,c.at FROM links l JOIN targets t ON t.id=l.target
                             LEFT JOIN coverage c ON c.scope=t.scope"""):
        grouped[row["item"]].append(row)
    signals = {n: json.loads(raw) for n, raw in db.execute("SELECT item,facts FROM signals")}
    for item in db.execute("SELECT id,facts FROM items"):
        rows = grouped[item["id"]]
        facts = _summary(rows, workspace) if rows else dict(json.loads(item["facts"]), available=0,
                                                          historical=True, policy=["not checked"], earlierCheck=None)
        result = json.dumps(facts, sort_keys=True)
        lost = any(r["scope"] == workspace and (r["session"], r["digest"]) in missing for r in rows)
        changed = _signals(db, item["id"], facts, signals.get(item["id"], {}), lost)
        if changed or result != item["facts"]:
            db.execute("UPDATE items SET facts=?,version=version+? WHERE id=?", (result, int(changed), item["id"]))
    db.execute("INSERT OR REPLACE INTO coverage VALUES(?,?,?,?,?,?)",
               (workspace, at, len(observations), json.dumps(omissions), stamp, cold))
    return len(set(ids.values()))


def resolve(db, word):
    if re.fullmatch(r"[Rr][1-9][0-9]{0,17}", word):
        rows = list(db.execute("SELECT * FROM items WHERE id=?", (int(word[1:]),)))
    elif re.fullmatch("[0-9a-f]{16}", word):
        rows = list(db.execute("SELECT * FROM items WHERE marker=? LIMIT 2", (word,)))
    else:
        raise Missing("Give a review number or an exact marker ID.")
    if len(rows) != 1:
        raise Missing("Ambiguous marker. Use a review number." if rows else "No such indexed review item.")
    return rows[0]


def references(db, item):
    return db.execute("""SELECT t.*,l.observed,l.policy FROM links l JOIN targets t ON t.id=l.target
                         WHERE item=? ORDER BY current DESC,t.id DESC""", (item,))


def for_session(db, sid, sha=None):
    sql = "SELECT DISTINCT item FROM targets JOIN links ON target=targets.id WHERE session=?"
    args = [digest(sid)]
    if sha:
        sql += " AND digest=? AND source IN ('log','transcript')"
        args.append(sha)
    return [f"R{n}" for n, in db.execute(sql + " ORDER BY item", args)]


def describe(item, setting=None):
    facts = json.loads(item["facts"])
    earlier = facts.pop("earlierCheck", None)
    if earlier:
        earlier = datetime.fromisoformat(earlier).isoformat()
    if not re.fullmatch("[a-z0-9][a-z0-9._-]{0,80}", item["kind"]):
        raise ValueError("bad kind")
    for key in ("first", "last"):
        datetime.fromisoformat(item[key])
    allowed = {"observed": {"warning", "masked", "error"}, "everObserved": {"warning", "masked", "error"},
               "policy": {"check", "approved", "masked", "reviewed", "unresolved", "restoration eligible", "not checked"},
               "delivery": {"published", "withdrawn", "unpublished", "resealed", "withheld", "unknown"}}
    if set(facts) != set(allowed) | {"sessions", "snapshots", "targets", "available", "historical"} or any(
            not isinstance(facts[k], list) or set(facts[k]) - values for k, values in allowed.items()) or any(
            type(facts[k]) is not int or facts[k] < 0 for k in ("sessions", "snapshots", "targets", "available")
    ) or type(facts["historical"]) is not bool:
        raise ValueError("bad report")
    timing = _setting(setting or ("open", None, False))
    due = (timing["newEvidence"] or timing["attention"] == "reopened" or
           bool(timing["reminder"] and timing["reminder"] <= now()[:10]) or
           bool(timing["attention"] == "open" and set(facts["policy"]) & {"check", "restoration eligible"}))
    return dict(id=f"R{item['id']}", kind=item["kind"], first=item["first"], last=item["last"],
                due=due, earlierCheck=earlier, history=[], **timing, **facts)


def read(root, *, ident=None, include_all=False, kind=None, state=None, due=False, limit=20):
    path = file(root)
    with connect(path) as db:
        latest = db.execute("SELECT * FROM coverage ORDER BY at DESC LIMIT 1").fetchone()
        if not latest:
            raise Missing("No successful refresh.")
        datetime.fromisoformat(latest["at"])
        gaps = json.loads(latest["omissions"])
        if set(gaps) - {"older", "published or named", "resealed", "withheld", "missing", "damaged"} or any(
                type(n) is not int for n in gaps.values()):
            raise ValueError("bad omissions")
        here = latest["scope"] == scope(root)
        coverage = dict(at=latest["at"], here=here, targets=int(latest["targets"]), cold=bool(latest["cold"]),
                        workspaces=db.execute("SELECT count(*) FROM coverage").fetchone()[0],
                        stale=not here or latest["stamp"] != stamp(root, path), omissions=gaps)
        actions = db.execute("SELECT 1 FROM sqlite_schema WHERE type='table' AND name='attention'").fetchone()
        if ident:
            row = resolve(db, ident)
            item = describe(row, schedule(db, row["id"]) if actions else None)
            item["history"] = _history(db, row["id"]) if actions else []
            return dict(coverage=coverage, items=[item], count=1)
        results = []
        earlier = 0
        settings = {n: (s, d, u) for n, s, d, u in db.execute("SELECT * FROM attention")} if actions else {}
        for row in db.execute("SELECT * FROM items" + (" WHERE kind=?" if kind else ""), (kind,) if kind else ()):
            item = describe(row, settings.get(row["id"]))
            earlier += bool(item["earlierCheck"])
            states = {*item["observed"], *item["policy"], *item["delivery"], item["attention"]}
            if include_all:
                states.update(item["everObserved"])
                if item["earlierCheck"]:
                    states.add("check")
            if item["historical"]:
                states.add("historical")
            if state and state not in states:
                continue
            error = "error" in item["observed"] and "check" in item["policy"]
            if (due or not (include_all or state or kind or error)) and not item["due"]:
                continue
            results.append(item)
        results.sort(key=lambda x: (not x["due"], x["first"], x["id"]))
        return dict(coverage=coverage, items=results[:limit], count=len(results), earlier=earlier)
