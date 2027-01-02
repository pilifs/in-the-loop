"""Private work list. Only the maintenance observer publishes, readers never ask it to run."""
from __future__ import annotations

import argparse
import contextlib
import fcntl
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import stat
import subprocess
import sys
import tempfile
import threading
import time

from factory.landing.commit_writer import BASE, CONTROL, JOURNAL, LINE, key
from factory.briefs.upcoming_work import GROUPS, INTAKE, JOBS, STATUS, item, name

SCHEMA = "itl-writer-upcoming/v1"
CACHE = "upcoming.sqlite"
MIN_INTERVAL, IDLE_INTERVAL, EXPIRE = 15, 60, 120
MAX_JOBS_BYTES = 64 * 1024 * 1024
MAX_ROWS = 50000
IMPLEMENTATION = key([hashlib.sha256(source.read_bytes()).hexdigest() for source in
                      (Path(__file__), Path(__file__).with_name("upcoming_work.py"))])
FILTERS = ("brief", "run", "job", "consumer")
# The kinds of rows that a source can change. One that isn't here can change any row.
CHANGES = {**dict.fromkeys(("line", "queue", "kinds"), ("brief", "dead", "job", "jobs", "readiness")), "jobs": ("job", "jobs", "readiness"),
           "grant": ("job", "jobs", "readiness", "service"), "keeper": ("keeper",)}
FALLBACK = [INTAKE + "list", JOBS, STATUS, "python3 llm-dlc/tools/sync.py writer verification status"]
_REFRESH = threading.Lock()
_last = None
_jobs = None
_preview = None
_attempt = None


class _Moved(InterruptedError):
    """Only expose names from our boundary, never exception text."""

    def __init__(self, *sources):
        self.sources = sorted(sources)


def _private_cache(path):
    st = path.lstat()
    return stat.S_ISREG(st.st_mode) and st.st_uid == os.geteuid() and not st.st_mode & 0o077


def _installed_header(writer, now):
    """Health may run on a paused owner. Never create a file or wait on a writer."""
    path = writer.directory / CACHE
    try:
        if not _private_cache(path):
            return None
        with contextlib.closing(sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True, timeout=0)) as db:
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("PRAGMA query_only=ON")
            meta = json.loads(db.execute("SELECT meta FROM header").fetchone()[0])
        stamp = meta["observedAt"]
        if meta["schema"] == SCHEMA and type(stamp) in (int, float) and 0 <= stamp <= now:
            return meta
    except (sqlite3.Error, OSError, ValueError, TypeError, KeyError, RecursionError):
        pass
    return None


def health(writer, now):
    """The last completed attempt by this owner. A retry never renews the snapshot."""
    attempt = _attempt
    report = dict(attempt[1]) if attempt and attempt[0] == writer.directory else {"outcome": "unknown"}
    report["refreshing"] = busy()
    stamp = report.get("observedAt")
    if stamp is None and (meta := _installed_header(writer, now)):
        stamp = report["observedAt"] = meta["observedAt"]
    if stamp is not None and now >= stamp:
        report["ageSeconds"] = int(now - stamp)
        report["expired"] = now - stamp >= EXPIRE
    return report


def _limit(value):
    count = int(value)
    if not 1 <= count <= 100:
        raise argparse.ArgumentTypeError("choose 1 to 100 rows")
    return count


def configure(commands):
    parser = commands.add_parser("upcoming", help="inspect the private maintenance snapshot without taking work",
                                 description="Show observed work, blockers and conditional forecasts. "
                                 "Missing, stale or incomplete data exits 1. Verify with the inspection command on the row.")
    parser.add_argument("--json", action="store_true", help=f"print {SCHEMA}, with per-source health")
    for field in FILTERS:
        parser.add_argument("--" + field, help="exact " + field + " identifier")
    parser.add_argument("--attention", action="store_true", help="decisions and overdue work only")
    parser.add_argument("--limit", default=12, type=_limit, help="maximum displayed rows, 1–100 (default 12)")
    parser.add_argument("--item", metavar="ID", help="inspect one row by ID or its unique short key")


def _stat(path):
    try:
        st = path.stat()
        return [st.st_dev, st.st_ino, st.st_size, st.st_ctime_ns]
    except FileNotFoundError:
        return None


def _content(path):
    """Many files are written again with the same text."""
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except FileNotFoundError:
        return None


