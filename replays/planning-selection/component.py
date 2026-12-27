"""Which queue positions are reserved by the exact coverage in one reviewed set?"""
from factory.rules import planning_selection

WATCH = [planning_selection]


def history():
    return iter(())  # No live intake or private planning inputs.


def answer(given):
    groups, position = {}, given["last"]
    rows = []
    for decision in given["accepted"]:
        mapping, position = planning_selection.coverage(decision, groups, position)
        rows.append(mapping)
    return dict(coverage=rows, last=position)
