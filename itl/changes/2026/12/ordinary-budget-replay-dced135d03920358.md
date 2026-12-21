# Run ordinary time reviews and sweeps on one Rust comparison

The script adapter assigns ordinals, batches progress observations and restores type-sensitive v1 commitments. Source comparisons audit the same baseline. Detailed reviews, sweeps and selected edits reuse a checked index while the independent reader checks sampled choices and reproduces existing signed histories.

- [budgets.rs](../../../../engine/bridge/src/budgets.rs)
- [review_benchmark.py](../../../../engine/review_benchmark.py)
- [budget_forks.py](../../../../llm-dlc/tools/loop_review/budget_forks.py)
- [files.py](../../../../llm-dlc/tools/loop_review/files.py)
- [impact.py](../../../../llm-dlc/tools/loop_review/impact.py)
- [timing.py](../../../../llm-dlc/tools/loop_review/timing.py)
- [test_loop_budget_sweep.py](../../../../llm-dlc/tools/test_loop_budget_sweep.py)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "engine/bridge/src/budgets.rs": "959268fdb66929ca6938f4c4c0a75bf90ce3aacc43ac0546a15725572922a624",
    "engine/review_benchmark.py": "d61f4a3e794b1b8095ec33b5dcbd0d4e3ab9f89f65ec29960bcc2bb751f90c61",
    "llm-dlc/tools/loop_review/budget_forks.py": "93c9c2ef8fe77cefd7f1d8329f0a0d05c2f9f71ec27542c4be58e4e57d13ec70",
    "llm-dlc/tools/loop_review/files.py": "a125ac81b5b08c88f3fa8eebd69d6407f4bb77eed0949981839e036f4f54366a",
    "llm-dlc/tools/loop_review/impact.py": "edaa973c5641e14100597bd7d72906380d9da38e42a937a94bd715d71ab99397",
    "llm-dlc/tools/loop_review/timing.py": "375ccdd469a05cb6645ecde3ba772e92993ee91e1180cba13a9882a5e0d91675",
    "llm-dlc/tools/test_loop_budget_sweep.py": "7617ad79e03c914ca479042fe159c57a0cdac2bfdf6c453c90407174319cbfc4"
  },
  "id": "ordinary-budget-replay",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The script adapter assigns ordinals, batches progress observations and restores type-sensitive v1 commitments. Source comparisons audit the same baseline. Detailed reviews, sweeps and selected edits reuse a checked index while the independent reader checks sampled choices and reproduces existing signed histories.",
  "title": "Run ordinary time reviews and sweeps on one Rust comparison"
}
```