def _refs(writer):
    raw = writer.call("for-each-ref", "--format=%(refname) %(objectname)", BASE, LINE, JOURNAL, CONTROL)
    refs = dict(row.split() for row in raw.decode().splitlines())
    return {k: refs.get(v) for k, v in (("base", BASE), ("line", LINE), ("journal", JOURNAL), ("control", CONTROL))}


def jobs_signal(root):
    # Directory identity changes at staging and claim release. In-place writes
    # and remote claims can miss this signal, so cap the lifetime separately.
    state = root / "verification/.state"
    store = root / ".jj/repo"
    return key([_stat(p) for p in (
        *(state / x for x in ("results", "claims", "runner.json", "last-collect.json", "job-times.jsonl",
                              "drain.json", "assembly-budget.json", "setup-permits.json", "collected-not-committed.json", "nudge")),
        *(store / x for x in ("verification-collect-through", "verification-staged.json", "verification-runner.lock",
                                     "verification-drain.json", "verification-permits.json")),
        root / "jobs/pipeline.py", root / "build/jobs/pipeline.py",    # the public name, and the code behind it
        root / "verification/priorities.json")])


def _job_version(boundary):
    return [*(boundary[k] for k in ("base", "line", "control", "jobs", "repository")),
            (boundary["ledger"][0] or [])[:2], boundary["ledger"][2]]


def _owners(view):
    """The runs whose jobs aren't archived yet. Such a run needs no entry in the queue, and still decides when its results are collected and
    who acts for it."""
    from factory.briefs import queue_keeping
    from factory.briefs import run_record

    left = {*(view.get("stagedForRelease") or ()), *(view.get("collectedNotCommitted") or ())}
    owners = {queue_keeping._identity(job)[0] for job in view["jobs"] if job["state"] not in ("collected", "superseded") or job["id"] in left}
    return {run for run in owners if name(run) and run_record.NAME.fullmatch(run)}    # name() keeps session IDs out


def _runs_signal(root, runs):
    from factory.briefs import run_record

    found = {}
    for run in sorted(runs):
        record = run_record.Run(root, run)
        found[run] = [_content(record.path)]
        data = record.read()
        if data.get("setup"):
            found[run].append(_content(Path(data.get("folder") or root) / "verification/.state/setup-waits" / f"single-{run}.json"))
    return found


def _boundary(writer, root, runs):
    from factory.briefs import queue_settings
    from factory.briefs import queue_state
    from publication_guard import protected

    directory = writer.directory
    ledger = directory / "events.sqlite"
    return {**_refs(writer), "repository": key(str(directory.resolve())), "protected": protected(root),
            "ledger": [_stat(ledger), _stat(directory / "events.sqlite-wal"), _stat(directory / "restore-intent")],
            "implementation": IMPLEMENTATION, "grant": _stat(directory / "verification-grant.json"),
            "queue": _stat(root / queue_state.QUEUE), "kinds": _stat(root / queue_settings.KINDS),
            "keeper": _content(root / "llm-dlc/loop-summaries/verification-keeper.json"),
            "jobs": jobs_signal(root), "runs": _runs_signal(root, runs)}


def _read_jobs(root):
    import run_common
    from factory.briefs.queue_keeping import held_back
    from factory.base.places import scratch

    # The observer has its own ceiling. Never buffer unbounded pipeline output
    # in the service or interpret a failed or partial view as an empty queue.
    with scratch("upcoming-") as directory, (Path(directory) / "jobs").open("w+b") as out:
        proc = subprocess.run([sys.executable, str(run_common.pipeline_path(root)), "view"], cwd=root,
                              stdout=out, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, timeout=45)
        if proc.returncode or out.tell() > MAX_JOBS_BYTES:
            raise ValueError("pipeline view unavailable")
        out.seek(0)
        document = json.load(out)
    return held_back.mark(root, document) if isinstance(document, dict) and isinstance(document.get("jobs"), list) else document


