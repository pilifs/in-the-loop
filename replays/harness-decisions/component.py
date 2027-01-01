"""A kept decision should still say what it said, and the rule of today should say the same under the policy kept with it."""
from pathlib import Path
import sys

# The rule and the decision are read with engine.python from the checkout that is asked.
code: Path
sys.path.insert(0, str(code))  # noqa: F821  The replay runner sets it.
try:
    from factory.clients import harness_decision, harness_rule
finally:
    sys.path.pop(0)

WATCH = [harness_decision, harness_rule]


def history():
    # Nothing keeps decisions by itself yet.
    return iter(())


def answer(given):
    """For each DECISION the plan that was kept, the rule's answer under the kept policy and under the other TABLES.

    The files that a decision pins change with every edit, so whether it is exact today has no place here."""
    return [compared(row["decision"], row["tables"]) for row in given]


def compared(decision, tables):
    saved = harness_decision.read(decision)
    later = {**saved["policy"], **tables}
    brief = lambda plan: plan["effective"] or plan["reasons"]
    return dict(kept=brief(saved["plan"]), again=brief(harness_decision.again(saved, saved["policy"])),
                later=brief(harness_decision.again(saved, later)),
                changed=[row["name"] for row in harness_decision.policy_changes(saved["policy"], later)])
