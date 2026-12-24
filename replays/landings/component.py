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


def recorded(root):
    """Each landing that the older side has finished with, and what the ledger says followed from it."""
    with _ledger(root) as db:
        rows = db.execute("""SELECT payload, d.detail FROM events JOIN deliveries d ON d.event = id
                             JOIN deliveries n ON n.event = id AND n.consumer = 'notify' AND n.state = 'done'
                             WHERE kind = 'CommitLanded' AND d.consumer = 'projections' AND d.state = 'done' ORDER BY seq""").fetchall()
        facts = db.execute("SELECT payload FROM events WHERE kind = 'JobReceiptObserved' ORDER BY seq").fetchall()
    jobs = defaultdict(dict)
    for fact in (json.loads(payload) for payload, in facts):
        jobs[fact["revision"]][fact["job"]] = fact["observations"]
    for event, answer in ((json.loads(a), json.loads(b)) for a, b in rows):
        # A few were settled by hand, without an answer.
        yield event, _decision(**answer) | {"jobs": jobs[event["after"]]} if "projections" in answer else None


def still_open(root, attempts):
    """How many of these requests the ledger has not seen ending."""
    with _ledger(root) as db:
        return len(attempts & {name for name, in db.execute("SELECT id FROM attempts WHERE state = 'recorded'")})


def brief_count(root, submissions):
    """land/RUN/LEG/CHANGE names a run. Its controller knows which brief, if any, that leg belonged to."""
    legs = set()
    for name in submissions:
        match name.split("/"):
            case ["land", run, leg, _]:
                legs.add((run, leg))
    if not legs:
        return 0
    entries = defaultdict(set)
    with _ledger(root) as db:
        for run, leg, entry in db.execute("""SELECT json_extract(payload, '$.run'), json_extract(payload, '$.leg'),
                                              json_extract(payload, '$.entry') FROM commands
                                              WHERE kind='ContinueRun' AND state='completed'"""):
            if (run, str(leg)) in legs:
                entries[run, str(leg)].add(entry)
    return len({entry for names in entries.values() if len(names) == 1 for entry in names if entry})


def _ledger(root):
    return sqlite3.connect(f"file:{commit_writer.Authority(root).directory / 'events.sqlite'}?mode=ro", uri=True)


def history():
    root = Path(__file__).parents[2]
    for event, answer in recorded(root):
        if answer is None:
            continue
        event = {k: event.get(k) for k in ("id", "before", "after", "submission")} | {"changedPaths": event["evidence"].get("changedPaths", [])}
        read = {"trees": {}, "blobs": {}}
        decide(Recorded(read, root), event)
        yield event["id"], {"event": event, "read": read}, answer


def decide(files, event):
    event = {**event, "submission": event.get("submission") or "", "evidence": {"changedPaths": event["changedPaths"]}}
    try:
        reviews, consumers, problems = landings.wanted(files, event)
        wanted = _decision(reviews, sorted(consumers), problems)
    except ValueError as no:
        wanted = {"refused": str(no)}
    jobs, receipts = {}, []
    try:
        for receipt in attention.landed_receipts(files, event["after"], event["changedPaths"]):
            fact = attention.receipt_fact("", event["after"], receipt)
            jobs[receipt.job] = fact["observations"]
            receipts.append({"fields": receipt.fields, "fact": {k: v for k, v in fact.items() if k != "observations"}})
    except ValueError as no:
        receipts.append({"refused": str(no)})
    return wanted | {"jobs": jobs, "receipts": receipts}


def _decision(reviews, projections, ambiguousInputs=()):
    # A receipt is the digest of the whole result, which a trimmed case doesn't have.
    return {"reviews": [{k: v for k, v in r.items() if k != "receipt"} for r in reviews], "projections": projections,
            "ambiguousInputs": list(ambiguousInputs)}


def answer(landing):
    """What one landing asks for. With `each`: which pages every path asks for when it is the only one that changed."""
    files, event = Recorded(landing["read"]), landing["event"]
    if "each" in landing:
        return {path: decide(files, {**event, "changedPaths": [path]})["projections"] for path in landing["each"]}
    return decide(files, event)
