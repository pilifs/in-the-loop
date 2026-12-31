"""harness-plan/v1: what one agent CLI would run for a request, or why not. Starts nothing and decides for no caller yet.

`agent_client.plan` still decides every turn. This says the same through the plugin catalog, and also why the model or
the effort changed. The rules here are written down a second time on purpose, as a comparison: factory/test_harness_plan.py
asks both for every client, model and effort and for the queue's own checks. Only the host's data is shared: the operator's
equivalences (MODELS, AGY_MODELS) and the efforts that agy's models have.

    python3 -m factory.clients.harness_plan --client codex --model claude-opus-5-6 --effort high [--requires queued-role]
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import sys
from typing import Callable

from engine.python import itl_plugins
from factory.clients import agent_client, harness_plugins

SCHEMA = "harness-plan/v1"
EFFORTS = ("low", "medium", "high", "xhigh", "max")
QUEUED, OFFLINE = "queued-role", "offline-fixture"  # what a caller can require of a client. Neither is a permission.
CAPABILITIES = (QUEUED, OFFLINE)
FAMILIES = {"claude-": "claude", "gpt-": "gpt", "gemini-": "gemini", "fixture/": "fixture"}


@dataclass(frozen=True)
class Harness:
    """What one CLI takes. `prefixes` are model names it runs as they are, `tools` what a turn would need installed."""
    prefixes: tuple
    tools: tuple
    efforts: tuple = EFFORTS
    models: tuple = ()           # the only names it takes, if it takes no prefix
    capabilities: tuple = (QUEUED,)
    cap: Callable[[str, str], str] | None = None


# The implementation of each catalog entry. The catalog names no code to import.
HARNESSES = {
    "harness.claude": Harness(("claude-",), ("claude",)),
    "harness.codex": Harness(("gpt-",), ("codex",), efforts=(*EFFORTS, "ultra")),
    "harness.agy": Harness(("gemini-", "claude-"), ("agy",), cap=agent_client.agy_effort),
    **{name: Harness((), ("bwrap", "git"), efforts=("low",), models=("fixture/local",), capabilities=(OFFLINE,))
       for name in ("harness.opencode", "harness.pi")},
}


def equivalences() -> dict:
    """The operator's equivalences by provider: what a client runs for a role that a brief names by another model."""
    return {"harness.codex": agent_client.MODELS, "harness.agy": agent_client.AGY_MODELS}


def family(model: str) -> str:
    """The model's own family. The same model through another CLI stays in it, so a change of CLI alone opposes nothing."""
    return next((name for prefix, name in FAMILIES.items() if model.startswith(prefix)), "unknown")


def decide(provider: str, model: str, effort: str, requires=(), mappings: dict | None = None) -> dict:
    """The plan for a listed PROVIDER from the request and the host's MAPPINGS alone."""
    harness = HARNESSES[provider]
    answer = dict(outcome="refused", effective=None, adjustments=[], reasons=[])
    unknown = sorted(set(requires) - set(CAPABILITIES))
    if unknown:
        answer["reasons"].append(f"unknown capability {', '.join(unknown)}: it is one of {', '.join(CAPABILITIES)}")
    answer["reasons"] += [f"{provider} does not support {need}" for need in CAPABILITIES
                          if need in requires and need not in harness.capabilities]
    if effort not in harness.efforts:
        answer["reasons"].append(f"{provider} has no effort {effort!r}: it has {', '.join(harness.efforts)}")
    mapped = (mappings or {}).get(model, model)
    if mapped == model and model not in harness.models and not model.startswith(harness.prefixes):
        taken = harness.models or tuple(prefix + "..." for prefix in harness.prefixes)
        answer["reasons"].append(f"{provider} runs no model for {model!r}: it takes {', '.join(taken)}"
                                 + (f" and the equivalents of {', '.join(sorted(mappings))}" if mappings else ""))
    if answer["reasons"]:
        return answer
    if mapped != model:
        answer["adjustments"].append({"field": "model", "from": model, "to": mapped, "reason": "the operator's equivalence"})
    capped = harness.cap(mapped, effort) if harness.cap else effort
    if capped != effort:
        answer["adjustments"].append({"field": "effort", "from": effort, "to": capped,
                                      "reason": f"the highest effort of {mapped} here"})
    return dict(answer, outcome="proposed", effective=dict(model=mapped, effort=capped, family=family(mapped)))


def propose(client: str, model: str, effort: str, requires=(), root: Path = harness_plugins.ROOT,
            catalog: itl_plugins.Catalog | None = None) -> dict:
    """The plan for a queue's CLIENT name with its provider's identity. A refusal is an answer, not an exception.

    `answers` keeps four facts apart. `available` and `authorized` stay unknown: no tool is looked for, and whether this
    role may use this client is for the host to say, also when it is capable of it."""
    provider = harness_plugins.provider(client)
    selected = (catalog or itl_plugins.load(root)).explain(provider, interface=SCHEMA)
    report = dict(schema=SCHEMA, client=client, provider=provider, version=selected.get("version"),
                  requested=dict(model=model, effort=effort, requires=list(requires)), tools=[], answers=selected["answers"])
    if selected["problems"] or provider not in HARNESSES:
        reasons = selected["problems"] or [f"{provider} is listed, and this build has no implementation of it"]
        return dict(report, outcome="refused", effective=None, adjustments=[], reasons=reasons)
    answer = decide(provider, model, effort, requires, equivalences().get(provider))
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
