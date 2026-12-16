# Compare a signed turn edit and a time policy through independent readers

A detached process reproduced an original prompt journal and a changed request without network access. A separate Rust client refused altered outcomes under recomputed hashes. Reusing the budget index reduced the median detailed comparison from 36.81 to 13.27 milliseconds on 4031 jobs, with a smaller change in end-to-end latency.

- [review_benchmark.py](../../../../engine/review_benchmark.py)
- [getintheloop-north-star-2-results.md](../../../../llm-dlc/loops/getintheloop-north-star-2-results.md)
- [turns.md](../../../../llm-dlc/tools/loop_review/turns.md)
- [test_loop_budget_sweep.py](../../../../llm-dlc/tools/test_loop_budget_sweep.py)
- [test_loop_engine.py](../../../../llm-dlc/tools/test_loop_engine.py)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "engine/review_benchmark.py": "b3576c85c55088441384d2319a654adb1d454e7600b60813fc3987148ae7b66a",
    "llm-dlc/loops/getintheloop-north-star-2-results.md": "2e7cc3507ba2c5c411b920472cf64870a1e889e429bc2d898f52673e1841bd1a",
    "llm-dlc/tools/loop_review/turns.md": "99ec9edb91e4d8026e4e964ea07e9f8000fb7b5820b78d2751f86c93cb47af3c",
    "llm-dlc/tools/test_loop_budget_sweep.py": "7617ad79e03c914ca479042fe159c57a0cdac2bfdf6c453c90407174319cbfc4",
    "llm-dlc/tools/test_loop_engine.py": "465bce9a086d7580303f3710754da4c0c15564fc704f8e1e1e58c7e52cbd225e"
  },
  "id": "recovered-turn-evidence",
  "kind": "finding",
  "schema": "itl-change/v1",
  "scope": "A detached process reproduced an original prompt journal and a changed request without network access. A separate Rust client refused altered outcomes under recomputed hashes. Reusing the budget index reduced the median detailed comparison from 36.81 to 13.27 milliseconds on 4031 jobs, with a smaller change in end-to-end latency.",
  "title": "Compare a signed turn edit and a time policy through independent readers"
}
```
