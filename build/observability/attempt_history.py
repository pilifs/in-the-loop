"""Project only retained attempt records for one workspace. A running record says nothing about liveness."""

from __future__ import annotations

from contextlib import contextmanager, ExitStack
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import stat

import attempts
import attempt_observer as observer
from factory.base.refs import encoded, key
from factory.operational import catalog, database, local_views, project

TABLES = ("attempts", "attempt_events")
UNKNOWN = {"state": "unknown", "reason": "unreadable-attempt"}
FIELDS = {"attempt", "number", "previous", "state", "status", "started_at", "finished_at",
          "interrupted_seen_at", "source_commit", "spec_sha256", "capture", "capture_at", "record_sha256"}


@contextmanager
def _base(state):
    """Open every directory without following links. Report the first missing path for the watch."""
    if not state.is_absolute() or ".." in state.parts:
        raise database.Error("attempts-unavailable")
    with ExitStack() as stack:
        parent, path = None, Path()
        for part in (*state.parts, attempts.FOLDER):
            path /= part
            try:
                parent = stack.enter_context(observer._directory(part, parent))
            except FileNotFoundError:
                yield None, path
                return
        yield parent, path


def _job(job):
    if not project._match(project.JOB, job):
        raise database.Error("attempts-unavailable")
    return job


def _scope(scope):
    if not project._match(local_views.SCOPE, scope):
        raise database.Error("invalid-local-observation")
    return scope


def paths(state: Path, jobs: set[str]) -> list[Path]:
    """Watch creation for the selected jobs and atomic replacement of their records only."""
    if not jobs:
        return []
    watched = []
    try:
        with _base(state) as (base, path):
            if base is None:
                return [path]
            for job in sorted(jobs):
                here = path / _job(job)
                try:
                    with observer._directory(job, base) as folder, os.scandir(folder) as entries:
                        watched.append(here)
                        for entry in entries:
                            if observer.FOLDER.fullmatch(entry.name) and entry.is_dir(follow_symlinks=False):
                                record = here / entry.name / attempts.RECORD
                                if not record.is_symlink():
                                    watched.append(record)
                except FileNotFoundError:
                    watched.append(here)
                except OSError:
                    continue  # The next check will observe the unavailable record.
    except OSError:
        pass
    return watched


def _checked_record(folder, job, name):
    # Use the runner observer's bounded no-follow reader and identity, state and time checks.
    # No walk of run/, work/, storage, result.json or a referenced archive.
    if not observer.FOLDER.fullmatch(name):
        raise ValueError
    with observer._directory(name, folder) as directory:
        before = os.stat(attempts.RECORD, dir_fd=directory, follow_symlinks=False)
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or before.st_uid != os.geteuid():
            raise ValueError
        raw = observer._read(directory, ".")
        after = os.stat(attempts.RECORD, dir_fd=directory, follow_symlinks=False)
        if not os.path.samestat(before, after) or before.st_ctime_ns != after.st_ctime_ns:
            raise ValueError
    return raw, {row["kind"]: row for row in observer._rows(job, name, raw)}


def _record(folder, job, name):
    _, facts = _checked_record(folder, job, name)
    start, observed = facts["RunnerAttemptOpened"], facts["RunnerAttemptObserved"]["data"]
    first = start["data"]
    finish = facts.get("RunnerAttemptFinished", {})
    return dict(attempt=key(first["attempt"]), number=first["number"],
                previous=key(first["previous"]) if first["previous"] else None,
                state=observed["state"], status=finish.get("data", {}).get("status"),
                started_at=start["occurred"], finished_at=finish.get("occurred"),
                interrupted_seen_at=facts.get("RunnerAttemptInterrupted", {}).get("occurred"),
                source_commit=first["sourceCommit"], spec_sha256=facts.get("RunnerAttemptSpecified", {}).get("data", {}).get("spec"),
                capture=observed["capture"], capture_at=observed.get("captureAt"), record_sha256=observed["recordSha256"])


def _events(row):
    """Only facts recoverable from this record. Its latest capture replaces the earlier observation."""
    if row == UNKNOWN:
        return
    yield dict(kind="RunnerAttemptOpened", at=row["started_at"])
    if row["spec_sha256"]:
        yield dict(kind="RunnerAttemptSpecified", at=None, spec_sha256=row["spec_sha256"])
    if row["finished_at"]:
        yield dict(kind="RunnerAttemptFinished", at=row["finished_at"], status=row["status"])
    if row["interrupted_seen_at"]:
        yield dict(kind="RunnerAttemptInterrupted", at=row["interrupted_seen_at"])
    yield dict(kind="RunnerAttemptObserved", at=None, capture=row["capture"], capture_at=row["capture_at"])


def _attempts(base, job):
    try:
        with observer._directory(job, base) as folder, os.scandir(folder) as entries:
            for entry in entries:
                try:
                    row = _record(folder, job, entry.name)
                except (OSError, ValueError, KeyError, TypeError, RecursionError, OverflowError):
                    yield "~:" + key(entry.name), UNKNOWN
                else:
                    yield f"{row['number']:09}:{row['attempt']}", row
    except FileNotFoundError:
        return
    except OSError:
        yield "~:" + key(job), UNKNOWN


def _event_rows(name, row, scope, job):
    for index, event in enumerate(_events(row)):
        doc = dict(type="attempt_events", version=1, scope=scope, job=job, attempt=row["attempt"], **event)
        yield f"{name}:{index}", encoded(doc)


