"""Which number each new finding got, as the main line recorded it."""
import json
from pathlib import Path
import re
import sqlite3

from factory.landing import commit_writer, finding_numbers
from factory.rules import findings
from factory.rules.files import Files

WATCH = [finding_numbers]
OUTSIDE_GIT = True


def recorded(root):
    """Each request that the older side has finished with, and the numbers that the findings waiting at that landing have since then.
    One commit can number the findings of several landings."""
    files = Files(root)
    ledger = commit_writer.Authority(root).directory / "events.sqlite"
    with sqlite3.connect(f"file:{ledger}?mode=ro", uri=True) as db:
        rows = db.execute("""SELECT payload, detail FROM events JOIN deliveries ON event = id
                             WHERE consumer = 'finding-numbers' AND state = 'done' ORDER BY seq""").fetchall()
    for event, found in ((json.loads(a), json.loads(b or "{}")) for a, b in rows):
        if "files" not in found:    # a person settled it
            yield event, None
            continue
        new = findings.waiting(files, event["revision"])
        now = findings.landed(files, found["revision"])[1] if new else {}
        yield event, {"numbers": {entry: now[entry] for entry in new if entry in now}}


def history():
    root = Path(__file__).parents[2]
    files = Files(root)
    for event, answer in recorded(root):
        if answer:
            page, given = findings.landed(files, event["revision"])
            yield event["id"], {"page": re.findall(r"^#+[ \t]+VF-.*$", page, re.M), "given": given}, answer


def answer(findings_there):
    page, given = "\n".join(findings_there["page"]), findings_there["given"]
    new, clashes = finding_numbers.numbers_for(page, given)
    result = {"numbers": new, "clashes": clashes}
    if "citation" in findings_there:
        numbers = {**given, **new}
        links = finding_numbers.link_targets(page, numbers)
        result["citation"] = finding_numbers.rewritten(findings_there["citation"], numbers, links)[0]
    return result
