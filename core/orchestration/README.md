# Core orchestration decisions

Reusable decision rules over explicit observations and versioned policies. The
engine knows nothing about orchestration, and orchestration rules never read a
workspace, provider, clock, queue, or subprocess while deciding.

## Interface and dependencies

- **Owner**: Core (`core/orchestration/`)
- **Runtime library**: [cycle_decision.py](cycle_decision.py) (Python 3.11+ standard library only; zero checkout imports)
- **Public contract**: [cycle-decision.toml](cycle-decision.toml) (`cycle-decision/v1`, `itl-interface/v1`)
- **Reusable contract cases**: [cycle_cases.py](cycle_cases.py) (kept separate from runtime imports; tests required cases and optional policy settings)
- **External bundle export**: [bundle.py](bundle.py) (exports `contracts/cycle-decision.toml`, `providers/component.toml`, `providers/cycle_decision.py`, `cases/cycle_cases.py`, and `bundle.json` digests without checkout imports)
- **Schemas**: `itl-cycle-policy/v1`, `itl-cycle-observation/v1`, `itl-cycle-decision/v1`
- **Effects**: Pure data only. `evaluate` returns requested host effects (`record-decision`, `preserve-context`, `compact`, `recheck-commands`, `summarize`, `continue`, `stop`, `stop-for-attention`); the host owns clocks, thresholds, and dispatch.
- **Compatibility adapter**: [build/orchestration/runs/cycle_decision.py](../../build/orchestration/runs/cycle_decision.py) re-exports the library API and preserves the shell CLI format.

## Example

```python
from core.orchestration.cycle_decision import evaluate, observation, policy

rules = policy(limit=3, idle_unwatched="attention", stop_on_unavailable=False)
obs = observation(committed=False, exhausted=False, stop_requested=False, response="none", unwatched=0)
result = evaluate(obs, rules)
assert result["disposition"] == "attention"
assert "compact" not in result["effects"]
```

## Distribution and compatibility

To assemble a standalone distribution outside this checkout without placing the
repository on `sys.path`:

```sh
itl python --plugins DIST/python
python3 core/orchestration/bundle.py DIST
```

1. `itl python --plugins DIST/python` (from the minimal `--no-default-features`
   engine CLI) exports `itl_plugins.py` alone; `core/engine/` stays independent
   of `core/orchestration/`.
2. `python3 core/orchestration/bundle.py DIST` writes `contracts/cycle-decision.toml`,
   `providers/component.toml`, `providers/cycle_decision.py`, `cases/cycle_cases.py`
   (separate from runtime imports), and `bundle.json` SHA-256 digests.
3. A consumer project points `.itl/plugins.toml` at `contracts/cycle-decision.toml`
   and `providers/component.toml`, binds `itl_plugins.Implementation` to a loader
   that imports `providers/cycle_decision.py` directly, and keeps `cases/cycle_cases.py`
   off the runtime import path.
4. For host compatibility, `decide()` accepts nonpositive integer limits (such as
   `FEATURE_LOOP_UNWATCHED=0` from `llm-dlc/tools/feature-loop.sh`) by clamping them
   to `1` on nonnegative streaks, while `policy()` and `validate_policy()` stay strict
   (`limit >= 1`). Minimal test checkouts built with `factory/copies.py::bring`
   include `core/orchestration/cycle_decision.py` without copying test helpers.

See [test_cycle_decision.py](test_cycle_decision.py).
