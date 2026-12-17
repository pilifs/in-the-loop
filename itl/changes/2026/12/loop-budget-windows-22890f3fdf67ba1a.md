# Find the exact range of earlier thresholds on a prepared history

The Rust budget index locates transitions across a multiplier grid. The time review checks the reported boundaries with the pinned rules and reuses the original verified history at the selected multiplier.

- [budgets.rs](../../../../engine/bridge/src/budgets.rs)
- [review_benchmark.py](../../../../engine/review_benchmark.py)
- [window.rs](../../../../engine/src/budget/sweep/window.rs)
- [comparison.rs](../../../../engine/src/timeout/comparison.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)
- [window.py](../../../../llm-dlc/tools/loop_review/window.py)
- [test_loop_budget_sweep.py](../../../../llm-dlc/tools/test_loop_budget_sweep.py)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "engine/bridge/src/budgets.rs": "9326bc7f5a60507d1667d9883d8d63eddcf3b581f8d3c7349d15a76e3dc91750",
    "engine/review_benchmark.py": "e1b9eb9c7671a2104d9d8297c710e8079f3926ded8b037929cf7cc1e81e2cffd",
    "engine/src/budget/sweep/window.rs": "f1eccb4df62bff71e6a1ca5f774b99d1dafe561c902582947fe6d9c031e2be9c",
    "engine/src/timeout/comparison.rs": "f45980f3ecb941feda0ac87f494ac0d1cbbcfc4ef7f934ab90529f5bd7d9d9d7",
    "lib/tests/event_engine.rs": "39171b246018f26fc3a838a58a61e7a4a967cb6ca2aeba1003a796df745153b6",
    "llm-dlc/tools/loop_review/window.py": "82595082557b3adf17efc2da47de6c788e4cc355e2aac50d580c16e326b9ae2f",
    "llm-dlc/tools/test_loop_budget_sweep.py": "864878d6cca531b7b21f30bee8c4ea40b8aa82e5fcc776903f394c1b9cf24355"
  },
  "id": "loop-budget-windows",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The Rust budget index locates transitions across a multiplier grid. The time review checks the reported boundaries with the pinned rules and reuses the original verified history at the selected multiplier.",
  "title": "Find the exact range of earlier thresholds on a prepared history"
}
```
