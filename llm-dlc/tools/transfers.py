#!/usr/bin/env python3
"""One transfer budget for this host: every network request of the trace and artifact tools is admitted here.

Before 2026-12-02 each caller throttled itself: `sync.py upload` handled four logs at once, `artifacts.py upload`
eight objects, a promotion ran passes of its own on top, and a commit's uploader ran beside them. Nothing bounded
their sum, and a connection reset could not be told from a host that had too much in flight. This module is the one
bound, and the one place the requests are measured:

  admission   `Budget.admit(endpoint, write=..., size=...)` holds one of REQUESTS slots for as long as a request is
              in flight, and a write holds one of WRITES slots besides. The slots are files locked with flock(2) in
              this host's state folder, so the bound holds across processes and threads, and a process that dies
              gives its slots back with no lease to expire. A request larger than LARGE_BYTES may take all but one
              slot of each kind: a receipt, an intent or a small snapshot always has one to itself, however many
              large objects wait.
  measurement every admitted request is one line in `requests-YYYYMMDD.jsonl`: when it started, how long it waited
              for a slot and how long it took, its endpoint and method, its bytes, its attempt and how it ended.
              `transfers.py report` adds them up: by endpoint, the peak of requests and writes in flight, bytes,
              retries by cause, and from the archive's journal the time from seal to verified custody.
  outcomes    `classify` names how a request ended, the same way for every caller: `ok`, `absent` (confirmed: the
              store answered that there is no such object), `exists` (a create-if-absent write found one),
              `retryable` (a transport failure or a 5xx), `throttled` (the provider said when to come back),
              `unauthorized` (a credential the store refuses: retrying cannot help) and `mismatch` (bytes that are
              not those of their name). `backoff` gives the wait before a retry: exponential, with jitter, under a
              ceiling, and never less than a delay the provider asked for.
  attention   `attention()` lists the cases that need judgment, as data: an integrity failure, a credential the
              store refuses, a transfer still failing at its ceiling, a spool close to its reserve. `transfers.py
              attention` prints them, `jobs/pipeline.py status` shows them to the watcher, and each names the
              commands that would settle it, so that an agent given this surface could work it.

No agent runs any of this (the user, 2026-12-02): the budget is code inside each caller, and the private uploads are
worked by the spool's one uploader, a process started when something is sealed that stays for as long as work is
due (`artifacts.py upload --drain --stay`). It is a host service started on demand, and not a step of the runner's
loop: transfers are due when no job is (a commit seals a transcript and its logs), the runner's loop is the user's
to rework and takes no new duty meanwhile (llm-dlc/operating-notes.md), and a lock the kernel releases needs no
supervisor.

The pilot's settings are four requests in flight and two writes, for this host; change them in `budget.json` in the
state folder, after reading `report`. ITL_TRANSFER_REQUESTS and ITL_TRANSFER_WRITES set a budget that was named
(ITL_TRANSFERS_HOME, or a store on disk: a test's, a rehearsal's) and never the host's own: one process with the
variable set would otherwise have slots the others do not count. Several hosts writing to one account will need the
budget divided between them: nothing here coordinates hosts.

    transfers.py status [--json]      the budget, what is in flight, and what waits in the archive's journal
    transfers.py attention [--json] [--kick]
                                      the cases that need judgment, each with what would settle it; --kick also
                                      starts the uploader when transfers are due and none is at work
    transfers.py report [--days N] [--json]
                                      the measurements: requests by endpoint, peaks, retries, seal-to-verified
    transfers.py retry DIGEST... --reason TEXT
                                      try named objects again now (an intervention: it is counted)

Standard library only.
"""
from __future__ import annotations

import argparse
import artifacts
import fcntl
import json
import os
import sys
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from transfer_budget import (ATTEMPTS_CEILING, BACKOFF_CEILING, EARLIER_SLACK_MS, LARGE_BYTES, RECEIPT_LATE,  # noqa: F401  Others read it through this module.
                             SLOT_HELD_LONG, Budget, Busy, backoff, budget, classify, home, hosts_own, settings)


# --------------------------------------------------------------------------- the measurements

def records(days: float = 7, root: Path | None = None) -> list[dict]:
    root, out = Path(root or home()), []
    since = datetime.now(timezone.utc) - timedelta(days=days)
    for path in sorted(root.glob("requests-*.jsonl")):
        if path.name[9:17] < since.strftime("%Y%m%d"):
            continue
        for line in path.read_text().splitlines():
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if row.get("at", "") >= since.strftime("%Y-%m-%dT%H:%M:%S"):
                out.append(row)
    return out


