"""Synthetic trees isolate the decisions. Real receipts do not carry their full source inputs."""
from factory.base import deprecation

WATCH = [deprecation]


def history():
    return iter(())


def answer(given):
    before = given["before"]
    decisions = []
    for edits in given["edits"]:
        candidate = {p: data for p, data in (before | edits).items() if data is not None}
        result = deprecation.replay(before, candidate)
        decisions.append([result["ok"], result["findings"], result["gaps"]])
        if result["ok"]:
            before = candidate
    return decisions
