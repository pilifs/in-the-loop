"""A delayed read and a later handoff in the disposable campaign queue."""
import sys

code: str
sys.path.insert(0, str(code))  # noqa: F821  The replay runner sets it.
try:
    from factory.rules import campaign_receipts as receipts
finally:
    sys.path.pop(0)

WATCH = [receipts]


def history():
    return iter(())


def answer(given):
    start, ordered = given["start"], given["ordered"]
    members = [dict(owner=r, role=r, events=[]) for r in ("worker", "reviewer")]
    recorded = []
    answers = []
    for limit in given["through"]:
        for m in members:
            m["events"] = [e for e in ordered if e["seq"] <= limit and e["role"] == m["role"]]
        changes = receipts.transitions(start, members)
        more = receipts.pending(given["work"], 1, changes, recorded)
        answers.append([dict(status=e["status"], at=e["observed"][-1]["seq"]) for e in more])
        recorded.extend(more)
    return answers