def _job_snapshot(writer, root, now, read_jobs):
    import run_common

    global _jobs
    signature = _job_version(_boundary(writer, root, []))
    if _jobs and _jobs[0] == signature and 0 <= now - _jobs[1] < IDLE_INTERVAL:
        return _jobs[2], _jobs[1]
    doc = read_jobs(root)
    snap = doc.get("snapshot") or {}
    views = snap.get("views") or {}
    if (doc.get("schema") != run_common.VIEW or doc.get("idle") is None or not isinstance(doc.get("jobs"), list)
            or len(doc["jobs"]) > MAX_ROWS or any(views.get(k) != "available" for k in ("queue", "live"))
            or not snap.get("queueHeads") or not snap.get("revision")):
        raise ValueError("incomplete lifecycle view")
    if signature != _job_version(_boundary(writer, root, [])):
        raise _Moved("jobs")
    _jobs = signature, now, doc
    return doc, now


def _service(writer):
    from factory.landing import writer_maintenance

    service = writer_maintenance.health(writer)
    safe = {k: name(service.get(k)) for k in ("state", "operation", "restart", "loaded", "admitted",
                                               "verification", "polling")}
    safe.update({k: service[k] for k in ("heartbeat", "lastSuccess") if isinstance(service.get(k), (float, int))})
    safe["actions"] = [x for x in service.get("actions") or [] if x in ("resolve", "collect", "runner")]
    return safe


def _backlog(writer, now, boundary):
    """Dated hint only. A repair must run its own guarded comparison."""
    from factory.services import writer_backlog

    global _preview
    # Colocated installations and a restored ledger may share a base commit.
    ledger = (writer.directory / "events.sqlite").stat()
    identity = (writer.directory.resolve(), ledger.st_dev, ledger.st_ino, boundary["base"], boundary["control"])
    if _preview and _preview[0] == identity and 0 <= now - _preview[1]["observedAt"] < 1800:
        return _preview[1]
    preview = writer_backlog.reconcile(writer, dry_run=True)
    summary = {"observedAt": now, "revision": preview["commit"], "base": preview["base"],
               **{key: len(preview[key]) for key in ("deliveries", "commands", "preserved")}}
    _preview = identity, summary
    return summary


