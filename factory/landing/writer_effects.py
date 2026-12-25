"""Run leased work from admitted events. Reconciliation never executes a delivery."""

from __future__ import annotations

import contextlib
import http.client
import json
import sqlite3
import ssl
import sys
import threading
import time
import urllib.error

import artifacts
import served_logs
from capture_store import CaptureStore
from factory.landing import landing_relay
from factory.landing.commit_writer import LINE, WriterError

CONSUMERS = (
    "private-transfer",
    "public-transfer",
    "promotion-finalize",
    "checkpoint",
    "projections",
    "notify",
    "review-intake",
    "disclosure",
    "public-projection",
    "review",
    "classify",
    "candidate-page",
    "metrics",
    "test-costs",
    "script-inventory",
    "finding-numbers",
    "site",
    "poll",
    "wake-queue",
    "launch",
)


MAINTENANCE_DRAIN = ("disclosure", "public-projection", "private-transfer", "notify", "projections", "review-intake", "review")
MAINTENANCE_PROJECTIONS = ("finding-numbers", "test-costs", "script-inventory", "candidate-page", "metrics")
MAINTENANCE_CONSUMERS = MAINTENANCE_DRAIN + MAINTENANCE_PROJECTIONS
LEASE_SECONDS = 300
MAX_RENEWAL_INTERVAL = 100
MAX_RETRIES = 20
MAX_PUBLIC_FAILURES = 7  # Six delays from 2 to 64 seconds allow a two-minute outage.
INTAKE_LIMIT = 32
TRANSIENT_RETRY_MARKERS = (
    "waiting for ",
    "awaiting ",
    "stale",
    "Concurrent checkout",
    "writer generation changed",
)


def _due_consumers(authority, names):
    now = time.time()
    placeholders = ",".join("?" for _ in names)
    with authority.effect_lock(), authority.ledger() as ledger:
        authority.reconcile(ledger)
        if authority.mode()["mode"] != "active":
            return set()
        rows = ledger.db.execute(
            f"""SELECT DISTINCT consumer FROM deliveries
            WHERE consumer IN ({placeholders})
            AND ((state IN ('pending','retry') AND due<=?) OR (state='leased' AND expiry<=?))""",
            (*names, now, now),
        ).fetchall()
        return {row["consumer"] for row in rows}


def _intake_window(authority, *, finish=False):
    """Hold the high watermark across bounded ticks. Later arrivals get their own window."""
    with authority.ledger() as ledger, ledger.transaction():
        db = ledger.db
        name = "maintenance-review-window"
        saved = db.execute("SELECT value FROM progress WHERE name=?", (name,)).fetchone()
        if saved:
            seq, clock = json.loads(saved[0])
        else:
            seq = db.execute("SELECT coalesce(max(seq),0) FROM events").fetchone()[0]
            clock = time.time()
        waiting, due = db.execute("""SELECT count(*),coalesce(sum(d.state!='leased' OR d.expiry<=?),0)
            FROM deliveries d JOIN events e ON d.event=e.id WHERE d.consumer='review-intake' AND e.seq<=?
            AND (d.state='leased' OR (d.state IN ('pending','retry') AND d.due<=?))""",
            (time.time(), seq, clock)).fetchone()
        if finish and not waiting:
            db.execute("DELETE FROM progress WHERE name=?", (name,))
        elif not saved and waiting:
            db.execute("INSERT INTO progress VALUES (?,?)", (name, json.dumps([seq, clock])))
        return waiting, due


def maintenance(services, authority):
    """Drain routine landing effects independently of the operator's dispatcher."""
    authority.baseline()
    try:
        authority.record.tend()
    except Exception as exc:  # the deliveries don't depend on it
        print(f"writer: the landing record was not brought up to date: {exc}", file=sys.stderr)
    landing_relay.deliver(authority, maintenance=True)
    due = _due_consumers(authority, MAINTENANCE_CONSUMERS)
    if not due:
        return []
    receipts = []
    if "notify" in due:
        receipts.extend(consume(services, authority, "notify", 64))
    if "private-transfer" in due:
        # One ledger and reconciliation per burst. Work still fences and settles every cut.
        receipts.extend(consume(services, authority, "private-transfer", 64))
    if "projections" in due:
        receipts.extend(consume(services, authority, "projections", 64))
        due |= _due_consumers(authority, ("review-intake", *MAINTENANCE_PROJECTIONS))
    if due.intersection(("review-intake", "review")):
        pending, ready = _intake_window(authority)
        if ready:
            receipts.extend(consume(services, authority, "review-intake", min(INTAKE_LIMIT, ready)))
        # A live claim inside the snapshot holds publication. Later arrivals
        # cannot starve the ready group by extending this snapshot.
        pending, _ = _intake_window(authority, finish=True)
        if not pending:
            due |= _due_consumers(authority, ("review",))
            if "review" in due:
                receipts.extend(consume(services, authority, "review", 4))
    if due.intersection(("review", "projections")):
        due |= _due_consumers(authority, ("disclosure", "public-projection"))
    if "disclosure" in due:
        receipts.extend(consume(services, authority, "disclosure", 16))
        due |= _due_consumers(authority, ("public-projection",))
    if "public-projection" in due:
        receipts.extend(consume(services, authority, "public-projection", 16))
    for name in MAINTENANCE_PROJECTIONS:
        if name in due:
            receipts.extend(consume(services, authority, name, 1))
    return receipts


