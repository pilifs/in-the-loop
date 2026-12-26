"""Synthetic windows of Pairs activity. The journal does not store the clock observed at each poll."""
from factory.rules import standing

WATCH = [standing]


def history():
    return iter(())


def answer(given):
    decisions = []
    for moment in given["polls"]:
        idle = standing.idle_seconds(given["offered"], moment, given["changes"])
        previous = given["previous"] + [dict(offered=True, late=idle >= standing.LIMITS["idle"])]
        decisions.append([idle, standing.stop_reason(previous)])
    return decisions
