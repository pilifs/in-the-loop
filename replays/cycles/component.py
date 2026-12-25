"""An ordered sequence of end-of-cycle observations. Carry the unanswered count across cycles."""
from factory.briefs import cycle_decision

WATCH = [cycle_decision]


def history():
    # A decided event lacks the limit in force and the complete set of commands applied.
    return iter(())


def answer(given):
    rows, streak = [], given.get("unwatched", 0)
    for cycle in given["cycles"]:
        row = cycle_decision.decide(unwatched=streak, limit=given["limit"], **cycle)
        rows.append(row)
        streak = row["unwatched"]
    return rows
