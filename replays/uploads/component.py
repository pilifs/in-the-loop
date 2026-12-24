"""Which session logs have to be in the private archive because of a landing, as the commit ledger and the archive recorded it."""
import json
from pathlib import Path
import sqlite3

import artifacts
from factory.landing import commit_writer
from factory.rules import landings

WATCH = [landings]
OUTSIDE_GIT = True


def recorded(root):
    """Each landing that the older side has finished with, and the logs that it named to the archive. One that the archive never
    confirmed is marked, so that it agrees with no answer. A person can have withdrawn a confirmed one since."""
    ledger = commit_writer.Authority(root).directory / "events.sqlite"
    with sqlite3.connect(f"file:{ledger}?mode=ro", uri=True) as db:
        rows = db.execute("""SELECT payload, detail FROM events JOIN deliveries ON event = id
                             WHERE kind = 'CommitLanded' AND consumer = 'private-transfer' AND state = 'done' ORDER BY seq""").fetchall()
    held = {}
    if (archive := artifacts.home() / "journal.sqlite").is_file():
        with sqlite3.connect(f"file:{archive}?mode=ro", uri=True) as db:
            held = {id_: (session, Path(logical.removesuffix(".gz")).stem, bool(verified), kind)
                    for id_, session, logical, verified, kind in db.execute("SELECT id, session, logical, verified_at, kind FROM occurrences")}
    for event, found in ((json.loads(a), json.loads(b or "{}")) for a, b in rows):
        if "occurrences" not in found:    # a person settled it
            yield event, None
            continue
        logs = [held.get(name, (name, "", False, "")) for name in found["occurrences"]]
        yield event, {"logs": sorted([session, log, *([] if confirmed else ["not confirmed"])] for session, log, confirmed, kind in logs
                                     if kind != "withheld-log")}    # a withheld one was there before the landing


def history():
    for event, answer in recorded(Path(__file__).parents[2]):
        if answer:
            yield event["id"], {"bindings": event["evidence"].get("bindings") or []}, answer


def answer(landing):
    return {"logs": sorted([log["session"], log["log"]] for log in landings.logs({"evidence": landing}))}
