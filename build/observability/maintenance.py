"""Compare a saved cut or publish a verified replay. Never repair or advance the writer's own ledger."""

from __future__ import annotations

import hashlib
from itertools import zip_longest
import sqlite3

from factory.operational import activity_events, admissions, catalog, database, disclosure, project, source

TABLES = tuple(table for table in database.TABLES if table != "metadata")


def _rows(db, table, repo):
    # The separator is outside the repository alphabet. Exclude all other repositories, also on upgrade.
    return db.execute(f"SELECT key,doc FROM {table} WHERE key>=? AND key<? ORDER BY key",
                      (repo + ":", repo + ";"))


def _tables(db):
    return TABLES + (database.EVENT_TABLES if database.has_briefing(db) else ())


def _fingerprints(db, repo):
    """Bind both keys and documents, including all historical versions. No replay time in the comparison."""
    fingerprints = {}
    for table in _tables(db):
        if table == "positions":
            continue  # the pin itself is checked separately
        digest = hashlib.sha256()
        for name, raw in _rows(db, table, repo):
            for part in (name.encode(), raw.encode()):
                digest.update(len(part).to_bytes(8, "big"))
                digest.update(part)
        fingerprints[table] = digest.digest()
    return fingerprints


def _verify_tree(root, db, at):
    """Check the incremental fold against a clean listing of the target Git tree, without using its deltas."""
    entries = admissions.snapshot(root, at["line"]).entries
    expected = catalog.prepare(db, at, entries, fresh=True)
    pairs = zip_longest(catalog.expected(expected), catalog.snapshot(db, at["repository"]))
    if any(left != right for left, right in pairs):
        raise database.Error("tree-disagrees")


def _replay(root, temp, at, activity=None):
    try:
        project.catch_up(temp, root, at["repository"], target=at)
        if activity:
            activity_events.catch_up(temp, root, at["repository"], activity)
    except sqlite3.OperationalError as error:
        if error.sqlite_errorcode & 255 == sqlite3.SQLITE_FULL:
            raise database.Error("replay-too-large") from None
        raise
    _verify_tree(root, temp, at)
    # Refuse a truncation or fork during the replay. A later, compatible tip is fine.
    return source.pin(root, at)


def _compare(root, cfg, repo):
    with database.reader(cfg) as db:
        db.execute("BEGIN")
        instance = database.instance(db)
        if database.version(db) != database.WRITER:
            raise database.Error("rebuild-required" if database.version(db) == 1 else "incompatible")
        if project.get(db, "gaps", repo):
            raise database.Error("gap")
        at = project.get(db, "positions", repo)
        if not at:
            raise database.Error("unread")
        if catalog.counts(db, repo) is None:
            raise database.Error("rebuild-required")
        enabled = database.has_briefing(db)
        activity = activity_events.position(db, repo) if enabled else None
        stored = _fingerprints(db, repo)
        db.execute("COMMIT")
    source.pin(root, at)
    with database.scratch() as temp:
        if enabled:
            database.enable_briefing(temp)
        head = _replay(root, temp, at, activity)
        rebuilt = _fingerprints(temp, repo)
    with database.reader(cfg) as db:
        if instance != database.instance(db):
            raise database.Error("instance-changed")
    changed = [name for name in stored if stored[name] != rebuilt[name]]
    return dict(state="different" if changed else "agrees", compared=at["seq"], line=at["line"],
                ledger_head=head["seq"], differences=changed)


def _publish(db, temp, repo, instance, saved):
    """Switch all rows and the instance together. An old reader can finish in the prior WAL snapshot."""
    with db:
        db.execute("BEGIN IMMEDIATE")
        if database.instance(db) != instance or project.get(db, "positions", repo) != saved:
            raise project.Moved
        new = database.renew(db)
        if database.has_pairs(db):
            for table in database.PAIR_TABLES:
                db.execute(f"DELETE FROM {table}")
            db.execute("DROP TABLE IF EXISTS pair_checkpoint")
        # No current checkout can say what a past runner was doing. Drop its observations.
        if database.has_local(db):
            for table in database.LOCAL_TABLES:
                db.execute(f"DELETE FROM {table} WHERE key>=? AND key<?", (repo + ":", repo + ";"))
        if database.has_briefing(db):
            for table in database.briefing_tables(db):
                db.execute(f"DELETE FROM {table} WHERE key>=? AND key<?", (repo + ":", repo + ";"))
        for table in _tables(db):
            db.execute(f"DELETE FROM {table} WHERE key>=? AND key<?", (repo + ":", repo + ";"))
            db.executemany(f"INSERT INTO {table}(key, doc) VALUES (?,?)", _rows(temp, table, repo))
        return new


def _rebuild(root, cfg, repo):
    if "writer" not in cfg.sources:
        raise database.Error("writer-not-requested")
    with database.writer(cfg, "local", False, rebuild=True) as db:
        instance = database.instance(db)
        saved = project.get(db, "positions", repo)
        gap = project.get(db, "gaps", repo)
        if gap and gap["until"]:
            source.pin(root, gap["until"])
        at = source.pin(root, saved)
        if at["repository"] != repo:
            raise source.Gap("repository-changed")
        with database.scratch() as temp:
            activity = None
            if database.has_briefing(db):
                database.enable_briefing(temp)
                activity = activity_events.position(db, repo)
                if activity:
                    source.pin(root, activity)
            newer = _replay(root, temp, at, at if activity else None)
            if newer["seq"] > at["seq"]:
                # One final bounded catch-up. Evidence arriving after this cut remains for ingest.
                at = newer
                newer = _replay(root, temp, at, at if activity else None)
            instance = _publish(db, temp, repo, instance, saved)
        checkpoint = database.checkpoint(db)
    return dict(state="rebuilt", instance=instance, through=at["seq"], line=at["line"],
                ledger_head=newer["seq"], checkpoint=checkpoint)


def run(root, *, rebuild=False):
    """Maintenance reports never include record contents or diagnostics naming a job."""
    try:
        policy = disclosure.read(root)
        cfg = database.config(root)
        repo = source.repository(root)
        result = (_rebuild if rebuild else _compare)(root, cfg, repo)
        if disclosure.read(root).stamp != policy.stamp:
            if rebuild:
                return {"state": "rebuilt", "restricted": True, "policy_changed": True}
            return {"state": "policy-changed"}
        if policy.restricted:
            # Even the names of differing tables or counts could describe a withheld case.
            return {"state": result["state"], "restricted": True}
        return result
    except database.Error as error:
        return {"state": str(error)}
    except disclosure.Unavailable:
        return {"state": "policy-unavailable"}
    except source.Gap:
        return {"state": "gap"}
    except source.Unavailable:
        return {"state": "source-unavailable"}
    except project.Moved:
        return {"state": "instance-changed"}