def _materialize(writer, root, clock, read_jobs, last=True):
    """Read every source once. LAST is false when the caller will read again after a `_Moved`."""
    global _jobs
    from factory.briefs import queue_state
    from factory.briefs import upcoming_work as work
    from factory.landing import writer_ledger

    # Read slower sources first. No queue lock or writer transaction spans them.
    sources, details, rows = {}, {}, []
    initial = _refs(writer)
    if not initial["base"] or not initial["line"]:
        return None
    try:
        preview = _backlog(writer, clock(), initial)
        details["reconciliation"] = preview
    except Exception:
        details["reconciliation"] = None
    jobs = None
    try:
        jobs, observed = _job_snapshot(writer, root, clock(), read_jobs)
        snap = jobs["snapshot"]
        sources["jobs"] = "ok" if all(snap["views"].get(k) == "available"
                                      for k in ("otherHeads", "collected")) else "partial"
        details["jobWatermark"] = {"observedAt": observed, "headsSha256": key(snap["queueHeads"]),
                                   "revision": name(snap["revision"])}
    except InterruptedError:
        raise
    except Exception:
        sources["jobs"] = "unavailable"

    now = clock()
    before = _boundary(writer, root, [])
    if initial != {k: before[k] for k in initial} or jobs and _jobs[0] != _job_version(before):
        raise _Moved(*([k for k in initial if before[k] != initial[k]] or ["jobs"]))
    runs, owners = {}, {}
    try:
        data = queue_state.read(root) if before["queue"] else None
        if data is None:
            raise ValueError("missing queue")
        live = [entry for entry in data["entries"] if entry["state"] not in ("done", "removed")]
        names = sorted({run for e in live for run in [*(e.get("runs") or {}).values(),
                        (e.get("preparation") or {}).get("run")] if name(run)} | (_owners(jobs) if jobs else set()))
        before["runs"] = _runs_signal(root, names)
        details["runNames"] = names
        details["queueSha256"] = hashlib.sha256((root / queue_state.QUEUE).read_bytes()).hexdigest()
        qrows, summary, owners, runs = work.queue_rows(root, data, jobs, now)
        details["queue"] = summary
        sources.update(queue="ok", runs="ok")
        if any(row["state"] == "unknown" for row in qrows):
            sources["runs"] = "partial"
        if runs and jobs and (root / ".jj").exists():
            from factory.briefs import run_record
            listed = subprocess.run(["jj", "--ignore-working-copy", "workspace", "list", "-T",
                                     'name ++ " " ++ target.parents().map(|p| p.commit_id()).join(" ") ++ "\\n"'],
                                    cwd=root, text=True, capture_output=True, timeout=5)
            heads = {workspace: ids for workspace, *ids in
                     (row.split() for row in listed.stdout.splitlines() if row)}
            for run in runs:
                try:
                    record = run_record.Run(root, run).read()
                    # The view has to hold every commit the run stands on: each parent of an open merge.
                    required = set(heads.get(record.get("workspace"), ()))
                    if listed.returncode or (record.get("workspace") and not record.get("landed") and not (
                            required and required <= set(jobs["snapshot"]["queueHeads"]))):
                        if required and not last:
                            _jobs = None  # The run committed after the view was read. Read it again first.
                            raise _Moved("jobs")
                        raise ValueError("required head absent")
                except _Moved:
                    raise
                except Exception:
                    sources["jobs"] = "partial"
                    for row in qrows:
                        if row.get("run") == run:
                            row.update(group="attention", state="unknown", reason="required job head unavailable",
                                       eligible=None)
        rows.extend(qrows)
    except _Moved:
        raise
    except Exception:
        sources.update(queue="unavailable", runs="unknown")
    try:
        details["service"] = _service(writer)
        sources["service"] = "ok" if details["service"]["state"] == "active" else "unavailable"
        if details["service"].get("restart"):
            rows.append(item("service/restart", "attention", "operator", "restart", "check maintenance code", STATUS))
    except ModuleNotFoundError:
        sources["service"] = "not-installed"
    except Exception:
        sources["service"] = "unavailable"
    if jobs:
        try:
            jrows, summary = work.job_rows(root, jobs, now, owners, runs, details.get("service", {}))
            rows.extend(jrows)
            details["pipeline"] = summary
        except Exception:
            sources["jobs"] = "unavailable"
    try:
        from factory.briefs import queue_keeping
        if hasattr(queue_keeping, "keeper_issues"):
            rows.extend(work.keeper_rows(root))
            sources["keeper"] = "ok"
        else:
            sources["keeper"] = "not-installed"
    except Exception:
        sources["keeper"] = "unavailable"
    try:
        mode = writer.mode()
        with writer_ledger.Ledger(writer.directory / "events.sqlite", readonly=True) as ledger:
            ledger.db.execute("BEGIN")
            latest = ledger.last_event() or {}
            cursor = ledger.cursor()
            writer_rows, summary = work.writer_rows(ledger, now, mode["mode"])
            details["writer"] = {**summary, "mode": mode["mode"], "generation": mode["generation"],
                                 "cursor": cursor, "seq": latest.get("seq", 0), "latestEvent": latest.get("id")}
            rows.extend(writer_rows)
            sources["writer"] = "ok" if cursor == before["journal"] else "behind"
    except Exception:
        sources["writer"] = "unavailable"
    if len(rows) > MAX_ROWS:
        raise ValueError("observer row budget exhausted")
    for source, health in sources.items():
        if health not in ("ok", "not-installed", "behind"):    # a ledger that is behind catches up by itself
            rows.append(item("source/" + source, "attention", "watcher", "unknown", f"{source} {health}",
                             {"queue": INTAKE + "list", "runs": INTAKE + "list", "jobs": JOBS}.get(source, STATUS)))
    # Timed eligibility changes without a ledger event or a file write.
    times = [r.get("dueAt", 0) + late for r in rows for late in (0, work.LATE if r["id"].startswith("writer/") else 0)]
    next_due = min((at for at in times if at > now), default=now + EXPIRE)
    meta = {"schema": SCHEMA, "observedAt": now, "expiresAt": now + EXPIRE, "nextDeadline": next_due,
            "boundary": before, "sources": sources, **details}
    return meta, rows


