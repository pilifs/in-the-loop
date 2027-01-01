# Core orchestration decisions

Reusable decision rules over explicit observations and versioned policies. The
engine knows nothing about orchestration, and orchestration rules never read a
workspace, provider, clock, queue, or subprocess while deciding.

## Interface and dependencies

- **Owner**: Core (`core/orchestration/`)
- **Runtime library**: [cycle_decision.py](cycle_decision.py) (Python 3.11+ standard library only; zero checkout imports)
- **Public contract**: [cycle-decision.toml](cycle-decision.toml) (`cycle-decision/v1`, `itl-interface/v1`)
- **Reusable contract cases**: [cycle_cases.py](cycle_cases.py) (kept separate from runtime imports; tests required cases and optional policy settings)
- **Schemas**: `itl-cycle-policy/v1`, `itl-cycle-observation/v1`, `itl-cycle-decision/v1`
- **Effects**: Pure data only. `evaluate` returns requested host effects (`record-decision`, `preserve-context`, `compact`, `recheck-commands`, `summarize`, `continue`, `stop`, `stop-for-attention`); the host owns clocks, thresholds, and dispatch.
- **Compatibility adapter**: [factory/briefs/cycle_decision.py](../../factory/briefs/cycle_decision.py) re-exports the library API and preserves the shell CLI format.

## Example

```python
from core.orchestration.cycle_decision import evaluate, observation, policy

rules = policy(limit=3, idle_unwatched="attention", stop_on_unavailable=False)
obs = observation(committed=False, exhausted=False, stop_requested=False, response="none", unwatched=0)
result = evaluate(obs, rules)
assert result["disposition"] == "attention"
assert "compact" not in result["effects"]
```

For contract validation, selection, and replay outside this checkout, export the
plugin client with `itl python --plugins DIR` from the minimal engine CLI and
attach `cycle_decision.evaluate` against [cycle-decision.toml](cycle-decision.toml)
and [cycle_cases.py](cycle_cases.py). See [test_cycle_decision.py](test_cycle_decision.py).
