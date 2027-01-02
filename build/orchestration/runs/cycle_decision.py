"""End of a successful cycle. Keep an unanswered idle session intact for inspection.

Compatibility wrapper over `core/orchestration/cycle_decision.py`.
"""
from __future__ import annotations

from pathlib import Path
import sys

if (root := str(Path(__file__).resolve().parents[3])) not in sys.path:
    sys.path.append(root)

from core.orchestration.cycle_decision import (  # noqa: F401
    DECISION_SCHEMA,
    EFFECTS,
    IDLE_POLICIES,
    OBSERVATION_SCHEMA,
    POLICY_SCHEMA,
    RESPONSES,
    decide,
    evaluate,
    observation,
    policy,
    replay,
    validate_observation,
    validate_policy,
)


if __name__ == "__main__":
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
