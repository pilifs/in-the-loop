"""The kept streams of a client should be explained the same way: attempts, tools, usage, cost and gaps."""
from pathlib import Path
import sys

# The decoder and the reader are both taken from the checkout that is asked.
code: Path
sys.path.insert(0, str(code))  # noqa: F821  The replay runner sets it.
try:
    from factory.clients import turn_events
finally:
    sys.path.pop(0)

itl_turns = turn_events.itl_turns
WATCH = [turn_events, itl_turns]


def history():
    # A client's stream holds an agent's words and commands. Keep made-up streams.
    return iter(())


def rows(given):
    made = []
    for attempt in given["attempts"]:
        end = attempt["end"]
        made += turn_events.decode(given["client"], attempt["lines"], usd=attempt["usd"],
                                   end=turn_events.MISSED if end == "missed" else end, **attempt["about"])
    return made


def answer(given):
    return itl_turns.explain(rows(given))
