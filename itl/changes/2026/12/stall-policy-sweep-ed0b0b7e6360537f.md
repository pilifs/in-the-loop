# Compare the stop decisions behind hundreds of time proposals

Ordinary progress reviews and policy sweeps apply the Rust comparison on verified worker clocks. A sweep can pin the six progress outcomes for every proposal and reopen one through the portable replay path. The runner and original time receipts are unchanged.

- [budgets.rs](../../../../engine/bridge/src/budgets.rs)
- [lib.rs](../../../../engine/bridge/src/lib.rs)
- [review_benchmark.py](../../../../engine/review_benchmark.py)
- [loop.py](../../../../llm-dlc/tools/loop.py)
- [budget_forks.py](../../../../llm-dlc/tools/loop_review/budget_forks.py)
- [progress.md](../../../../llm-dlc/tools/loop_review/progress.md)
- [rules.py](../../../../llm-dlc/tools/loop_review/rules.py)
- [stalls.py](../../../../llm-dlc/tools/loop_review/stalls.py)
- [timing.py](../../../../llm-dlc/tools/loop_review/timing.py)
- [test_loop_budget_sweep.py](../../../../llm-dlc/tools/test_loop_budget_sweep.py)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "engine/bridge/src/budgets.rs": "5e10bd4c588af6f19d52b1a17551ef1bbd6053a0064eea777009d878580b3935",
    "engine/bridge/src/lib.rs": "d25bbbefdaba6a8faa2d4e4c736f2667ff4d5eb263d3cf5c89a82f4c38c8ea4c",
    "engine/review_benchmark.py": "9253eec390625634c1f6d36aee6d4c55f588582b45864b4fe9ada273b10b389b",
    "llm-dlc/tools/loop.py": "94abbae5d8faea96e2ffbfad4ee1368eb1c544b92fa7b2210c1ff3cc6e90e2e8",
    "llm-dlc/tools/loop_review/budget_forks.py": "31b4d2d1e023f70c6d354b69de660a871d70f7e1e8b0baddf54dd501635c5382",
    "llm-dlc/tools/loop_review/progress.md": "86d28240b45991129da1571616db27dc138ebbc0af8189a5b8e3fe843de9abbb",
    "llm-dlc/tools/loop_review/rules.py": "e7f4eb7e3cdc04562fd113914a1f98292d24ec96acce3e4db1d4b403cd5ee0a8",
    "llm-dlc/tools/loop_review/stalls.py": "ef9f949a02a2d1debc2e42108b765f392ccde28e7dca57fa9cdb4481131b9b39",
    "llm-dlc/tools/loop_review/timing.py": "3c2961ce2cf93a8657aaa66a7252e1df5563e896b6313d204ade2490847bc578",
    "llm-dlc/tools/test_loop_budget_sweep.py": "564f795e61350ccc231b294a9aa338285dff847e0661109244a04949c81c7a84"
  },
  "id": "stall-policy-sweep",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Ordinary progress reviews and policy sweeps apply the Rust comparison on verified worker clocks. A sweep can pin the six progress outcomes for every proposal and reopen one through the portable replay path. The runner and original time receipts are unchanged.",
  "title": "Compare the stop decisions behind hundreds of time proposals"
}
```
