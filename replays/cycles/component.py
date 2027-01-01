"""An ordered sequence of end-of-cycle observations. Carry the unanswered count across cycles."""
from pathlib import Path
import sys

# Both the extracted rule and the host wrapper are taken from the checkout that is asked.
code: Path
sys.path.insert(0, str(code))  # noqa: F821  The replay runner sets it.
try:
    from core.orchestration import cycle_decision
    from factory.briefs import cycle_decision as host_cycle_decision
finally:
    sys.path.pop(0)

WATCH = [cycle_decision, host_cycle_decision]


def history():
    # A decided event lacks the limit in force and the complete set of commands applied.
    return iter(())


def answer(given):
    rows, streak = [], given.get("unwatched", 0)
    for cycle in given["cycles"]:
        row = cycle_decision.decide(unwatched=streak, limit=given["limit"], **cycle)
        host_row = host_cycle_decision.decide(unwatched=streak, limit=given["limit"], **cycle)
        if row != host_row:
            raise AssertionError(f"core/host cycle_decision mismatch: {row!r} != {host_row!r}")
        rows.append(row)
        streak = row["unwatched"]
    return rows
