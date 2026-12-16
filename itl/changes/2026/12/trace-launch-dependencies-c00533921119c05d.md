# Explain launch forks on the same graph as worker reviews

Use ordered witnesses to distinguish an earlier shared setup from the session leg that first read it. Both readers preserved 1,679 complete reports across two pinned projections. The adapter rejects prefilled review fields.

- [lib.rs](../../../../engine/bridge/src/lib.rs)
- [dependencies.rs](../../../../engine/src/dependencies.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)
- [path_graph.py](../../../../llm-dlc/tools/loop_review/path_graph.py)
- [phase_replay.py](../../../../llm-dlc/tools/loop_review/phase_replay.py)
- [proof_fork.py](../../../../llm-dlc/tools/loop_review/proof_fork.py)
- [test_loop_phases.py](../../../../llm-dlc/tools/test_loop_phases.py)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "engine/bridge/src/lib.rs": "2bf2f409d705b31102deb1929bd1555cd24284511b46952d2f363315b91e7cb4",
    "engine/src/dependencies.rs": "bde16e839352b33143975048a0b26ea718611e5f63f0bbc5ffa611abaf08a4f5",
    "lib/tests/event_engine.rs": "8692b3940e1fe3d82ba79ce7db237594dab9987590dcb6967f719ff98be97a74",
    "llm-dlc/tools/loop_review/path_graph.py": "99029a191dbdae6c4e3da8cf806d532db7e5718746a4bcd6fc11cc4c75f8303d",
    "llm-dlc/tools/loop_review/phase_replay.py": "8360c64de59bba7274a8c296823300bd62e0b5932818d74467af20726cd99d37",
    "llm-dlc/tools/loop_review/proof_fork.py": "5f22205beeeb0b2a2defeeab8e94f0e374a95c81448dd19d262752ea69528eb1",
    "llm-dlc/tools/test_loop_phases.py": "74eadc4a90eef6daf0db5e5c40e019d08ab3700373889eb3a7d7dc14c3d68702"
  },
  "id": "trace-launch-dependencies",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Use ordered witnesses to distinguish an earlier shared setup from the session leg that first read it. Both readers preserved 1,679 complete reports across two pinned projections. The adapter rejects prefilled review fields.",
  "title": "Explain launch forks on the same graph as worker reviews"
}
```