def _collect(scope, state, jobs):
    rows = {table: {} for table in TABLES}

    def add(job, suffix, row):
        name = f"{scope}:{job}:{suffix}"
        rows["attempts"][name] = encoded(dict(type="attempts", version=1, scope=scope, job=job, **row))
        rows["attempt_events"].update(_event_rows(name, row, scope, job))

    try:
        with _base(state) as (base, _):
            if base is not None:
                for job in os.listdir(base) if jobs is None else jobs:
                    for suffix, record in _attempts(base, _job(job)):
                        add(job, suffix, record)
    except OSError:
        if jobs is None:
            raise database.Error("attempts-unavailable") from None
        for job in jobs:
            add(_job(job), "~:" + key(job), UNKNOWN)
    return rows


def _stored(db, scope, jobs):
    prefixes = [scope] if jobs is None else [f"{scope}:{_job(job)}" for job in jobs]
    prefixes.sort(key=lambda prefix: prefix + ":")
    for table in TABLES:
        for prefix in prefixes:
            for name, doc in db.execute(f"SELECT key,doc FROM {table} WHERE key>=? AND key<? ORDER BY key",
                                        (prefix + ":", prefix + ";")):
                yield table, name, doc


def _stamp(rows):
    digest = hashlib.sha256()
    for table, name, doc in rows:
        digest.update(f"{table}\0{name}\0{doc}\0".encode())
    return digest.hexdigest()


def stored_stamp(db, scope, *, jobs=None):
    return _stamp(_stored(db, _scope(scope), jobs))


def live_stamp(scope, state, jobs):
    rows = _collect(_scope(scope), state, jobs)
    return _stamp((table, name, doc) for table in TABLES for name, doc in sorted(rows[table].items()))


@dataclass
class Prepared:
    stamp: str
    changed: set[str]
    _remove: dict
    _put: dict

    def apply(self, db):
        """The caller commits the workspace and all its local observations in one transaction."""
        if not db.in_transaction:
            raise database.Error("transaction-required")
        for table in TABLES:
            if self._remove[table]:
                db.executemany(f"DELETE FROM {table} WHERE key=?", self._remove[table])
            if self._put[table]:
                db.executemany(f"""INSERT INTO {table}(key, doc) VALUES (?, ?)
                                   ON CONFLICT(key) DO UPDATE SET doc=excluded.doc WHERE doc<>excluded.doc""",
                               self._put[table].items())


def prepare(db, scope: str, state: Path, *, jobs: set[str] | None = None) -> Prepared:
    """Full reconciliation on startup, otherwise only selected jobs, including their removals."""
    rows = _collect(_scope(scope), state, jobs)
    stamp = _stamp((table, name, doc) for table in TABLES for name, doc in sorted(rows[table].items()))
    remove = {table: [] for table in TABLES}
    changed = set()
    for table, name, doc in _stored(db, scope, jobs):
        if name not in rows[table]:
            remove[table].append((name,))
            changed.add(_job(name[len(scope) + 1:].partition(":")[0]))
        elif rows[table][name] == doc:
            del rows[table][name]
    changed.update(name[len(scope) + 1:].partition(":")[0] for table in TABLES for name in rows[table])
    return Prepared(stamp, changed, remove, rows)


def _check(name, prefix, row):
    if row == UNKNOWN:
        return name.startswith(prefix + ":~:") and project._match(project.SHA, name[len(prefix) + 3:])
    if set(row) != FIELDS or type(row["number"]) is not int or not 1 <= row["number"] < 10**9:
        return False
    if name != f"{prefix}:{row['number']:09}:{row['attempt']}":
        return False
    for field in ("attempt", "record_sha256", "previous", "spec_sha256"):
        if row[field] is None and field in ("previous", "spec_sha256"):
            continue
        if not project._match(project.SHA, row[field]):
            return False
    if row["source_commit"] is not None and not project._match("[0-9a-f]{40}", row["source_commit"]):
        return False
    state, capture = row["state"], row["capture"]
    if state not in ("running", "finished", "interrupted") or capture not in ("pending", "off", "failed", "sealed", "recovered"):
        return False
    for field, present in (("started_at", True), ("finished_at", state == "finished"),
                           ("interrupted_seen_at", state == "interrupted"), ("capture_at", capture != "pending")):
        if present:
            observer._time(row[field])
        elif row[field] is not None:
            return False
    return (row["status"] in catalog.STATUSES) if state == "finished" else row["status"] is None


def read(db, scope: str, job: str, limit=25) -> list[dict]:
    """Read within the caller's policy-guarded snapshot. Newest numbers first, with uncertainty explicit."""
    if type(limit) is not int or not 1 <= limit <= 100:
        raise database.Error("bad-query")
    prefix = _scope(scope) + ":" + _job(job)
    result = []
    for name, raw in db.execute("SELECT key,doc FROM attempts WHERE key>=? AND key<? ORDER BY key DESC LIMIT ?",
                                (prefix + ":", prefix + ";", limit)):
        try:
            row = json.loads(raw, object_pairs_hook=observer._object)
            if (row.pop("scope") != scope or row.pop("job") != job or row.pop("type") != "attempts"
                    or row.pop("version") != 1 or not _check(name, prefix, row)):
                raise ValueError
            events = db.execute("SELECT key,doc FROM attempt_events WHERE key>=? AND key<? ORDER BY key LIMIT 5",
                                (name + ":", name + ";")).fetchall()
            if events != list(_event_rows(name, row, scope, job)):
                raise ValueError
        except (ValueError, TypeError, AttributeError, KeyError, RecursionError, OverflowError):
            raise database.Error("bad-document") from None
        result.append(dict(row, events=list(_events(row))))
    return result
