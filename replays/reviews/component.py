"""Whether a review could be requested for new evidence, or what it waited for, as the commit ledger recorded it."""
import json
from pathlib import Path
import sqlite3

from factory.landing import commit_writer
from factory.rules import reviews
from factory.rules.files import Recorded

WATCH = [reviews]
OUTSIDE_GIT = True

if reviews.__name__ == "writer_review_inputs":  # --code before readiness was a separate function
    from types import SimpleNamespace
    from unittest.mock import patch
    import writer_reviews

    def ready(files, revision, event):
        """Stop the old intake at its request to register, with only the recorded files and revision."""
        reader = SimpleNamespace(call=files.call, command=files.command, ref=lambda _: revision)
        with patch.object(writer_reviews, "register") as register:
            answer = writer_reviews.intake(reader, event)
            return register.call_args.args[2] if register.called else answer
else:
    ready = reviews.ready


def recorded(root):
    """Each piece of evidence that the older side has finished with, with the revision it was asked at, and what it waited for."""
    ledger = commit_writer.Authority(root).directory / "events.sqlite"
    with sqlite3.connect(f"file:{ledger}?mode=ro", uri=True) as db:
        rows = db.execute("""SELECT payload, detail FROM events JOIN deliveries ON event = id
                             WHERE consumer = 'review-intake' AND state IN ('done', 'waiting', 'blocked') ORDER BY seq""").fetchall()
    for event, found in ((json.loads(a), json.loads(b)) for a, b in rows):
        # A blocked one was tried at many revisions, and nobody recorded them. A covered one was never asked about.
        asked = found.get("source") or found.get("state") == "waiting" and found["revision"]
        why = found.get("reason")
        yield event | {"asked": asked}, {"waitsFor": why, "member": found.get("member")} if asked or why else None


def history():
    root = Path(__file__).parents[2]
    for event, answer in recorded(root):
        if event["asked"]:
            given = {"event": {k: event[k] for k in ("case", "job", "receipt", "caller", "callerEntry") if k in event},
                     "revision": event["asked"], "read": {"trees": {}, "blobs": {}}}
            decide(Recorded(given["read"], root), given)
            yield event["id"], given, answer


def decide(files, given):
    found = ready(files, given["revision"], given["event"])
    # The ledger has only the first three. The rest is what the rule says of each folder, and all of its answer.
    folders = [given["event"]["case"], *([given["event"]["caller"] + "/public"] if "caller" in given["event"] else [])]
    return {"waitsFor": found.get("reason"), "member": found.get("member"), "jobs": [job["id"] for job in found.get("jobs", ())],
            "folders": [reviews.classify(files, given["revision"], folder) for folder in folders], "said": found}


def answer(given):
    return decide(Recorded(given["read"]), given)
