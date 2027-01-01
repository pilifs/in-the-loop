"""Reusable contract cases for `cycle-decision/v1` implementations.

Kept separate from runtime imports so a consumer never loads test cases unless asked.
Standard library only, Python 3.11 or newer.
"""
from __future__ import annotations

POLICY_SCHEMA = "itl-cycle-policy/v1"
OBSERVATION_SCHEMA = "itl-cycle-observation/v1"
DECISION_SCHEMA = "itl-cycle-decision/v1"


def _obs(committed: bool, exhausted: bool, stop_requested: bool, response: str, unwatched: int) -> dict:
    return {
        "schema": OBSERVATION_SCHEMA,
        "committed": committed,
        "exhausted": exhausted,
        "stop_requested": stop_requested,
        "response": response,
        "unwatched": unwatched,
    }


def _pol(limit: int, *, idle_unwatched: str = "attention", stop_on_unavailable: bool = False) -> dict:
    return {
        "schema": POLICY_SCHEMA,
        "limit": limit,
        "idle_unwatched": idle_unwatched,
        "stop_on_unavailable": stop_on_unavailable,
    }


REQUIRED = (
    ("command-stop", _obs(False, True, True, "", 1), _pol(2),
     dict(decision="stop", basis="asked", unwatched=1, disposition="recheck", compact=True)),
    ("count-exhausted", _obs(False, True, False, "", 1), _pol(2),
     dict(decision="not-asked", basis="count", unwatched=1, disposition="recheck", compact=True)),
    ("watcher-stop", _obs(False, False, False, "stop", 2), _pol(2),
     dict(decision="stop", basis="watcher", unwatched=0, disposition="end", compact=True)),
    ("watcher-continue", _obs(False, False, False, "continue", 2), _pol(2),
     dict(decision="continue", basis="watcher", unwatched=0, disposition="continue", compact=True)),
    ("idle-timeout", _obs(False, False, False, "none", 0), _pol(1),
     dict(decision="stop", basis="timeout", unwatched=1, disposition="attention", compact=False)),
    ("idle-unavailable", _obs(False, False, False, "", 1), _pol(2),
     dict(decision="stop", basis="unavailable", unwatched=2, disposition="attention", compact=False)),
    ("committed-timeout-continue", _obs(True, False, False, "none", 0), _pol(2),
     dict(decision="continue", basis="timeout", unwatched=1, disposition="continue", compact=True)),
    ("committed-timeout-limit", _obs(True, False, False, "none", 1), _pol(2),
     dict(decision="stop", basis="timeout", unwatched=2, disposition="end", compact=True)),
)

OPTIONAL_STRICT_UNAVAILABLE = (
    ("strict-unavailable-committed", _obs(True, False, False, "", 0), _pol(3, stop_on_unavailable=True),
     dict(decision="stop", basis="unavailable", unwatched=1, disposition="attention", compact=False)),
    ("strict-unavailable-watcher-resets", _obs(False, False, False, "continue", 2), _pol(3, stop_on_unavailable=True),
     dict(decision="continue", basis="watcher", unwatched=0, disposition="continue", compact=True)),
)

OPTIONAL_IDLE_END = (
    ("idle-end-compacts-and-stops", _obs(False, False, False, "none", 0), _pol(2, idle_unwatched="end"),
     dict(decision="stop", basis="timeout", unwatched=1, disposition="end", compact=True)),
)


def _check_case(issues: list[str], evaluate, name: str, obs: dict, pol: dict, want: dict) -> None:
    try:
        got = evaluate(obs, pol)
    except Exception as exc:
        issues.append(f"{name}: raised {type(exc).__name__}: {exc}")
        return
    if not isinstance(got, dict) or got.get("schema") != DECISION_SCHEMA:
        issues.append(f"{name}: expected schema {DECISION_SCHEMA!r}, got {got!r}")
        return
    for key in ("decision", "basis", "unwatched", "disposition"):
        if got.get(key) != want[key]:
            issues.append(f"{name}: {key} expected {want[key]!r}, got {got.get(key)!r}")
    effects = got.get("effects")
    if not isinstance(effects, list) or not all(isinstance(e, str) for e in effects):
        issues.append(f"{name}: expected list of effect strings, got {effects!r}")
        return
    if ("compact" in effects) != want["compact"]:
        issues.append(f"{name}: compact effect expected {want['compact']}, got {effects!r}")


def problems(evaluate, *, strict_unavailable: bool = True, idle_end: bool = True) -> list[str]:
    """Check an `evaluate(observation, policy)` callable against required and optional cases."""
    issues: list[str] = []
    for name, obs, pol, want in REQUIRED:
        _check_case(issues, evaluate, name, obs, pol, want)
    if strict_unavailable:
        for name, obs, pol, want in OPTIONAL_STRICT_UNAVAILABLE:
            _check_case(issues, evaluate, name, obs, pol, want)
    if idle_end:
        for name, obs, pol, want in OPTIONAL_IDLE_END:
            _check_case(issues, evaluate, name, obs, pol, want)
    for bad_name, obs, pol in (
        ("unknown-response", _obs(True, False, False, "later", 0), _pol(2)),
        ("bool-limit", _obs(True, False, False, "none", 0), {**_pol(2), "limit": True}),
        ("negative-unwatched", {**_obs(True, False, False, "none", 0), "unwatched": -1}, _pol(2)),
    ):
        try:
            evaluate(obs, pol)
        except ValueError:
            continue
        except Exception as exc:
            issues.append(f"{bad_name}: expected ValueError, got {type(exc).__name__}: {exc}")
        else:
            issues.append(f"{bad_name}: invalid input was not refused")
    return issues
