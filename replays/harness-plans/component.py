"""A client, model and effort should give the same plan as saved, through the catalog and through the client that decides."""
from pathlib import Path
import sys

# The plan resolves its provider with engine.python from the checkout that is asked.
code: Path
sys.path.insert(0, str(code))  # noqa: F821  The replay runner sets it.
try:
    from factory.clients import agent_client, agy_client, harness_plan, harness_rule
finally:
    sys.path.pop(0)

WATCH = [harness_plan, harness_rule, agent_client, agy_client]


def history():
    # A run's record keeps the plan that was made and not the request behind it. Keep made-up requests.
    return iter(())


def answer(given):
    """Each request's plan by the catalog's rules, and `differs` with today's plan if that is another one."""
    return [compared(**request) for request in given]


def compared(client, model, effort, requires=()):
    provider = f"harness.{client}"
    plan = harness_rule.decide(provider, model, effort, requires, harness_plan.policy(provider))
    effective = plan["effective"]
    row = {"plan": f"{effective['model']} {effective['effort']}"} if effective else {"refused": len(plan["reasons"])}
    try:
        today = agent_client.plan(client, model, effort)
        today = f"{today['model']} {today['effort']}"
    except agent_client.Problem:
        today = None
    # Today's plan knows no requirement, so a refusal for one has nothing to differ from.
    return row if requires or today == row.get("plan") else {**row, "differs": today}