# Follow-up work that a person can give to itl, by the name that it has there. This side then only looks whether it has happened.
WORKS = {"private-transfer": "uploads", "finding-numbers": "numbers"}


def acts(authority, consumer):
    """Whether this side carries out such work. Ask under the effects lock, because giving it away needs that lock alone."""
    return WORKS.get(consumer) not in authority.mode().get("itl", ())


def consume(s, authority, name, limit):
    import finding_disclosure
    from publication_guard import projection
    from factory.briefs import writer_attention
    from factory.briefs import writer_polls
    import writer_projections
    from factory.landing import writer_publication
    import writer_reviews
    from factory.briefs import writer_runs

    def launch(event):
        with authority.ledger() as ledger:
            cmd = ledger.command(event["command"])
        return writer_runs.drive(s, authority, cmd)

    mine = lambda: acts(authority, name)  # noqa: E731  asked again for each event
    handlers = {
        "private-transfer": lambda e: transfer(e, mine),
        "public-transfer": lambda e: writer_publication.publish(s, authority, e),
        "promotion-finalize": lambda e: writer_publication.finalize(s, authority, e),
        "checkpoint": lambda e: writer_publication.checkpoint_effect(s, authority, e),
        "projections": lambda e: writer_projections.schedule(authority, e),
        "notify": lambda e: writer_attention.landing(authority, e),
        "review": lambda events: writer_reviews.apply_batch(s, authority, events),
        "disclosure": lambda e: finding_disclosure.deliver(authority, e),
        "public-projection": lambda e: projection.deliver(authority, e),
        "review-intake": lambda e: writer_reviews.intake(authority, e),
        "classify": lambda e: writer_projections.apply_decisions(s, authority, e),
        "site": lambda e: writer_projections.site(authority, e),
        "poll": lambda e: writer_polls.deliver(authority, e),
        "wake-queue": lambda e: writer_polls.from_end(authority, e),
        "launch": launch,
    }
    handler = handlers.get(name, lambda e: writer_projections.render(s, authority, e, mine))
    return work(
        authority,
        name,
        handler,
        limit=limit,
        lease_seconds=LEASE_SECONDS,
        handler_version=writer_reviews.HANDLER if name == "review" else None,
        group_reviews=name == "review",
    )


def log_id(cut):
    """How the archive knows this log: by the ID of an exact copy, or by its session and digest, whatever name it has there."""
    return cut.get("occurrence") or (cut["session"], cut["sha256"])


def held(names, *also):
    """Occurrence ID and state by pinned ID or (session, digest). The same bytes can have different archive paths.
    ALSO names states that count for an observer, such as a withdrawal. This only reads."""
    archive = artifacts.home() / "journal.sqlite"
    if not names or not archive.is_file():
        return {}
    found = {}
    with contextlib.closing(sqlite3.connect(f"file:{archive}?mode=ro", uri=True)) as db:
        db.execute("BEGIN")
        for name in set(names):
            if isinstance(name, str):
                row = db.execute("SELECT id, state FROM occurrences WHERE id=?", (name,)).fetchone()
            else:
                # Use the same indexed lookup and choice of occurrence as Archive._seal_log.
                session, digest = name
                row = db.execute("""SELECT o.id, o.state FROM needs n JOIN occurrences o ON o.id=n.occurrence
                    WHERE n.digest=? AND n.encoding='gzip' AND o.kind='trace-log' AND o.access='ordinary' AND o.session=?
                    ORDER BY o.id LIMIT 1""", (digest, session)).fetchone()
            if row and row[1] in ("remote_verified", *also):
                found[name] = row
    return found