def percentile(values: list[float], p: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(round(p / 100 * (len(ordered) - 1))))]


def peak(rows: list[dict], only_writes: bool = False) -> int:
    """The most requests (or writes) that held a slot at one moment, from each one's start and the time it held its
    slot (`held_ms`). A line from before that was measured ends EARLIER_SLACK sooner than it says: its time was
    taken after its slot had been given back. The times are UTC and compared as they are, so this machine's time
    zone doesn't matter, and one request can begin at the very microsecond in which another ends."""
    events = []
    for r in rows:
        if only_writes and not r.get("write"):
            continue
        try:
            start = datetime.strptime(r["at"], "%Y-%m-%dT%H:%M:%S.%fZ")  # noqa: DTZ007  Only differences are read.
        except (KeyError, ValueError):
            continue
        held = r["held_ms"] if "held_ms" in r else max(0.0, (r.get("ms") or 0) - EARLIER_SLACK_MS)
        events += [(start, 1), (start + timedelta(milliseconds=held), -1)]
    most = now = 0
    for _, step in sorted(events, key=lambda e: (e[0], e[1])):
        now += step
        most = max(most, now)
    return most


def report(days: float = 7, root: Path | None = None) -> dict:
    rows = records(days, root)
    by = {}
    for r in rows:
        e = by.setdefault(f"{r.get('endpoint')} {r.get('method')}", {"requests": 0, "bytes": 0, "outcomes": {}, "retries": 0, "ms": [], "waited": []})
        e["requests"] += 1
        e["bytes"] += r.get("bytes") or 0
        e["outcomes"][r.get("outcome")] = e["outcomes"].get(r.get("outcome"), 0) + 1
        e["retries"] += (r.get("attempt") or 1) > 1
        e["ms"].append(r.get("ms") or 0)
        e["waited"].append(r.get("waited_ms") or 0)
    endpoints = {name: {"requests": e["requests"], "bytes": e["bytes"], "outcomes": e["outcomes"], "retried": e["retries"],
                        "ms_p50": percentile(e["ms"], 50), "ms_p95": percentile(e["ms"], 95),
                        "waited_ms_p50": percentile(e["waited"], 50), "waited_ms_p95": percentile(e["waited"], 95)}
                 for name, e in sorted(by.items())}
    failed = {}
    for r in rows:
        if r.get("outcome") not in ("ok", "absent", "exists"):
            failed[r.get("outcome")] = failed.get(r.get("outcome"), 0) + 1
    out = {"days": days, "budget": settings(root), "requests": len(rows), "peak_requests_in_flight": peak(rows),
           "peak_writes_in_flight": peak(rows, only_writes=True), "failed_by_cause": failed, "endpoints": endpoints,
           "interventions": len(interventions(days, root))}
    out["custody"] = custody(days)
    return out


def _archive(must: bool = False):
    """The archive's journal on this machine, or None when it has none or capture is off. A journal that is there
    and could not be opened is None too, unless the caller `must` know: then the error is its own."""
    try:
        if artifacts.off() or not (artifacts.home() / "journal.sqlite").exists():
            return None
        return artifacts.Archive()
    except Exception:
        if must:
            raise
        return None


