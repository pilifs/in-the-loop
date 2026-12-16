"""Project a checked baseline into three rounds of pure, typed calls.

The host binds each reply to the exact questions and code before returning
a mapping from canonical call bytes to values. Controls and repair probes
can add calls but cannot grant access to a historical response.
"""
import json
import math

from . import encode, implementation, native, rules


def effective(value):
    """The v1 worker commitment uses binary64. Refuse a lossy conversion."""
    if type(value) in (int, float) and value >= 0:
        try:
            number = float(value)
        except OverflowError:
            raise ValueError("worker limit exceeds binary64 range") from None
        if math.isfinite(number) and number == value:
            return number
    raise ValueError("worker limit cannot be represented exactly")


def _project(row):
    fact = row["evidence"]
    warning = None if row["warningGap"] else implementation.warning_input(fact)
    if row["planGap"]:
        return None, warning
    steps = []
    for step in fact["steps"]:
        override = step["explicit"]
        source = {"Call": override} if rules.calls_step(override) else {"Fixed": 0.0}
        steps.append((source, effective(step["timeout"])))
    return (implementation.budget_input(fact), effective(fact["timeout"]), steps), warning


class Calls:
    """Immutable call inventory. All candidate values stay local to replay()."""

    def __init__(self, rows):
        self.rows = rows
        self.index = native.Prepared({"Limits": [_project(r) for r in rows]})
        first, arguments, last, self.positions = self.index.query({"Limits": "Inputs"})
        # Return the caller's original numeric spelling, even for signed zero.
        self.budgets = [tuple(json.loads(k)) for k in first]
        self.keys = [k.encode("ascii") for k in first]
        self.arguments = [json.loads(k) for k in arguments]
        self.warnings = [tuple(json.loads(k)) for k in last]
        self.last = [k.encode("ascii") for k in last]

    def replay(self, rows, ask, project):
        first = ask("budget", self.budgets)
        values = [first[k] for k in self.keys]
        for value in values:
            effective(value)
        pairs, bindings = self.index.query({"Limits": {"Expand": values}})
        calls = [(values[i], self.arguments[j]) for i, j in pairs]
        second = ask("step", calls)
        results = [second[encode(pair)] for pair in calls]
        observed = [effective(v) for v in results]
        changed, admitted, selected = self.index.query({"Limits": {"Resolve": [values, observed]}})
        parts = (0.0 if j is None else results[j] for j in bindings)
        for row, pos, opened, key in zip(rows, self.positions, changed, admitted, strict=True):
            if pos is not None:
                project(row, values[pos], parts)
            # Check the gate against the independently encoded request
            # before asking for any warning.
            if row["open"] != opened or (key is None) != bool(opened or row["warningGap"]):
                raise ValueError("conditional replay differs from the worker request")
        if next(parts, None) is not None:
            raise ValueError("unexpected trailing step answer")
        last = ask("warning", [self.warnings[i] for i in selected])
        return [None if i is None else last[self.last[i]] for i in admitted]


class Reference:
    """Independent scalar reconstruction for the standalone reader."""

    def __init__(self, rows):
        self.rows = rows

    def replay(self, rows, ask, project):
        plans = [r for r in rows if not r["planGap"]]
        calls = [implementation.budget_input(r["evidence"]) for r in plans]
        first = ask("budget", calls)
        values = [first[encode(k)] for k in calls]
        for value in values:
            effective(value)
        steps = [(v, s["explicit"]) for r, v in zip(plans, values)
                 for s in r["evidence"]["steps"] if rules.calls_step(s["explicit"])]
        second = ask("step", steps)
        for row, value in zip(plans, values):
            parts = (second[encode((value, s["explicit"]))] if rules.calls_step(s["explicit"]) else 0.0
                     for s in row["evidence"]["steps"])
            project(row, value, parts)
        supported = [implementation.warning_input(r["evidence"]) if not r["warningGap"] and not r["open"] else None
                     for r in rows]
        last = ask("warning", [key for key in supported if key is not None])
        return [last[encode(key)] if key is not None else None for key in supported]


def prepare(rows):
    return Calls(rows) if native.library() else Reference(rows)