def transfer(event, acts=lambda: True):
    cuts = event.get("evidence", {}).get("bindings", [])
    if not cuts:
        return {"occurrences": [], "verified": 0}
    if not acts():
        names = [log_id(cut) for cut in cuts]
        there = held(names, "withdrawn")
        if not there.keys() >= set(names):
            raise WriterError("awaiting itl, which transfers these logs")
        # Counts and IDs must describe the same archive snapshot.
        gone = sum(there[name][1] == "withdrawn" for name in names)
        return {"occurrences": [there[name][0] for name in names], "verified": len(names) - gone, **({"withdrawn": gone} if gone else {})}
    with contextlib.closing(artifacts.Archive()) as archive:
        occurrences = []
        for cut in cuts:
            occurrence = cut.get("occurrence")
            if not occurrence and cut.get("cutId"):
                record = CaptureStore().assemble(cut["session"], cut["sha256"], cut["cutId"], archive)
                if not record:
                    raise WriterError("archive intake is disabled for " + cut["sha256"])
                occurrence = record["id"]
            if not occurrence:
                raise WriterError("missing local custody for " + cut["sha256"])
            occurrences.append(occurrence)
        waiting = [oid for oid in occurrences if not archive.releasable(oid)]
        if waiting:
            archive.prioritize(waiting)
            archive.upload(only=waiting, deadline=time.time() + 90)
        missing = [oid for oid in occurrences if not archive.releasable(oid)]
        if missing:
            raise WriterError("awaiting verified private transfer for " + ", ".join(missing))
        return {"occurrences": occurrences, "verified": len(occurrences)}


@contextlib.contextmanager
def _renew_while_active(authority, leases, seconds):
    """A live transfer or render can take longer than the crash recovery window."""
    finished = threading.Event()

    def renew():
        while not finished.wait(min(MAX_RENEWAL_INTERVAL, seconds / 3)):
            try:
                # SQLite connections belong to the thread that opened them.
                with authority.ledger() as ledger, ledger.transaction():
                    # Renew every live member, even if an earlier token was lost.
                    if not sum(ledger.renew(lease, seconds) for lease in leases):
                        return
            except sqlite3.OperationalError:
                # Contention can outlast a busy timeout. The next tick and settlement
                # both check the original token and expiry.
                continue

    worker = threading.Thread(target=renew, name="writer-lease", daemon=True)
    worker.start()
    try:
        yield
    finally:
        finished.set()
        worker.join()


def _public_failure(lease, exc):
    """Count consecutive transport failures independently of the delivery's lifetime lease count."""
    transient = isinstance(exc, (served_logs.RetryableRead, TimeoutError, ConnectionError, ssl.SSLError,
                                 urllib.error.URLError, http.client.HTTPException))
    if isinstance(exc, urllib.error.HTTPError):
        transient = exc.code in (408, 429) or exc.code >= 500
    # The served reader can wrap a transport error. A failed certificate check always blocks.
    for error in (exc, exc.__cause__):
        cause = error.reason if isinstance(error, urllib.error.URLError) else error
        if isinstance(cause, ssl.SSLCertVerificationError):
            transient = False
    result = {"reason": str(exc)[:500], "retryable": transient, "retryAfter": getattr(exc, "retry_after", 0)}
    if not transient:
        return "blocked", result
    failures = (lease.get("previous") or {}).get("consecutiveFailures", 0) + 1
    result["consecutiveFailures"] = failures
    return ("retry" if failures < MAX_PUBLIC_FAILURES else "blocked"), result


def _deliver(handler, lease, handler_version):
    try:
        result = handler(lease["event"])
    except Exception as exc:
        if lease["consumer"] == "public-transfer":
            return _public_failure(lease, exc)
        # A long wait for another delivery must not use up the failure allowance.
        reason = str(exc)
        transient = any(marker in reason for marker in TRANSIENT_RETRY_MARKERS)
        previous = lease.get("previous") or {}
        failures = 0 if transient else previous.get("consecutiveFailures", 0) + 1
        result = {"reason": reason}
        if lease["consumer"] == "metrics" and getattr(exc, "upstream_event", None):
            result["upstreamEvent"] = exc.upstream_event
        if failures:
            result["consecutiveFailures"] = failures
        if handler_version:
            result["handlerVersion"] = handler_version
        if failures >= MAX_RETRIES:
            return "blocked", {**result, "maxRetries": MAX_RETRIES}
        return "retry", result
    if lease["consumer"] == "review-intake" and result.get("state") == "waiting":
        return "waiting", result
    return ("blocked" if result.get("state") == "launch_unknown" else "done"), result


