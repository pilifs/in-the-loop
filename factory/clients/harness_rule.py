"""The one rule for what an agent CLI runs for a request: `decide`, from the request and the host's policy alone.

It reads no table of its own and imports nothing of this repository. So a decision can be worked out again later from the
policy that was kept with it (harness_decision.py), whatever the tables say by then. `agent_client.plan` and
`managed_worker.plan` still decide every turn by their own copy of these rules. Once a switch is approved, they can ask
this one, which doesn't import them, and their copy can go.

A policy is plain data, the same after a round through JSON (harness_plan.policy has the one of today):

    prefixes      model names that the client runs as they are, by their beginning
    models        the only names it takes, if it takes no prefix
    equivalences  what it runs for a role that a brief names by another model
    efforts       what it can be asked for
    highest       the highest effort of a model that has fewer. A higher one is lowered to it
    capabilities  what a caller can require of it
    families      which family a model belongs to, by the longest beginning of its name
"""
from __future__ import annotations

import re

QUEUED, OFFLINE = "queued-role", "offline-fixture"  # what a caller can require of a client. Neither is a permission.
CAPABILITIES = (QUEUED, OFFLINE)
ORDER = ("low", "medium", "high", "xhigh", "max")
_SUFFIX = re.compile(rf"(.+)-(?:{'|'.join(ORDER)})")  # an effort in the name of a model


def family(model: str, families: dict) -> str:
    """The model's own family. The same model through another CLI stays in it, so a change of CLI alone opposes nothing."""
    return max(((len(prefix), name) for prefix, name in families.items() if model.startswith(prefix)), default=(0, "unknown"))[1]


def lowered(model: str, effort: str, highest: dict) -> str:
    named = _SUFFIX.fullmatch(model)
    cap = highest.get(named[1] if named else model)
    return cap if cap and effort in ORDER and ORDER.index(effort) > ORDER.index(cap) else effort


def decide(provider: str, model: str, effort: str, requires, policy: dict) -> dict:
    """The plan for PROVIDER: the effective request with the reason for every adjustment, or the reasons for a refusal."""
    answer = dict(outcome="refused", effective=None, adjustments=[], reasons=[])
    requires = set(requires)
    unknown = sorted(requires - set(CAPABILITIES))
    if unknown:
        answer["reasons"].append(f"unknown capability {', '.join(unknown)}: it is one of {', '.join(CAPABILITIES)}")
    answer["reasons"] += [f"{provider} does not support {need}" for need in CAPABILITIES
                          if need in requires and need not in policy["capabilities"]]
    if effort not in policy["efforts"]:
        answer["reasons"].append(f"{provider} has no effort {effort!r}: it has {', '.join(policy['efforts'])}")
    mappings = policy["equivalences"]
    mapped = mappings.get(model, model)
    if mapped == model and model not in policy["models"] and not model.startswith(tuple(policy["prefixes"])):
        taken = policy["models"] or [prefix + "..." for prefix in policy["prefixes"]]
        answer["reasons"].append(f"{provider} runs no model for {model!r}: it takes {', '.join(taken)}"
                                 + (f" and the equivalents of {', '.join(sorted(mappings))}" if mappings else ""))
    if answer["reasons"]:
        return answer
    if mapped != model:
        answer["adjustments"].append({"field": "model", "from": model, "to": mapped, "reason": "the operator's equivalence"})
    capped = lowered(mapped, effort, policy["highest"])
    if capped != effort:
        answer["adjustments"].append({"field": "effort", "from": effort, "to": capped,
                                      "reason": f"the highest effort of {mapped} here"})
    return dict(answer, outcome="proposed",
                effective=dict(model=mapped, effort=capped, family=family(mapped, policy["families"])))
