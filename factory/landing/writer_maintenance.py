"""Host-local verification delegation, independent of polling and the upcoming display."""

from __future__ import annotations

from collections import Counter
import contextlib
import fcntl
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import time

from factory.landing.commit_writer import Authority, BASE, WriterError, key
from factory.landing.writer_ledger import Ledger

SCOPE = "verification/maintenance"
ACTIONS = ("collect", "resolve", "runner")
MODES = ("watcher", "shadow", "execute")
HISTORY = 128
DEFAULT = {"verification": "watcher", "actions": [], "generation": 0}
GRANT = "verification-grant.json"
HEALTH = "maintenance-health.json"
COMPARISON = "verification-observations.json"
# Seconds. A pass over SLOW keeps other follow-up work waiting. One step over STUCK is no longer taken for work: that is
# three times a delivery's lease, and the longest step measured took 158 (2026-12-24).
SLOW, STUCK = 90, 900


def read(path, default=None):
    try:
        return json.loads(path.read_bytes())
    except FileNotFoundError:
        return default


def write(path, data):
    """Atomic owner-only replacement. A torn setting must never confer authority."""
    with tempfile.NamedTemporaryFile("w", dir=path.parent, delete=False) as file:
        try:
            json.dump(data, file, allow_nan=False, sort_keys=True)
            file.flush()
            os.fsync(file.fileno())
            os.replace(file.name, path)
        finally:
            Path(file.name).unlink(missing_ok=True)
    fd = os.open(path.parent, os.O_DIRECTORY | os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


@contextlib.contextmanager
def exclusive(path, *, wait=True):
    with path.open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
        yield


def binding(authority):
    stat = (authority.directory / "events.sqlite").stat()
    return key([authority.ref(BASE), authority.mode(), str(authority.root.resolve()), stat.st_dev, stat.st_ino])


def selected(authority):
    """The selection and the local, non-portable opt-in must both survive."""
    grant = read(authority.directory / GRANT)
    if not grant:
        return DEFAULT.copy()
    with Ledger(authority.directory / "events.sqlite", readonly=True) as ledger:
        selection = ledger.selected(SCOPE)
        cmd = ledger.command(selection["command"])
    if (not cmd or cmd["kind"] != "ConfigureVerification" or cmd["state"] != "completed"
            or grant != {**selection, "binding": binding(authority)}
            or cmd["payload"].get("binding") != grant["binding"]):
        return {**DEFAULT, "reason": "grant-invalidated", "generation": selection["generation"]}
    return {**cmd["payload"], "generation": selection["generation"]}


def configure(authority, mode, actions):
    import queue_lock
    from factory.base.places import watcher_root

    if mode not in MODES or not set(actions) <= set(ACTIONS):
        raise WriterError("unknown maintenance setting")
    if (mode == "execute") != bool(actions):
        raise WriterError("name each delegated --action only in execute mode")
    if watcher_root(authority.root) != authority.root.resolve():
        raise WriterError("configure verification from the integration checkout")
    repository = authority.baseline()["repository"]
    # Order matches admission. Finish an in-flight effect before revoking its owner.
    with queue_lock.writer(authority.root), authority.lock(), authority.ledger() as ledger:
        if mode != "watcher" and authority.mode()["mode"] != "active":
            raise WriterError("verification delegation needs an active writer")
        previous = ledger.selected(SCOPE)
        payload = {"verification": mode, "actions": sorted(set(actions)), "binding": binding(authority)}
        ledger.issue(repository, key([repository, SCOPE, previous, payload]), "ConfigureVerification",
                     SCOPE, payload, [], immediate=True, expected=previous["generation"])
        write(authority.directory / GRANT, {**ledger.selected(SCOPE), "binding": payload["binding"]})
        return selected(authority)


def _record(authority, generation, source, proposals, now):
    """Retain only digests of matching observations and enumerated outcomes."""
    path = authority.directory / COMPARISON
    with exclusive(path.with_suffix(".lock")):
        prior = read(path, [])
        rows = [row for row in prior if row["generation"] == generation]
        if not proposals:
            proposals = [({"action": "idle", "key": None}, {})]
        for proposal, outcome in proposals:
            action = proposal["action"]
            if action not in (*ACTIONS, "idle"):
                continue
            state = outcome.get("state")
            row = {"generation": generation, "source": source, "at": now, "action": action,
                   "input": key([action, proposal.get("key"), proposal.get("requests")]),
                   "state": state if state in ("confirmed", "attempted", "deferred", "uncertain",
                                               "failed", "blocked") else "observed"}
            rows.append(row)
        write(path, rows[-HISTORY:])


def observed(root, proposal, outcome):
    """The watcher's behavior and success never depend on diagnostic recording."""
    try:
        if not (root / ".git").is_dir() or not (root / ".git" / "itl-writer-v1" / GRANT).exists():
            return
        authority = Authority(root)
        grant = selected(authority)
        if grant["verification"] == "shadow":
            _record(authority, grant["generation"], "watcher", [(proposal, outcome)], time.time())
    except (ValueError, OSError, sqlite3.Error, KeyError, TypeError):
        return


def comparison(authority, generation):
    rows = [r for r in read(authority.directory / COMPARISON, []) if r["generation"] == generation]
    shadow = {r["input"] for r in rows if r["source"] == "shadow" and r["action"] != "idle"}
    actual = {r["input"] for r in rows if r["source"] == "watcher"}
    return {"samples": len(rows), "matched": len(shadow & actual), "shadowOnly": len(shadow - actual),
            "watcherOnly": len(actual - shadow), "recent": rows[-12:]}


def _for(seconds):
    return f"{seconds:.0f} s" if seconds < 600 else f"{seconds / 60:.0f} min"


def verdict(report, now, restart=None):
    """Whether maintenance needs somebody, from its own REPORT: `ok`, `slow`, `stuck`, `new-code` or `unknown`.

    The sign of life comes from a thread of its own and goes on while a delivery hangs. So `stuck` asks how long the
    pass has been at the same step. RESTART is a reason found just now, which the report may not have yet."""
    if "heartbeat" not in report:
        return {"state": "unknown", "says": "unknown: it has left no report that can be read"}
    if report["state"] == "stale":
        return {"state": "stuck", "says": f"stuck: no sign of life for {_for(now - report['heartbeat'])}. It has ended or hangs. "
                                          "Look at its window, then restart it"}
    if restart := restart or report.get("restart"):
        return {"state": "new-code", "says": f"not on the new code yet: {restart}" + (
            ". It runs older code than the line has and needs a restart" if restart == "new-code" else
            ". It is paused until somebody has looked at this")}
    last = report.get("lastSuccess")
    under_way = report.get("operation") != "idle"
    # A service from before these two fields existed says neither. Its last pass is then the best start there is.
    began = report.get("passStarted") or last or report["heartbeat"]
    step = report.get("step") or {"since": began}
    where = f"at {step['consumer']}" if step.get("consumer") else "between two deliveries" if "consumer" in step else "under way"
    at = f"{where} for {_for(now - step['since'])}"
    if under_way and now - step["since"] > STUCK:
        return {"state": "stuck", "says": f"stuck: {at}. Look at its window before you restart it"}
    if not under_way and last is not None and now - last > max(SLOW, 3 * report["interval"]):
        return {"state": "stuck", "says": f"stuck: no new pass has begun for {_for(now - last)}. Look at its window before you restart it"}
    if last is None:
        return {"state": "new-code", "says": f"not on the new code yet: its first pass has run for {_for(now - began)}, {at}"}
    took = report.get("passSeconds") or 0
    if under_way and now - began > SLOW or took > SLOW:
        says = f"slow but alive: the last pass took {_for(took)}"
        # A pass writes its receipts down just before it is complete. Those of the pass before a slow one are older than SLOW.
        rows = [row for row in report.get("recent") or [] if 0 <= last - row["at"] < SLOW]
        if rows and took > SLOW:
            longest = max(rows, key=lambda row: row.get("seconds") or 0)
            says += f", {_for(longest.get('seconds') or 0)} of it for {longest['consumer']} ({longest['state']})"
        return {"state": "slow", "says": says + (f". This one is {at}" if under_way else "")}
    return {"state": "ok", "says": "ok"}


def health(authority, *, now=None):
    now = time.time() if now is None else now
    try:
        report = read(authority.directory / HEALTH, {})
        if report.get("schema") == "maintenance-health/v1":
            age = now - report["heartbeat"]
            if not 0 <= age <= max(60, report["interval"] * 3):
                report["state"] = "stale"
            return {**report, "verdict": verdict(report, now)}
    except (ValueError, KeyError, TypeError, OSError):
        pass
    return {"state": "unknown", "verification": "unknown", "polling": "unknown", "verdict": verdict({}, now)}


def status(authority, restart=None):
    """RESTART answers for a report's loaded code, live: a landing can have changed the code since the service looked."""
    from factory.base.places import watcher_root
    authority = Authority(watcher_root(authority.root))
    grant = selected(authority)
    report = health(authority)
    if restart and report["state"] == "active":
        report["verdict"] = verdict(report, time.time(), restart(authority, report.get("loaded"))[0])
    return {"selection": grant, "health": report,
            "comparison": comparison(authority, grant["generation"])}


def tend(authority, grant, code_ok):
    """One authorized pass. Never select a brief, continue a run or dispatch a controller."""
    from factory.briefs import queue_keeping
    from factory.base.places import watcher_root

    mode = grant["verification"]
    if mode == "watcher":
        return {"state": "watcher"}
    if (watcher_root(authority.root) != authority.root.resolve()
            or authority.mode()["mode"] != "active" or selected(authority) != grant):
        return {"state": "stale-owner"}
    snapshot = queue_keeping.queue(authority.root)
    next_due = None
    if snapshot and queue_keeping.batch_settling(snapshot):
        from datetime import datetime
        next_due = min(datetime.fromisoformat(r["result"]["finishedAt"]).timestamp()
                       for r in snapshot["jobs"] if queue_keeping._local_finish(r)) + queue_keeping.COLLECTION_WINDOW
    if mode == "shadow":
        if snapshot is None:
            return {"state": "pipeline-unavailable"}
        rows = {r["id"]: r for r in snapshot["jobs"]}
        proposed = [eligible for p in queue_keeping.proposals(authority.root, snapshot, automatic=True)
                    if (eligible := queue_keeping.delegated(authority.root, p, rows, snapshot))]
        if selected(authority) != grant:
            return {"state": "stale-owner"}
        _record(authority, grant["generation"], "shadow", [(p, {}) for p in proposed], time.time())
        return {"state": "shadow", "proposed": len(proposed), "nextDue": next_due}

    def authorize(proposal):
        # Called at each owner under the default workspace lock, including recovery.
        return (proposal["action"] in grant["actions"] and selected(authority) == grant
                and authority.mode()["mode"] == "active" and code_ok())

    if not code_ok():
        return {"state": "restart-required"}
    result = queue_keeping.keep(authority.root, service=True, actions=grant["actions"], authorize=authorize,
                                status=snapshot)
    outcomes = (result or {}).get("outcomes", [])
    counts = Counter(row["state"] for row in outcomes)
    return {"state": "attention" if set(counts) & {"failed", "blocked", "uncertain", "deferred"} else "checked",
            "nextDue": next_due, "outcomes": dict(counts), "reasons": dict(Counter(row["reason"] for row in outcomes)),
            "timing": [dict(action=row["action"], **row["seconds"]) for row in outcomes if "seconds" in row]}