def _publish(writer, root, clock, meta, rows):
    """Install a single immutable file. Existing readers finish on the old inode."""
    from factory.landing.writer_ledger import encoded

    now = meta["observedAt"]
    boundary = meta["boundary"]
    filename = writer.directory / CACHE
    rows.sort(key=lambda r: (GROUPS.index(r["group"]), not r.get("firstGap"),
                             r.get("order", 1 << 30), r.get("dueAt", float("inf")), r.get("seq", 0), r["id"]))
    with tempfile.TemporaryDirectory(dir=writer.directory, prefix="upcoming-") as directory:
        path = Path(directory) / CACHE
        with contextlib.closing(sqlite3.connect(path)) as db:
            db.execute("CREATE TABLE header(meta TEXT)")
            db.execute("CREATE TABLE items(short TEXT UNIQUE,id TEXT UNIQUE,bucket TEXT,brief TEXT,run TEXT,"
                       "job TEXT,consumer TEXT,doc TEXT)")
            db.execute("INSERT INTO header VALUES (?)", (encoded(meta),))
            for row in rows:
                row["key"] = key(row["id"])[:12]
                row["observedAt"] = (meta["jobWatermark"]["observedAt"] if row["id"].startswith(("job/", "jobs/", "readiness/"))
                                     else now)
                row["nextCheck"] = row.get("dueAt") if row.get("dueAt", 0) > now else now + MIN_INTERVAL
                db.execute("INSERT INTO items VALUES (?,?,?,?,?,?,?,?)",
                           (row["key"], row["id"], row["group"], *(row.get(k) for k in FILTERS), encoded(row)))
            db.commit()
        path.chmod(0o600)
        current = _boundary(writer, root, meta.get("runNames", ()))
        if boundary != current:
            raise _Moved(*(k for k in current if current[k] != boundary.get(k)))
        if not now <= clock() < meta["expiresAt"]:
            raise _Moved("clock")
        os.replace(path, filename)


def _unchanged(writer, root, now, detail):
    """Coalesce service copies using the installed boundary, with an idle ceiling."""
    meta = _installed_header(writer, now)
    if not meta:
        return False
    detail["observedAt"] = meta["observedAt"]
    try:
        return (now - meta["observedAt"] < IDLE_INTERVAL
                and now < meta["nextDeadline"] and now - meta["jobWatermark"]["observedAt"] < IDLE_INTERVAL
                and all(health in ("ok", "not-installed") for health in meta["sources"].values())
                and meta["boundary"] == _boundary(writer, root, meta["runNames"]))
    except (AttributeError, sqlite3.Error, OSError, ValueError, TypeError, KeyError):
        return False


