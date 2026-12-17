# Compare how many budget changes each reopened question buys

The Rust scope planner chooses changes by job or estimate, respects fixed losses and counts shared questions once. The reader checks every alternative forward and expands the selection as a reproducible scope. Both backends reproduced all 102 sampled pre-change reports.

- [ARCHITECTURE.md](../../../../ARCHITECTURE.md)
- [lib.rs](../../../../engine/bridge/src/lib.rs)
- [review_benchmark.py](../../../../engine/review_benchmark.py)
- [scope.rs](../../../../engine/src/dependencies/scope.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)
- [getintheloop-north-star-2-results.md](../../../../llm-dlc/loops/getintheloop-north-star-2-results.md)
- [dependencies.py](../../../../llm-dlc/tools/loop_review/dependencies.py)
- [paths.py](../../../../llm-dlc/tools/loop_review/paths.py)
- [question_scope.py](../../../../llm-dlc/tools/loop_review/question_scope.py)
- [scope.md](../../../../llm-dlc/tools/loop_review/scope.md)
- [scope_forks.py](../../../../llm-dlc/tools/loop_review/scope_forks.py)
- [test_loop_conditional.py](../../../../llm-dlc/tools/test_loop_conditional.py)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "ARCHITECTURE.md": "038796d771197c735bf122ab95f2fdc66703f86bbe1428eef5e60f1ea58b92a6",
    "engine/bridge/src/lib.rs": "4f9bf32016b795d82c46ba0e6e0c52bcef3549907e010639becef2b52699e7d6",
    "engine/review_benchmark.py": "db5a0ef450e7a44a2314ef49c477b6cec5476578edb674c38280676c289f1234",
    "engine/src/dependencies/scope.rs": "60696fd89941f22b1178d87acb9db192e001e2656aa76e630004d26dd9ae04af",
    "lib/tests/event_engine.rs": "d0fbb5f1b575c5e0aa2b2e27064113101b34c165f0c468c293d8ecb3edbd8098",
    "llm-dlc/loops/getintheloop-north-star-2-results.md": "c51472c465ee50a90852e5e85cf4cbbc2c3cc83a2cd4e3ec7be75694f2cd40c2",
    "llm-dlc/tools/loop_review/dependencies.py": "57c6310e76f33fa80cc6360992c6c7109d29ecb77173cd0e09b5baf1fd1bb7bd",
    "llm-dlc/tools/loop_review/paths.py": "c1f5d5d764ffb27c33115b8715766555ea84876ab0273608808d1e36c2758b13",
    "llm-dlc/tools/loop_review/question_scope.py": "448ea30bdd2b6e557d0a5aaf2d841bd62545087b2bcff91a96449064cc353d3f",
    "llm-dlc/tools/loop_review/scope.md": "bb356583da8fce75678c9c756181fff8ee6c12f93861cadffeca1b46e661ef7b",
    "llm-dlc/tools/loop_review/scope_forks.py": "9cf18f6154d175479715fe0bd7470cd8d0dda9b3634d77b54753a6bd45f8eeb5",
    "llm-dlc/tools/test_loop_conditional.py": "7bddb43c669e73df8f592d8a1869a13151d5fe5af5bb2aa418a9d299d4cdb110"
  },
  "id": "loop-question-tradeoffs",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The Rust scope planner chooses changes by job or estimate, respects fixed losses and counts shared questions once. The reader checks every alternative forward and expands the selection as a reproducible scope. Both backends reproduced all 102 sampled pre-change reports.",
  "title": "Compare how many budget changes each reopened question buys"
}
```
