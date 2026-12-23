"""A brief's step through the queue, as the queue's log recorded it."""
from pathlib import Path

from factory.briefs import queue_history
from factory.briefs import queue_state

WATCH = [queue_state]


def history():
    for row in queue_state.journal_rows(Path(__file__).parents[2]):
        for n, step in enumerate(row.get("operations") or ()):
            # Without the steps the queue no longer takes, and three reviews that never started (queue_history.py).
            if step["event"] not in queue_history.RETIRED and row["id"] not in queue_history.PAIRS:
                yield f"{row['id']}/{n}", {k: step[k] for k in ("input", "event", "actor", "reason", "args")}, step["result"]


def answer(step):
    entry = step["input"]
    queue_history.apply(entry, step["event"], step["actor"], step["reason"], **step["args"])
    return queue_history.subject(entry, step["event"])
