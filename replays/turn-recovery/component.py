"""The facts that an interrupted turn leaves should be judged the same way: what may be sent again, what is settled, what is held."""
from pathlib import Path
import sys

code: Path
sys.path.insert(0, str(code))  # noqa: F821  The replay runner sets it.
try:
    from factory.clients import turn_ledger
finally:
    sys.path.pop(0)

WATCH = [turn_ledger]


def history():
    # No ledger is kept of a real turn yet. The saved facts come from rehearsals with the stand-ins.
    return iter(())


def answer(given):
    """The state for each named case. Only `unsent` may be sent again."""
    return {name: turn_ledger.judge(facts)[0] for name, facts in given.items()}