def work(authority, consumer, handler, *, limit=1, lease_seconds=600, event=None, handler_version=None,
         group_reviews=False):
    receipts = []
    with authority.effect_lock(), authority.ledger() as ledger:
        authority.reconcile(ledger)
        if handler_version:
            ledger.db.execute(
                """UPDATE deliveries SET due=0 WHERE consumer=? AND state='retry'
                AND COALESCE(json_extract(detail,'$.handlerVersion'),'') != ?""",
                (consumer, handler_version),
            )
        began_pass = time.monotonic()
        for _ in range(limit):
            if consumer == "private-transfer" and receipts and time.monotonic() - began_pass >= 5:
                break
            generation = authority.mode()
            if generation["mode"] != "active":
                break
            if group_reviews and event is None:
                leases = ledger.claim_reviews(lease_seconds)
            else:
                lease = ledger.claim(consumer, seconds=lease_seconds, event=event)
                leases = [lease] if lease else []
            if not leases:
                break
            began = time.monotonic()
            try:
                # Only a proven empty list has no external work. Retain its
                # generation and token checks, without creating a renewal thread.
                empty = consumer == "private-transfer" and leases[0]["event"].get("evidence", {}).get("bindings") == []
                with contextlib.nullcontext() if empty else _renew_while_active(authority, leases, lease_seconds):
                    deliver = handler
                    if group_reviews:
                        try:
                            outcomes = handler([lease["event"] for lease in leases])
                        except Exception as exc:
                            outcomes = {lease["event"]["id"]: exc for lease in leases}

                        def deliver(item):
                            result = outcomes[item["id"]]
                            if isinstance(result, Exception):
                                raise result
                            return result

                    delivered = [(lease, *_deliver(deliver, lease, handler_version)) for lease in leases]
                for lease, state, result in delivered:
                    receipt = _settle(authority, ledger, generation, lease, state, result)
                    receipt["seconds"] = round(time.monotonic() - began, 6)
                    receipt["reasonCode"] = ("upstream" if result.get("upstreamEvent") else
                                             "handler-failure" if result.get("consecutiveFailures") else receipt["state"])
                    receipts.append(receipt)
                if consumer == "private-transfer" and receipts[-1]["state"] != "done":
                    break
            except BaseException:
                for lease in leases:
                    with contextlib.suppress(Exception):
                        ledger.release_lease(lease)
                raise
    return receipts


def _settle(authority, ledger, generation, lease, state, result):
    consumer = lease["consumer"]
    # The matching projection might already have run between observing a missing
    # registration and parking its delivery. Fence that race with admission.
    with authority.lock() if state == "waiting" else contextlib.nullcontext():
        if authority.mode() != generation:
            state, result = "retry", {"reason": "writer generation changed during delivery. Reconcile its receipt"}
        elif state == "waiting" and result["revision"] != authority.ref(LINE):
            state, result = "retry", {"reason": "stale case observation"}
        with ledger.transaction():
            delay = min(600, 2 ** min(lease["try"], 9)) if state == "retry" else 0
            if state == "retry" and consumer == "public-transfer":
                wait = 2 ** result.get("consecutiveFailures", 1)
                delay = min(served_logs.RETRY_AFTER_CEILING, max(wait, result.get("retryAfter") or 0))
            if state == "retry" and (upstream := result.get("upstreamEvent")):
                # Close the observation/parking race in the same transaction
                # that records the wait. A finished upload is sufficient too.
                ready = ledger.db.execute("""SELECT 1 FROM deliveries WHERE consumer='private-transfer'
                    AND event=? AND (state='done' OR json_extract(detail,'$.assembled')=1)""",
                    (upstream,)).fetchone()
                if ready:
                    delay = 0
            assembled = (consumer == "private-transfer" and bool(lease["event"].get("evidence", {}).get("bindings"))
                         and (state == "done" or str(result.get("reason", "")).startswith("awaiting verified private transfer for ")))
            if assembled and state != "done":
                result["assembled"] = True
            accepted = ledger.settle(lease, state, result, delay=delay)
            if accepted and assembled:
                ledger.db.execute("""UPDATE deliveries SET due=0 WHERE consumer='metrics' AND state='retry'
                    AND json_extract(detail,'$.upstreamEvent')=?""", (lease["event"]["id"],))
    return {"event": lease["event"]["id"], "consumer": consumer, "state": state if accepted else "lease-lost",
            "try": lease["try"], "result": result}
