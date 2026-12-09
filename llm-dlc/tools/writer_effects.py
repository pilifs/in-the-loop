"""Run leased work from admitted events. Reconciliation never executes a delivery."""
from __future__ import annotations

import contextlib
import time

import artifacts
from capture_store import CaptureStore
from commit_writer import WriterError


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


def work(authority, consumer, handler, *, limit=1, lease_seconds=600, event=None):
    receipts = []
    with authority.ledger() as ledger:
        authority.reconcile(ledger)
        for _ in range(limit):
            if authority.mode()["mode"] != "active":
                break
            lease = ledger.claim(consumer, seconds=lease_seconds, event=event)
            if lease is None:
                break
            try:
                result = handler(lease["event"])
            except (OSError, RuntimeError, ValueError, artifacts.Unavailable, artifacts.StoreError) as exc:
                state, result = "retry", {"reason": str(exc)}
            else:
                state = "done"
            accepted = ledger.settle(lease, state, result, delay=min(600, 2 ** min(lease["try"], 9)) if state == "retry" else 0)
            receipts.append({"event": lease["event"]["id"], "consumer": consumer, "state": state if accepted else "lease-lost",
                             "try": lease["try"], "result": result})
    return receipts