def _refresh(writer, *, clock=time.time, read_jobs=_read_jobs, detail=None):
    from factory.briefs import queue_state

    detail = {} if detail is None else detail
    detail.update(outcome="unavailable")
    detail.pop("sources", None)
    root = queue_state.watcher_root(writer.root)
    if root.resolve() != writer.root.resolve() or not writer.directory.is_dir():
        return False
    with (writer.directory / "upcoming.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            detail["outcome"] = "busy"
            return False
        if _unchanged(writer, root, clock(), detail):
            detail["outcome"] = "reused"
            return True
        for last in (False, True):
            try:
                document = _materialize(writer, root, clock, read_jobs, last)
                if not document:
                    detail.update(outcome="unavailable")
                    detail.pop("sources", None)
                    return False
                _publish(writer, root, clock, *document)
                meta, _ = document
                partial = sorted(k for k, v in meta["sources"].items() if v not in ("ok", "not-installed"))
                detail.update(outcome="partial" if partial else "published", observedAt=meta["observedAt"],
                              sources=partial)
                return True
            except _Moved as exc:
                detail.update(outcome="superseded", sources=exc.sources)
            except InterruptedError:
                detail.update(outcome="interrupted")
                detail.pop("sources", None)
        return False


def busy():
    return _REFRESH.locked()


def refresh(writer, *, wait=False):
    """One bounded background refresh, coalesced across ticks and service copies."""
    if not _REFRESH.acquire(blocking=wait):
        return

    def observe():
        global _last, _attempt
        # Rate-limit on start. Long reads must not cost an extra idle interval.
        started = time.monotonic()
        previous = _attempt
        detail = {}
        if previous and previous[0] == writer.directory:
            detail.update({k: previous[1][k] for k in ("lastSuccess", "observedAt") if k in previous[1]})
        try:
            if _refresh(writer, detail=detail):
                detail["lastSuccess"] = time.time()
        except Exception:
            # Observability must not prevent queue work. Existing readers see
            # the original timestamp and eventual expiry, never a fresh idle.
            detail.update(outcome="failed")
            detail.pop("sources", None)
        finally:
            _attempt = (writer.directory, dict(detail, checkedAt=time.time()))
            _last = (started, writer.directory)
            _REFRESH.release()
    if (not wait and _last and _last[1] == writer.directory and
            time.monotonic() - _last[0] < MIN_INTERVAL):
        _REFRESH.release()
        return
    if wait:
        observe()
    else:
        threading.Thread(target=observe, daemon=True, name="upcoming-observer").start()


def _unknown(reason):
    return {"schema": SCHEMA, "state": "unknown", "reason": reason, "items": [], "fallback": FALLBACK}


def _query(db, args):
    clauses, values = [], []
    for field in FILTERS:
        if value := getattr(args, field):
            clauses.append(field + "=?")
            values.append(value)
    if args.attention:
        clauses.append("bucket='attention'")
    if args.item:
        clauses.append("(short=? OR id=?)")
        values.extend((args.item, args.item))
    if not clauses:
        clauses.append("bucket!='settled'")
    where = " FROM items WHERE " + " AND ".join(clauses)
    omitted = dict(db.execute("SELECT bucket,count(*)" + where + " GROUP BY bucket", values))
    shown = []
    for record, in db.execute("SELECT doc" + where + " ORDER BY rowid LIMIT ?", [*values, args.limit]):
        row = json.loads(record)
        omitted[row["group"]] -= 1
        shown.append(row)
    return shown, {k: omitted.get(k, 0) for k in GROUPS}


def _same_deliveries(writer, rows, now, mode):
    """Whether the ledger says the same about these rows NOW. Time alone can change one: it falls due, and later it's late."""
    from factory.briefs import upcoming_work as work
    from factory.landing import writer_ledger

    with writer_ledger.Ledger(writer.directory / "events.sqlite", readonly=True) as ledger:
        ledger.db.execute("BEGIN")
        fresh = {row["id"]: row for row in work.writer_rows(ledger, now, mode, events=[row["event"] for row in rows])[0]}
    facts = lambda row: {k: v for k, v in row.items() if k not in ("key", "observedAt", "nextCheck", "ageSeconds")}
    return all(row["id"] in fresh and facts(fresh[row["id"]]) == facts(row) for row in rows)


def _outdated(writer, rows, meta, current, moved, now):
    """Why one of these rows may have changed since the snapshot: the sources among those that MOVED, or a time that has passed. Without a
    row there is nothing to go by, and any of them may bring one."""
    boundary, found = meta["boundary"], []
    runs = {run for run in {*current["runs"], *boundary["runs"]} if current["runs"].get(run) != boundary["runs"].get(run)}
    deliveries = [row for row in rows if row["id"].startswith("writer/")]
    same = not deliveries or _same_deliveries(writer, deliveries, now, meta["writer"]["mode"])
    for source in moved:
        if source in ("ledger", "journal") and current["ledger"][2] == boundary["ledger"][2]:    # else a restore is under way
            changed = not same
        elif source == "runs":    # jobs wait for each other's results and share requests, so a run can also change the open jobs of another
            changed = any(row.get("run") in runs or row["id"].startswith(("job/", "jobs/", "readiness/")) and row.get("group") != "settled"
                          for row in rows)
        else:
            changed = any((kind := row["id"].partition("/")[0]) in CHANGES.get(source, (kind,)) or source == "jobs" and row.get("batch")
                          for row in rows)
        if changed or not rows:
            found.append(source)
    passed = not same or any(meta["observedAt"] < row.get("dueAt", 0) <= now for row in rows) or not rows and now >= meta["nextDeadline"]
    if now >= meta["expiresAt"]:
        found.append("expired")
    elif passed and not {"ledger", "journal"} & set(found):
        found.append("deadline")
    return found


def read(writer, args, *, clock=time.time):
    """No refresh or acknowledgement. Opening a missing file cannot create it."""
    from factory.briefs import queue_state

    path = writer.directory / CACHE
    try:
        if not path.exists():
            return _unknown("writer uninitialized" if not writer.ref(BASE) else "snapshot unavailable")
        if not _private_cache(path):
            return _unknown("snapshot permissions")
        root = queue_state.watcher_root(writer.root)
        uri = path.absolute().as_uri() + "?mode=ro&immutable=1"
        with contextlib.closing(sqlite3.connect(uri, uri=True)) as db:
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("PRAGMA query_only=ON")
            meta = json.loads(db.execute("SELECT meta FROM header").fetchone()[0])
            if meta["schema"] != SCHEMA:
                return _unknown("incompatible snapshot")
            boundary = meta["boundary"]
            observed = meta["observedAt"]
            now = clock()
            if type(observed) not in (int, float) or not 0 <= observed <= now or not observed < meta["expiresAt"] <= observed + EXPIRE:
                return _unknown("clock or expiry invalid")
            current = _boundary(writer, root, meta.pop("runNames", ()))
            if any(current[k] != boundary[k] for k in ("base", "repository", "protected", "control", "implementation")):
                return _unknown("writer identity or permission changed")
            if not current["line"] or not current["ledger"][0] or not current["queue"]:
                return _unknown("required source missing")
            if not boundary["ledger"][0] or current["ledger"][0][:2] != boundary["ledger"][0][:2]:
                return _unknown("ledger replaced")
            rows, omitted = _query(db, args)
            moved = [key for key in current if current[key] != boundary.get(key)]
            stale = _outdated(writer, rows, meta, current, moved, now)
        if args.item and not rows:
            return _unknown("item not found")
        # After each landing the ledger is behind for a while. Then a new row can be missing, and those that are listed still hold.
        fine = ("ok", "not-installed", *(["behind"] if rows else []))
        partial = sorted(f"{source} {health}" for source, health in meta["sources"].items() if health not in fine)
        return {**meta, "state": "stale" if stale else "partial" if partial else "observed", "ageSeconds": int(now - observed),
                "reasons": stale or partial, "moved": moved, "items": rows, "omitted": omitted,
                **({"fallback": FALLBACK} if stale or partial else {})}
    except Exception:
        # Corrupt or inaccessible metadata must not expose paths or command text.
        return _unknown("cannot verify snapshot")


def human(doc, *, inspect=False):
    if doc["state"] == "unknown":
        return "Unknown · " + doc["reason"] + "\nCheck " + "  |  ".join(doc["fallback"])
    service, writer = doc.get("service", {}), doc.get("writer", {})
    header = (f"Observed {doc['ageSeconds']}s ago   Maintenance {service.get('state', 'unknown')}   "
              f"Polling {writer.get('polling', 'unknown')}   Verification {service.get('verification', 'unknown')}")
    lines = [header]
    if doc["reasons"]:
        lines.append(("STALE" if doc["state"] == "stale" else "INCOMPLETE") + " · verify before acting · " + ", ".join(doc["reasons"]))
    if doc["sources"].get("writer") == "behind" and doc["state"] == "observed":
        lines.append("The newest landing isn't in the ledger yet, so its deliveries can be missing here.")
    if inspect:
        for row in doc["items"]:
            lines.append(json.dumps(row, indent=2, sort_keys=True))
    else:
        read_at = doc["observedAt"] + doc["ageSeconds"]    # one moment for all rows, to the second
        for row in doc["items"]:
            shown = (row.get("case") or row.get("brief") or row.get("job") or row.get("consumer") or row["id"])
            reason, left = row["reason"], ""
            if row.get("batchCounts"):
                reason += " · " + ", ".join(f"{n} {s}" for s, n in row["batchCounts"].items())
            elif row.get("dependency"):
                reason += " · " + row["dependency"]
            elif row.get("nextStep"):
                reason += " · " + row["nextStep"]
            elif doc["state"] != "stale" and (row.get("dueAt") or 0) > read_at:    # a stale list promises nothing
                # Rounded down: the age is too. The thousandth keeps a sum of two times from falling just short of a second.
                left = f" · in {max(1, int(row['dueAt'] - read_at + 0.001))}s"
            lines.append(f"{row['key']}  {row['owner'][:12]:12}  {row['state'][:10]:10}  {shown[:27]:27}  {reason[:55 - len(left)]}{left}")
        if not doc["items"]:
            lines.append("No matching rows in this snapshot.")
        if omitted := [f"{k} {n}" for k, n in doc["omitted"].items() if n]:
            lines.append("Omitted · " + ", ".join(omitted))
        lines.append("Inspect with --item KEY")
    if doc.get("fallback"):
        lines.append("Check " + "  |  ".join(doc["fallback"]))
    return "\n".join(lines)


def run(writer, args):
    doc = read(writer, args)
    print(json.dumps(doc, sort_keys=True) if args.json else human(doc, inspect=bool(args.item)))
    return int(doc["state"] != "observed")
