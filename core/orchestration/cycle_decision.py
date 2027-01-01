"""End-of-cycle decision rule over explicit observations and policies.

Pure library code: standard library only, no checkout imports, no filesystem,
clock, provider, queue, or subprocess access while deciding. Can also be run
directly in isolated mode (`python3 -I -S -c ...`) by a loop shell.
"""
from __future__ import annotations

POLICY_SCHEMA = "itl-cycle-policy/v1"
OBSERVATION_SCHEMA = "itl-cycle-observation/v1"
DECISION_SCHEMA = "itl-cycle-decision/v1"

RESPONSES = ("continue", "stop", "none", "")
IDLE_POLICIES = ("attention", "end", "continue")
EFFECTS = {
    "attention": ("record-decision", "preserve-context", "stop-for-attention"),
    "continue": ("record-decision", "compact", "recheck-commands", "continue"),
    "end": ("record-decision", "compact", "recheck-commands", "summarize", "stop"),
    "recheck": ("record-decision", "compact", "recheck-commands"),
}

_POLICY_KEYS = frozenset(("schema", "limit", "idle_unwatched", "stop_on_unavailable"))
_OBSERVATION_KEYS = frozenset(("schema", "committed", "exhausted", "stop_requested", "response", "unwatched"))


def _exact_int(value, name: str, *, minimum: int) -> int:
    if type(value) is not int or value < minimum:
        raise ValueError(f"{name} must be an integer >= {minimum}")
    return value


def _exact_bool(value, name: str) -> bool:
    if type(value) is not bool:
        raise ValueError(f"{name} must be a boolean")
    return value


def policy(*, limit: int, idle_unwatched: str = "attention", stop_on_unavailable: bool = False) -> dict:
    """Build and validate a versioned end-of-cycle policy."""
    return validate_policy({
        "schema": POLICY_SCHEMA,
        "limit": limit,
        "idle_unwatched": idle_unwatched,
        "stop_on_unavailable": stop_on_unavailable,
    })


def validate_policy(rules: dict) -> dict:
    """Validate a plain-data cycle policy mapping and return a normalized copy."""
    if not isinstance(rules, dict):
        raise ValueError("policy must be a mapping")
    unknown = sorted(set(rules) - _POLICY_KEYS)
    if unknown:
        raise ValueError(f"unknown policy field(s): {', '.join(unknown)}")
    if rules.get("schema", POLICY_SCHEMA) != POLICY_SCHEMA:
        raise ValueError(f"expected policy schema {POLICY_SCHEMA!r}")
    if "limit" not in rules:
        raise ValueError("policy missing 'limit'")
    limit = _exact_int(rules["limit"], "limit", minimum=1)
    idle = rules.get("idle_unwatched", "attention")
    if not isinstance(idle, str) or idle not in IDLE_POLICIES:
        raise ValueError(f"idle_unwatched must be one of {', '.join(IDLE_POLICIES)}")
    stop_unavail = _exact_bool(rules.get("stop_on_unavailable", False), "stop_on_unavailable")
    return {
        "schema": POLICY_SCHEMA,
        "limit": limit,
        "idle_unwatched": idle,
        "stop_on_unavailable": stop_unavail,
    }


def observation(*, committed: bool, exhausted: bool, stop_requested: bool, response: str, unwatched: int) -> dict:
    """Build and validate a versioned end-of-cycle observation."""
    return validate_observation({
        "schema": OBSERVATION_SCHEMA,
        "committed": committed,
        "exhausted": exhausted,
        "stop_requested": stop_requested,
        "response": response,
        "unwatched": unwatched,
    })


