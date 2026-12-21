# Replay narrower budget changes from one verified parent

The Rust index validates both policies and every step, then computes restored and remaining effects. The Tika fork restores 465 of 470 requests. All complete receipts matched full replay. On cached local evidence the median first reply took 825 ms and a warm receipt took 5.11 ms.

- [review_benchmark.py](../../../../engine/review_benchmark.py)
- [forks.rs](../../../../engine/src/budget/forks.rs)
- [budget_forks.py](../../../../llm-dlc/tools/loop_review/budget_forks.py)
- [test_loop_engine.py](../../../../llm-dlc/tools/test_loop_engine.py)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "engine/review_benchmark.py": "8873376e47bd1cbee819e7d2a35e3221f2cbbb5e210d88b1b1538fd06c104c7a",
    "engine/src/budget/forks.rs": "743d49a0946fcf6e0edd26dd814d6ce385146d04d2190c86974dca85430906cd",
    "llm-dlc/tools/loop_review/budget_forks.py": "aed9371be10adac431e545a47fbb495a9a6ac18e76c13de2fc4308e3b59ebfe7",
    "llm-dlc/tools/test_loop_engine.py": "c92ceba8bb540efbcf9cafbf4556942d89eb21b7861a229a6be90ddbf11c52ed"
  },
  "id": "restrict-budget-forks",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The Rust index validates both policies and every step, then computes restored and remaining effects. The Tika fork restores 465 of 470 requests. All complete receipts matched full replay. On cached local evidence the median first reply took 825 ms and a warm receipt took 5.11 ms.",
  "title": "Replay narrower budget changes from one verified parent"
}
```
