"""harness-plan/v1: what one agent CLI would run for a request, or why not. Starts nothing and decides for no caller yet.

`agent_client.plan` still decides every turn. This says the same through the plugin catalog, and also why the model or
the effort changed. The rule (harness_rule.decide) is written down a second time on purpose, as a comparison:
factory/test_harness_plan.py asks both for every client, model and effort and for the queue's own checks. Only the host's
data is shared: the operator's equivalences (MODELS, AGY_MODELS) and the efforts that agy's models have. To keep a plan
with the policy behind it, see harness_decision.py.

    python3 -m factory.clients.harness_plan --client codex --model claude-opus-5-6 --effort high [--requires queued-role]
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import sys

from engine.python import itl_plugins
from factory.clients import agent_client, harness_plugins
from factory.clients.harness_rule import CAPABILITIES, OFFLINE, QUEUED, decide

SCHEMA = "harness-plan/v1"
EFFORTS = ("low", "medium", "high", "xhigh", "max")
FAMILIES = {"claude-": "claude", "gpt-": "gpt", "gemini-": "gemini", "fixture/": "fixture"}


@dataclass(frozen=True)
class Harness:
    """What one CLI takes. `prefixes` are model names it runs as they are, `tools` what a turn would need installed."""
    prefixes: tuple
    tools: tuple
    efforts: tuple = EFFORTS
    models: tuple = ()           # the only names it takes, if it takes no prefix
    capabilities: tuple = (QUEUED,)


# The implementation of each catalog entry. The catalog names no code to import.
HARNESSES = {
    "harness.claude": Harness(("claude-",), ("claude",)),
    "harness.codex": Harness(("gpt-",), ("codex",), efforts=(*EFFORTS, "ultra")),
    "harness.agy": Harness(("gemini-", "claude-"), ("agy",)),
    **{name: Harness((), ("bwrap", "git"), efforts=("low",), models=("fixture/local",), capabilities=(OFFLINE,))
       for name in ("harness.opencode", "harness.pi")},
}


def equivalences() -> dict:
    """The operator's equivalences by provider: what a client runs for a role that a brief names by another model."""
    return {"harness.codex": agent_client.MODELS, "harness.agy": agent_client.AGY_MODELS}


def policy(provider: str) -> dict:
    """Today's tables for PROVIDER, as the data that the rule works from. A copy, so that a later change leaves it alone."""
    harness = HARNESSES[provider]
    return dict(prefixes=list(harness.prefixes), models=list(harness.models), efforts=list(harness.efforts),
                capabilities=list(harness.capabilities), equivalences=dict(equivalences().get(provider, {})),
                highest=dict(agent_client.AGY_MAX_EFFORT) if provider == "harness.agy" else {}, families=dict(FAMILIES))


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