def custody(days: float = 7) -> dict | None:
    """From the archive's journal: how long sealed objects took to be verified in the store, and what still waits,
    by age. None on a machine with no journal."""
    archive = _archive()
    if archive is None:
        return None
    try:
        since = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
        took, parse = [], lambda t: datetime.strptime(t, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp()
        for r in archive.db.execute("SELECT sealed_at, verified_at FROM objects WHERE state='remote_verified' AND verified_at>=?", (since,)):
            took.append(parse(r["verified_at"]) - parse(r["sealed_at"]))
        now, ages = time.time(), {"under 1 h": 0, "1 h to 1 d": 0, "over 1 d": 0}
        pending = archive.db.execute("SELECT sealed_at, stored_bytes FROM objects WHERE state NOT IN ('remote_verified','integrity_failure','withdrawn')").fetchall()
        for r in pending:
            age = now - parse(r["sealed_at"])
            ages["under 1 h" if age < 3600 else "1 h to 1 d" if age < 86400 else "over 1 d"] += r["stored_bytes"]
        return {"verified_objects": len(took), "seal_to_verified_seconds_p50": percentile(took, 50),
                "seal_to_verified_seconds_p95": percentile(took, 95), "pending_objects": len(pending),
                "pending_bytes_by_age": ages}
    finally:
        archive.close()


# --------------------------------------------------------------------------- what needs judgment

def interventions(days: float = 3650, root: Path | None = None) -> list[dict]:
    """What a person or an agent did to a transfer by hand, from the record `retry` keeps."""
    since = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        lines = (Path(root or home()) / "interventions.jsonl").read_text().splitlines()
    except OSError:
        return []
    out = []
    for line in lines:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if row.get("at", "") >= since:
            out.append(row)
    return out


def attention() -> list[dict]:
    """The cases a transfer cannot settle itself, as data: {id, kind, subject, since, detail, settle}. `kind` is one
    of: integrity (the store holds other bytes under an object's name, or a sealed file is gone), authorization
    (the store refuses the credential), stuck (still failing after ATTEMPTS_CEILING attempts, or as many attempts
    of which none recorded how it ended), receipt (an occurrence whose objects are verified and whose receipt has
    kept failing for RECEIPT_LATE), slot (a process has held one of the host's slots for SLOT_HELD_LONG), disk (the
    spool is within twice its reserve of full, so producers are close to being refused), public (the CDN serves
    other bytes under a log's name), journal (it could not be opened), uploader (the uploader that stays on the
    spool runs other code than the default checkout's). Empty when nothing needs anyone."""
    out = []
    tool = "python3 llm-dlc/tools/artifacts.py"
    try:
        archive = _archive(must=True)
    except Exception as e:  # no answer is not "none": what waits and what failed is then not known, and that is a case
        archive = None
        out.append({"id": "journal:unread", "kind": "journal", "subject": "the private archive's journal on this machine", "since": None,
                    "detail": f"it could not be opened ({type(e).__name__}: {str(e)[:200]}): what waits, and what failed, is not known",
                    "settle": [f"{tool} status   # says what is wrong with it"]})
    if archive is not None:
        try:
            for r in archive.db.execute("SELECT * FROM objects WHERE state='integrity_failure' ORDER BY sealed_at LIMIT 50"):
                out.append({"id": f"integrity:{r['digest'][:16]}", "kind": "integrity", "subject": f"object {r['digest']} ({r['access']})",
                            "since": r["sealed_at"], "detail": r["last_error"],
                            "settle": [f"{tool} verify   # is the sealed copy sound", f"{tool} list --digest {r['digest']}   # whose it is"]})
            for r in archive.db.execute("SELECT * FROM objects WHERE state='retryable_error' ORDER BY sealed_at LIMIT 500"):
                error = r["last_error"] or ""
                if "HTTP 401" in error or "HTTP 403" in error or "no credential" in error or "refused" in error:
                    out.append({"id": f"authorization:{r['digest'][:16]}", "kind": "authorization", "subject": f"object {r['digest']} ({r['access']})",
                                "since": r["sealed_at"], "detail": error,
                                "settle": [f"{tool} canary   # which credential the store refuses", "the token files in ~/.config/in-the-loop/ are the user's to replace"]})
                elif r["attempts"] >= ATTEMPTS_CEILING:
                    out.append({"id": f"stuck:{r['digest'][:16]}", "kind": "stuck", "subject": f"object {r['digest']} ({r['access']})",
                                "since": r["sealed_at"], "detail": f"{r['attempts']} attempts; the last: {error}",
                                "settle": [f"python3 llm-dlc/tools/transfers.py retry {r['digest']} --reason TEXT   # once its cause is gone"]})
            # Attempts that never recorded an end: a worker killed each time (out of memory on one large object, say)
            # leaves the object `transferring`, and each lease's end starts another.
            for r in archive.db.execute("SELECT * FROM objects WHERE state='transferring' AND attempts>=? ORDER BY sealed_at LIMIT 50", (ATTEMPTS_CEILING,)):
                out.append({"id": f"stuck:{r['digest'][:16]}", "kind": "stuck", "subject": f"object {r['digest']} ({r['access']})",
                            "since": r["sealed_at"], "detail": f"{r['attempts']} attempts, and none recorded how it ended: its worker died or was "
                                                               f"killed each time ({r['stored_bytes']:,} stored bytes)",
                            "settle": [f"{tool} upload --limit 1   # watch one attempt", f"{tool} list --digest {r['digest']}   # whose it is"]})
            late = datetime.now(timezone.utc) - timedelta(seconds=RECEIPT_LATE)
            for r in archive.receipts_waiting()[:50]:
                try:
                    verified = datetime.strptime(r["verified_at"] or "", "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
                except ValueError:
                    continue
                if verified < late:
                    out.append({"id": f"receipt:{r['id'][-16:]}", "kind": "receipt", "subject": f"occurrence {r['id']}", "since": r["verified_at"],
                                "detail": f"every object is verified in the store, and its receipt is not written: {r['last_error']}",
                                "settle": [f"{tool} upload   # one pass tries it again", f"{tool} canary   # whether the store takes a small put"]})
            status = archive.status()
            free, reserve = status["disk"]["free_bytes"], status["disk"]["reserve_bytes"]
            if reserve and free < 2 * reserve:
                out.append({"id": "disk:spool", "kind": "disk", "subject": status["home"], "since": status["oldest_unverified"],
                            "detail": f"{free:,} bytes free, and a capture is refused under {reserve:,}: {status['exposure']}",
                            "settle": [f"{tool} status", f"{tool} upload --drain   # what is verified can be released by its producer"]})
        finally:
            archive.close()
        try:
                staying = artifacts.uploader_state()
        except Exception:
            staying = None
        if staying and staying["stale"]:
            # An uploader of this code hands over by itself between two passes; one that stays stale is of code from
            # before it could (started before 2026-12-03, or by a checkout that has not taken that change).
            runs = f"code {staying['code'][:12]} from {staying['tool']}" if staying.get("code") else "code from before it recorded which (2026-12-03)"
            out.append({"id": f"uploader:{staying.get('pid') or 'unknown'}", "kind": "uploader", "subject": "the uploader that stays on this spool",
                        "since": staying.get("started_at"),
                        "detail": f"it runs {runs}, and the default checkout's is {staying['default_code'][:12]}: what a landing changed is not "
                                  "what uploads",
                        "settle": ["it ends by itself once nothing waits, after six hours at most, and the next sealing starts the default checkout's",
                                   f"ending it sooner is the user's or the watcher's (process {staying.get('pid') or 'unknown'}: "
                                   f"pgrep -af 'artifacts.py upload'), then: {tool} upload --drain --stay"]})
    try:
        held = budget().held_long(SLOT_HELD_LONG)
    except OSError:
        held = []
    for h in held:
        out.append({"id": f"slot:{h['slot']}", "kind": "slot", "subject": f"transfer slot {h['slot']}", "since": None,
                    "detail": f"process {h['pid']} has held it for {h['seconds'] // 60} min: every other transfer on this host has one slot "
                              "fewer until it ends",
                    "settle": [f"ps -o pid,stat,etime,args -p {h['pid']}   # stopped (T), or hung in a request",
                               "ending that process gives the slot back; it is the user's or the watcher's to end"]})
    try:
        public = json.loads((home() / "public-attention.json").read_text())
    except (OSError, ValueError):
        public = {}
    for key, row in sorted(public.items()):
        out.append({"id": f"public:{key[-16:]}", "kind": "public", "subject": f"log {key}", "since": row.get("at"), "detail": row.get("detail"),
                    "settle": ["python3 llm-dlc/tools/sync.py check --remote   # what the CDN serves under each name",
                               "taking a published log down is the user's (`sync.py unpublish`)"]})
    return out


def note_public(key: str, detail: str | None) -> None:
    """Record (or with no detail, clear) a published log the CDN serves other bytes for: a case for a person."""
    path = home() / "public-attention.json"
    if detail is None and not path.exists():
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path.with_name("public-attention.lock"), "w") as lock:  # two uploads at once: each reads what the other wrote
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            doc = json.loads(path.read_text())
        except (OSError, ValueError):
            doc = {}
        if detail is None:
            if key not in doc:
                return
            doc.pop(key)
        else:
            doc[key] = {"at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "detail": detail[:300]}
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(f".{path.name}.{os.getpid()}.{threading.get_ident()}")
        tmp.write_text(json.dumps(doc, indent=1, sort_keys=True) + "\n")
        os.replace(tmp, path)


def status() -> dict:
    b = budget()
    out = {"home": str(b.root), "budget": b.settings, "in_flight": b.in_flight(), "attention": attention()}
    archive = _archive()
    if archive is not None:
        try:
            rows = archive.db.execute("SELECT state, COUNT(*) n, SUM(stored_bytes) b, MIN(next_try) t FROM objects "
                                      "WHERE state NOT IN ('remote_verified','integrity_failure','withdrawn') GROUP BY state").fetchall()
            out["waiting"] = {r["state"]: {"objects": r["n"], "stored_bytes": r["b"] or 0} for r in rows}
            due = archive.db.execute("SELECT COUNT(*) FROM objects WHERE state IN ('locally_sealed','transferring','retryable_error') "
                                     "AND next_try<=? AND lease_until<=?", (time.time(), time.time())).fetchone()[0]
            out["due_now"] = due
            with open(archive.root / "uploader.lock", "a") as lock:
                try:
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    out["uploader"] = "none at work"
                except BlockingIOError:
                    out["uploader"] = "at work"
        finally:
            archive.close()
    return out


def retry(digests: list[str], reason: str) -> int:
    """Try named objects again now, whatever their backoff: an intervention, which is recorded and counted."""
    archive = _archive()
    if archive is None:
        return 0
    try:
        n = 0
        with archive.transaction():
            for digest in digests:
                n += archive.db.execute("UPDATE objects SET next_try=0, attempts=0 WHERE digest=? AND state='retryable_error'", (digest,)).rowcount
                archive.event(digest, "retry asked by hand", reason[:300])
    finally:
        archive.close()
    row = {"at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "action": "retry", "objects": digests, "reason": reason, "changed": n}
    path = home() / "interventions.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a") as f:
        f.write(json.dumps(row) + "\n")
    return n


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="transfers.py", description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status").add_argument("--json", action="store_true")
    c = sub.add_parser("attention")
    c.add_argument("--json", action="store_true")
    c.add_argument("--kick", action="store_true", help="also start the uploader when transfers are due and none is at work")
    c = sub.add_parser("report")
    c.add_argument("--days", type=float, default=7)
    c.add_argument("--json", action="store_true")
    c = sub.add_parser("retry")
    c.add_argument("digests", nargs="+")
    c.add_argument("--reason", required=True)
    args = p.parse_args(argv)
    if args.cmd == "status":
        doc = status()
        if args.json:
            print(json.dumps(doc, indent=1))
            return 0
        b, f = doc["budget"], doc["in_flight"]
        print(f"budget: {b['requests']} requests in flight, {b['writes']} writes among them; now {f['requests']} and {f['writes']}")
        for state, w in sorted((doc.get("waiting") or {}).items()):
            print(f"  {state:18} {w['objects']:6} object(s)  {w['stored_bytes']:>15,} stored bytes")
        if "uploader" in doc:
            print(f"  due now: {doc['due_now']}; uploader: {doc['uploader']}")
        print(f"  {len(doc['attention'])} case(s) need judgment" + (" (`transfers.py attention`)" if doc["attention"] else ""))
    elif args.cmd == "attention":
        if args.kick:
            doc = status()
            if doc.get("due_now") and doc.get("uploader") == "none at work":
                        artifacts.kick()
        cases = attention()
        if args.json:
            print(json.dumps(cases, indent=1))
            return 0
        for case in cases:
            print(f"{case['kind']}: {case['subject']}, since {case['since']}: {case['detail']}")
            for step in case["settle"]:
                print(f"    {step}")
        print(f"{len(cases)} case(s) need judgment")
    elif args.cmd == "report":
        doc = report(args.days)
        if args.json:
            print(json.dumps(doc, indent=1))
            return 0
        print(f"last {args.days:g} day(s): {doc['requests']} request(s); at most {doc['peak_requests_in_flight']} in flight and "
              f"{doc['peak_writes_in_flight']} write(s) (budget {doc['budget']['requests']} and {doc['budget']['writes']}); "
              f"failed by cause: {doc['failed_by_cause'] or 'none'}; {doc['interventions']} intervention(s) by hand")
        for name, e in doc["endpoints"].items():
            print(f"  {name:34} {e['requests']:6} req  {e['bytes']:>14,} B  p50 {e['ms_p50']} ms  p95 {e['ms_p95']} ms  "
                  f"waited p95 {e['waited_ms_p95']} ms  {e['outcomes']}")
        if c := doc.get("custody"):
            print(f"  seal to verified custody: p50 {c['seal_to_verified_seconds_p50']} s, p95 {c['seal_to_verified_seconds_p95']} s over "
                  f"{c['verified_objects']} object(s); {c['pending_objects']} pending, by age {c['pending_bytes_by_age']}")
    elif args.cmd == "retry":
        print(f"{retry(args.digests, args.reason)} object(s) will be tried again now; recorded as an intervention")
    return 0


if __name__ == "__main__":
    sys.exit(main())
