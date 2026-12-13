"""Run leased work from admitted events. Reconciliation never executes a delivery."""

from __future__ import annotations

import contextlib
import time

import artifacts
from capture_store import CaptureStore
from commit_writer import WriterError

CONSUMERS = (
    "private-transfer",
    "public-transfer",
    "promotion-finalize",
    "checkpoint",
    "projections",
    "notify",
    "review-intake",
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


def maintenance(services, authority):
    """Drain routine landing effects independently of the operator's dispatcher."""
    authority.baseline()
    receipts = []
    for name in ("private-transfer", "notify", "projections", "finding-numbers",
                 "test-costs", "script-inventory", "candidate-page", "metrics"):
        receipts.extend(consume(services, authority, name, 1))
    return receipts


def consume(s, authority, name, limit):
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
        "review": lambda e: writer_reviews.apply(s, authority, e),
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
        lease_seconds=3600,
        handler_version=writer_reviews.HANDLER if name == "review" else None,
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


def work(authority, consumer, handler, *, limit=1, lease_seconds=600, event=None, handler_version=None):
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
            lease = ledger.claim(consumer, seconds=lease_seconds, event=event)
            if lease is None:
                break
            try:
                result = handler(lease["event"])
            except Exception as exc:
                # This is the independent worker boundary. An unforeseen renderer or transport exception
                # must retain its original input and release the lease for retry after a repair.
                state, result = "retry", {"reason": str(exc)}
                if handler_version:
                    result["handlerVersion"] = handler_version
            else:
                state = "blocked" if result.get("state") == "launch_unknown" else "done"
            if authority.mode() != generation:
                state, result = "retry", {"reason": "writer generation changed during delivery. Reconcile its receipt"}
            accepted = ledger.settle(
                lease, state, result, delay=min(600, 2 ** min(lease["try"], 9)) if state == "retry" else 0
            )
            receipts.append(
                {
                    "event": lease["event"]["id"],
                    "consumer": consumer,
                    "state": state if accepted else "lease-lost",
                    "try": lease["try"],
                    "result": result,
                }
            )
    return receipts
