"""Replay competing observations for a single release name without accessing any store."""
from factory.landing import session_inventory

WATCH = [session_inventory]


def history():
    # The private inputs to a parity check are never collected here.
    return iter(())


def answer(given):
    return [list(session_inventory.disposition(observations)) for observations in given]
