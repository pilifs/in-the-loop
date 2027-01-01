"""harness-plan/v1: what one agent CLI would run for a request, or why not. Starts nothing.

`agent_client.plan` decides every turn by the same rule (harness_rule.decide) and the same tables (harness_policy.py), without
the catalog. This says it through the plugin catalog, and also why the model or the effort changed.
factory/test_harness_plan.py asks both for every client, model and effort and for the queue's own checks. To keep a plan with
the policy behind it, see harness_decision.py.

    python3 -m factory.clients.harness_plan --client codex --model claude-opus-5-6 --effort high [--requires queued-role]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from engine.python import itl_plugins
from factory.clients import harness_plugins
from factory.clients.harness_policy import HARNESSES, policy
from factory.clients.harness_rule import CAPABILITIES, OFFLINE, QUEUED, decide  # noqa: F401  Callers name the two capabilities here.

SCHEMA = "harness-plan/v1"
def propose(client: str, model: str, effort: str, requires=(), root: Path = harness_plugins.ROOT,
            catalog: itl_plugins.Catalog | None = None) -> dict:
    """The plan for a queue's CLIENT name with its provider's identity. A refusal is an answer, not an exception.

    `answers` keeps four facts apart. `available` and `authorized` stay unknown: no tool is looked for, and whether this
    role may use this client is for the host to say, also when it is capable of it."""
    provider, requires = harness_plugins.provider(client), list(requires)
    selected = (catalog or itl_plugins.load(root)).explain(provider, interface=SCHEMA)
    report = dict(schema=SCHEMA, client=client, provider=provider, version=selected.get("version"),
                  requested=dict(model=model, effort=effort, requires=requires), tools=[], answers=selected["answers"])
    if selected["problems"] or provider not in HARNESSES:
        reasons = selected["problems"] or [f"{provider} is listed, and this build has no implementation of it"]
        return dict(report, outcome="refused", effective=None, adjustments=[], reasons=reasons)
    answer = decide(provider, model, effort, requires, policy(provider))
    report["answers"] = dict(selected["answers"], capable="yes" if answer["outcome"] == "proposed" else "no")
    report["tools"] = [dict(name=name, found="unknown") for name in HARNESSES[provider].tools]
    return dict(report, **answer)


def as_turn(report: dict) -> dict:
    """A proposed plan in the shape that `agent_client.plan` returns for a client of the queue."""
    asked, given = report["requested"]["model"], report["effective"]
    return {"client": report["client"], "model": given["model"], "effort": given["effort"],
            **({"for": asked} if given["model"] != asked else {})}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python3 -m factory.clients.harness_plan",
                                 description="Show what a client would run for a request, as JSON. Starts nothing. "
                                             "Exits 1 if the request is refused.")
    for name in ("client", "model", "effort"):
        ap.add_argument(f"--{name}", required=True)
    ap.add_argument("--requires", action="append", default=[], help=f"one of {', '.join(CAPABILITIES)}, can be repeated")
    a = ap.parse_args(argv)
    report = propose(a.client, a.model, a.effort, a.requires)
    print(json.dumps(report, indent=2))
    return 0 if report["outcome"] == "proposed" else 1


if __name__ == "__main__":
    sys.exit(main())
