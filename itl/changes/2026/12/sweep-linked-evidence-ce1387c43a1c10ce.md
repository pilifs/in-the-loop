# Follow budget edits through primary inputs and publication context

A shared Rust dependency study returns every linked question state. Across 300 proposals the offline reader reproduced all 306300 states including a resolver edit with 1021 indirect blockers and no new crossings.

- [budgets.rs](../../../../engine/bridge/src/budgets.rs)
- [sweep.rs](../../../../engine/src/budget/sweep.rs)
- [impact.rs](../../../../engine/src/dependencies/impact.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)
- [path_graph.py](../../../../llm-dlc/tools/loop_review/path_graph.py)
- [paths.md](../../../../llm-dlc/tools/loop_review/paths.md)
- [test_loop_budget_sweep.py](../../../../llm-dlc/tools/test_loop_budget_sweep.py)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "engine/bridge/src/budgets.rs": "ac52ba332a1c995fff6e48cf1541112add0867de0d77f17a285e2c6b12730ff0",
    "engine/src/budget/sweep.rs": "586469bf99f06f41ba69de47292fa9f592b17bd1f695474546134b7b1f96b439",
    "engine/src/dependencies/impact.rs": "ae3b3a01b83cdaeb64fa87132abe8ce6d539d6d405d293d62c1d03391e88a22f",
    "lib/tests/event_engine.rs": "d28d37a874f9c3fb00170f88e589f78ba91494df164946e24e1d47bbad2d73b7",
    "llm-dlc/tools/loop_review/path_graph.py": "d2988fe75f4449d652d2dd070ae463dad54b014fbb8cb7d4873cf095e02c662f",
    "llm-dlc/tools/loop_review/paths.md": "187ae518a889b04dd478d994671755ee4f4d360b3d35c14c32c2d451d56768b7",
    "llm-dlc/tools/test_loop_budget_sweep.py": "09b6288ffe21b0d6fc4ba6bb105c5d4bd89e1bd266680d51d06b3467676d2298"
  },
  "id": "sweep-linked-evidence",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "A shared Rust dependency study returns every linked question state. Across 300 proposals the offline reader reproduced all 306300 states including a resolver edit with 1021 indirect blockers and no new crossings.",
  "title": "Follow budget edits through primary inputs and publication context"
}
```
