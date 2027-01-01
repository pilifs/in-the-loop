"""The tables behind harness_rule.decide, as plain data for one client. Every launcher and the plugin catalog ask the rule with them.

The operator edits MODELS, AGY_MODELS and EFFORTS in agent_client.py and AGY_MAX_EFFORT in agy_client.py. What a client takes by
its nature is here. This module needs no catalog, so a launcher can load it without one.
"""
from __future__ import annotations

from dataclasses import dataclass

from factory.clients import agent_client
from factory.clients.harness_rule import OFFLINE, QUEUED, decide

EFFORTS = tuple(effort for effort in agent_client.EFFORTS if effort not in agent_client.CODEX_ONLY_EFFORTS)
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
    "harness.codex": Harness(("gpt-",), ("codex",), efforts=agent_client.EFFORTS),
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


ANY = object()  # a part of a request that isn't asked about. None is a value, and a wrong one


def ask(client: str, model=ANY, effort=ANY, requires=()) -> dict:
    """What the rule says to a request for CLIENT today. Without a MODEL or an EFFORT it is asked about the other one alone."""
    provider = f"harness.{client}"
    tables = policy(provider)
    return decide(provider, next(iter((*tables["models"], *tables["prefixes"]))) if model is ANY else model,
                  tables["efforts"][0] if effort is ANY else effort, requires, tables)