def validate_observation(observed: dict) -> dict:
    """Validate a plain-data cycle observation mapping and return a normalized copy."""
    if not isinstance(observed, dict):
        raise ValueError("observation must be a mapping")
    unknown = sorted(set(observed) - _OBSERVATION_KEYS)
    if unknown:
        raise ValueError(f"unknown observation field(s): {', '.join(unknown)}")
    if observed.get("schema", OBSERVATION_SCHEMA) != OBSERVATION_SCHEMA:
        raise ValueError(f"expected observation schema {OBSERVATION_SCHEMA!r}")
    missing = [key for key in ("committed", "exhausted", "stop_requested", "response", "unwatched") if key not in observed]
    if missing:
        raise ValueError(f"observation missing {', '.join(missing)}")
    committed = _exact_bool(observed["committed"], "committed")
    exhausted = _exact_bool(observed["exhausted"], "exhausted")
    stop_requested = _exact_bool(observed["stop_requested"], "stop_requested")
    response = observed["response"]
    if not isinstance(response, str) or response not in RESPONSES:
        raise ValueError("unknown conductor response")
    unwatched = _exact_int(observed["unwatched"], "unwatched", minimum=0)
    return {
        "schema": OBSERVATION_SCHEMA,
        "committed": committed,
        "exhausted": exhausted,
        "stop_requested": stop_requested,
        "response": response,
        "unwatched": unwatched,
    }


def evaluate(observed: dict, rules: dict) -> dict:
    """Return a versioned decision with disposition, basis, updated streak and host effect requests."""
    obs = validate_observation(observed)
    pol = validate_policy(rules)
    unwatched = obs["unwatched"]
    if obs["exhausted"]:
        decision = "stop" if obs["stop_requested"] else "not-asked"
        basis = "asked" if obs["stop_requested"] else "count"
        disposition = "recheck"
    elif obs["response"] in ("continue", "stop"):
        decision = obs["response"]
        basis = "watcher"
        unwatched = 0
        disposition = "end" if obs["response"] == "stop" else "continue"
    else:
        unwatched += 1
        basis = "timeout" if obs["response"] else "unavailable"
        if pol["stop_on_unavailable"] and obs["response"] == "":
            disposition = "attention"
        elif not obs["committed"]:
            if pol["idle_unwatched"] == "continue":
                disposition = "end" if unwatched >= pol["limit"] else "continue"
            else:
                disposition = pol["idle_unwatched"]
        elif unwatched >= pol["limit"]:
            disposition = "end"
        else:
            disposition = "continue"
        decision = "continue" if disposition == "continue" else "stop"
    return {
        "schema": DECISION_SCHEMA,
        "decision": decision,
        "basis": basis,
        "unwatched": unwatched,
        "disposition": disposition,
        "effects": list(EFFECTS[disposition]),
    }


def replay(cycles, *, rules: dict, unwatched: int = 0) -> list[dict]:
    """Evaluate an ordered sequence of cycle observations, carrying the unanswered count across cycles."""
    pol = validate_policy(rules)
    streak = _exact_int(unwatched, "unwatched", minimum=0)
    rows = []
    for cycle in cycles:
        if not isinstance(cycle, dict):
            raise ValueError("each cycle must be a mapping")
        row = evaluate({**cycle, "unwatched": streak}, pol)
        rows.append(row)
        streak = row["unwatched"]
    return rows


def decide(*, committed: bool, exhausted: bool, stop_requested: bool, response: str, unwatched: int, limit: int) -> dict:
    """Host-policy end-of-cycle decision. 'none' means timeout, empty means unavailable.

    Preserves legacy host compatibility for nonpositive integer limits (such as
    FEATURE_LOOP_UNWATCHED=0) by clamping them to 1 for nonnegative streaks,
    while keeping `policy()` / `validate_policy()` strict (`limit >= 1`).
    Commands can change the remaining count during compaction. A count
    or command stop leaves that final check to the loop.
    """
    if type(limit) is not int:
        raise ValueError("limit must be an integer")
    row = evaluate(
        observation(
            committed=committed,
            exhausted=exhausted,
            stop_requested=stop_requested,
            response=response,
            unwatched=unwatched,
        ),
        policy(limit=limit if limit >= 1 else 1),
    )
    return {
        "decision": row["decision"],
        "basis": row["basis"],
        "unwatched": row["unwatched"],
        "disposition": row["disposition"],
    }


if __name__ == "__main__":
    import sys

    committed, left, requested, response, streak, limit = sys.argv[1:]
    result = decide(
        committed=committed == "yes",
        exhausted=left == "0",
        stop_requested=bool(requested),
        response=response,
        unwatched=int(streak),
        limit=int(limit),
    )
    print(result["decision"], result["basis"], result["unwatched"], result["disposition"])
