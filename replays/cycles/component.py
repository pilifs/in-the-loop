"""An ordered sequence of end-of-cycle observations. Carry the unanswered count across cycles."""
from pathlib import Path
import sys

# Both the extracted rule and the host wrapper are taken from the checkout that is asked.
# Earlier revisions before C2 only have factory/briefs/cycle_decision.py.
code: Path
sys.path.insert(0, str(code))  # noqa: F821  The replay runner sets it.
try:
    from factory.briefs import cycle_decision as host_cycle_decision
    if (code / "core/orchestration/cycle_decision.py").is_file():  # noqa: F821
        from core.orchestration import cycle_decision
        WATCH = [cycle_decision, host_cycle_decision]
    else:
        cycle_decision = host_cycle_decision
        WATCH = [cycle_decision]
finally:
    sys.path.pop(0)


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
