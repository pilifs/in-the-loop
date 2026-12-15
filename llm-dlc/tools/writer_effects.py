"""Run leased work from admitted events. Reconciliation never executes a delivery."""

from __future__ import annotations

import contextlib
import sqlite3
import threading
import time

import artifacts
from capture_store import CaptureStore
from commit_writer import LINE, WriterError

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


def maintenance(services, authority):
    """Drain routine landing effects independently of the operator's dispatcher."""
    authority.baseline()
    due = _due_consumers(authority, MAINTENANCE_CONSUMERS)
    if not due:
        return []
    receipts = []
    if "private-transfer" in due:
        # Drain all assembled cuts before projections/metrics run so a multi-commit burst
        # does not render metrics ahead of an unassembled cut. Stop early on retry so an
        # offline archive upload does not stall the whole maintenance tick.
        for _ in range(64):
            batch = consume(services, authority, "private-transfer", 1)
            if not batch:
                break
            receipts.extend(batch)
            if batch[-1]["state"] != "done":
                break
    for name in ("notify", "projections"):
        if name in due:
            receipts.extend(consume(services, authority, name, 64))
    if "projections" in due:
        due |= _due_consumers(authority, ("review-intake", *MAINTENANCE_PROJECTIONS))
    if "review-intake" in due:
        # Finish this snapshot before choosing review groups. A single landing
        # can supply several intake records for each case of a large brief.
        with authority.ledger() as ledger:
            now = time.time()
            count = ledger.db.execute("""SELECT count(*) FROM deliveries WHERE consumer='review-intake'
                AND ((state IN ('pending','retry') AND due<=?) OR (state='leased' AND expiry<=?))""",
                (now, now)).fetchone()[0]
        receipts.extend(consume(services, authority, "review-intake", count))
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


def consume(s, authority, name, limit):
    import finding_disclosure
    from publication_guard import projection
    import writer_attention
    import writer_polls
    import writer_projections
    import writer_publication
    import writer_reviews
    import writer_runs

    def launch(event):
        with authority.ledger() as ledger:
            cmd = ledger.command(event["command"])
        return writer_runs.drive(s, authority, cmd)

    handlers = {
        "private-transfer": transfer,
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
    handler = handlers.get(name, lambda e: writer_projections.render(s, authority, e))
    return work(
        authority,
        name,
        handler,
        limit=limit,
        lease_seconds=LEASE_SECONDS,
        handler_version=writer_reviews.HANDLER if name == "review" else None,
        group_reviews=name == "review",
    )


def transfer(event):
    cuts = event.get("evidence", {}).get("bindings", [])
    if not cuts:
        return {"occurrences": [], "verified": 0}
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


def _deliver(handler, lease, handler_version):
    try:
        result = handler(lease["event"])
    except Exception as exc:
        # A long wait for another delivery must not use up the failure allowance.
        reason = str(exc)
        transient = any(marker in reason for marker in TRANSIENT_RETRY_MARKERS)
        previous = lease.get("previous") or {}
        failures = 0 if transient else previous.get("consecutiveFailures", 0) + 1
        result = {"reason": reason}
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
        for _ in range(limit):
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
            try:
                with _renew_while_active(authority, leases, lease_seconds):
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
                    receipts.append(_settle(authority, ledger, generation, lease, state, result))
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
        accepted = ledger.settle(
            lease, state, result, delay=min(600, 2 ** min(lease["try"], 9)) if state == "retry" else 0
        )
    if (
        accepted
        and consumer == "private-transfer"
        and (state == "done" or "awaiting verified private transfer" in str(result.get("reason", "")))
    ):
        ledger.db.execute("UPDATE deliveries SET due=0 WHERE consumer='metrics' AND state='retry'")
    return {"event": lease["event"]["id"], "consumer": consumer, "state": state if accepted else "lease-lost",
            "try": lease["try"], "result": result}
