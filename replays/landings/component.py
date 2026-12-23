"""What a landing asks for, as the commit ledger recorded it: pages, reviews, and what its job results ask of people."""
from collections import defaultdict
import json
from pathlib import Path
import sqlite3

from factory.landing import commit_writer
from factory.rules import landings, reviews as review_rules
from factory.rules.files import Recorded
import job_attention

if landings.__name__ == "writer_projections":  # --code before the rules moved
    from factory.briefs import writer_attention as attention
else:
    attention = landings

WATCH = [landings, review_rules, job_attention]
OUTSIDE_GIT = True


def history():
    root = Path(__file__).parents[2]
    ledger = commit_writer.Authority(root).directory / "events.sqlite"
    with sqlite3.connect(f"file:{ledger}?mode=ro", uri=True) as db:
        rows = db.execute("""SELECT payload, detail, (SELECT state FROM deliveries n WHERE n.event = id AND n.consumer = 'notify')
                             FROM events JOIN deliveries d ON d.event = id
                             WHERE kind = 'CommitLanded' AND d.consumer = 'projections' AND d.state = 'done' ORDER BY seq""").fetchall()
        facts = db.execute("SELECT payload FROM events WHERE kind = 'JobReceiptObserved'").fetchall()
    jobs = defaultdict(dict)
    for fact in (json.loads(payload) for payload, in facts):
        jobs[fact["revision"]][fact["job"]] = fact["observations"]
    for event, recorded, notified in ((json.loads(a), json.loads(b), c) for a, b, c in rows):
        if "projections" in recorded:  # a few were settled by hand
            event = {k: event.get(k) for k in ("id", "before", "after", "submission")} | {"changedPaths": event["evidence"].get("changedPaths", [])}
            read = {"trees": {}, "blobs": {}}
            decide(Recorded(read, root), event)
            yield event["id"], {"event": event, "read": read}, _decision(**recorded) | ({"jobs": jobs[event["after"]]} if notified == "done" else {})


def decide(files, event):
    event = {**event, "submission": event.get("submission") or "", "evidence": {"changedPaths": event["changedPaths"]}}
    reviews, consumers, problems = landings.wanted(files, event)
    jobs = {receipt.job: attention.receipt_fact("", event["after"], receipt)["observations"]
            for receipt in attention.landed_receipts(files, event["after"], event["changedPaths"])}
    return _decision(reviews, sorted(consumers), problems) | {"jobs": jobs}


def _decision(reviews, projections, ambiguousInputs=()):
    # A receipt is the digest of the whole result, which a trimmed case doesn't have.
    return {"reviews": [{k: v for k, v in r.items() if k != "receipt"} for r in reviews], "projections": projections,
            "ambiguousInputs": list(ambiguousInputs)}


def answer(landing):
    return decide(Recorded(landing["read"]), landing["event"])
