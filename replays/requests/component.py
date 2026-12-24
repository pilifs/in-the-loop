"""Which requests a landed review answers, and whether a request may replace the one before it, as the commit ledger recorded it."""
import json
from pathlib import Path
import sqlite3

from factory.landing import commit_writer
from factory.rules import review_inputs

WATCH = [review_inputs]
OUTSIDE_GIT = True


def _ledger(root):
    return sqlite3.connect(f"file:{commit_writer.Authority(root).directory / 'events.sqlite'}?mode=ro", uri=True)


def recorded(root):
    """For the dark run: each request in force, and those before it whose review was published. One that was replaced earlier has had no
    effect. The dark run makes the inputs of each again, which a replay may not do."""
    with _ledger(root) as db:
        rows = db.execute("""SELECT id, state, payload, answer FROM commands WHERE kind = 'PrepareReview' AND (state = 'completed'
                             OR state = 'recorded' AND id IN (SELECT command FROM selections)) ORDER BY rowid""").fetchall()
        asked = {name for name, in db.execute("""SELECT json_extract(detail, '$.reviewCommand') FROM deliveries
                                                 WHERE consumer = 'review-intake' AND state = 'done'""")}
    for name, state, payload, answer in rows:
        payload = json.loads(payload)
        # Its name stands for everything that a request rests on. The digest of its folder also covers files that no request depends on,
        # such as an earlier review.md, and the older side freezes the folder a while after the landing.
        rests_on = {k: payload[k] for k in ("plan", "registration", "receipts")} | {"published": state == "completed"}
        yield ({"id": name, "request": name, "revision": json.loads(answer or "{}").get("revision") or payload["source"]},
               rests_on if name in asked else None)    # somebody asked for a few directly, and nobody recorded that


def history():
    root = Path(__file__).parents[2]
    with _ledger(root) as db:
        commands = db.execute("SELECT id, aggregate, state, payload, answer FROM commands WHERE kind = 'PrepareReview' ORDER BY aggregate, generation").fetchall()
        landings = [json.loads(payload) for payload, in db.execute("""SELECT payload FROM events WHERE kind IN ('CommitLanded', 'SubmissionSatisfied')
                                                                      AND json_extract(payload, '$.submission') LIKE 'review%' ORDER BY seq""")]
    answered, before = {}, {}
    for name, case, state, payload, answer in commands:
        payload = json.loads(payload)
        if state == "completed":
            answered.setdefault(json.loads(answer)["submission"], []).append(name)
        now = {k: payload[k] for k in ("plan", "receipts")}
        if case in before:
            yield "request/" + name, {"prior": before[case], "now": now}, {"lost": []}    # it did replace the one before
        before[case] = now
    for landing in landings:
        reviews = landing["evidence"].get("preparedReviews")
        yield landing["id"], {"landing": {"submission": landing["submission"], "evidence": {"preparedReviews": reviews} if reviews else {}}}, {
            "answers": sorted(answered.get(landing["submission"], []))}


def answer(given):
    if "landing" in given:
        return {"answers": review_inputs.answered(given["landing"])}
    return {"lost": review_inputs.lost(given["prior"], given["now"])}
