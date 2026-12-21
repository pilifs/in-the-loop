# Review prompt changes and worker dependencies in process

Rust assesses projected streams in the optional observer and during replay. A reusable dependency graph checks alternative changes in batches and traces them to the complete supplied inventory. The interactive reader checks selected budget groups against the original worker decisions.

- [lib.rs](../../../../engine/bridge/src/lib.rs)
- [review_benchmark.py](../../../../engine/review_benchmark.py)
- [budget.rs](../../../../engine/src/budget.rs)
- [dependencies.rs](../../../../engine/src/dependencies.rs)
- [stream.rs](../../../../engine/src/stream.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)
- [dependencies.py](../../../../llm-dlc/tools/loop_review/dependencies.py)
- [native.py](../../../../llm-dlc/tools/loop_review/native.py)
- [scope_forks.py](../../../../llm-dlc/tools/loop_review/scope_forks.py)
- [turn_protocol.py](../../../../llm-dlc/tools/loop_review/turn_protocol.py)
- [turns.py](../../../../llm-dlc/tools/loop_review/turns.py)
- [test_loop_engine.py](../../../../llm-dlc/tools/test_loop_engine.py)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "engine/bridge/src/lib.rs": "b8d669f8df8b94c8f629c3543befcc440b47f538c34d83d2ceb69c3b698da40f",
    "engine/review_benchmark.py": "443c05ca5a0412ad20bde3d413ed2db7efa9ba1c601846b3ec51a18e02ca6df2",
    "engine/src/budget.rs": "87d412aa8fa9bbcc6e2c946c9b025c21b7d9d6f2617fda49676235b06243bd05",
    "engine/src/dependencies.rs": "d6a2cbee715e1b4b09bc01cab6d047ed8a2fa825360659ec703f6cab7e669d38",
    "engine/src/stream.rs": "f34928831e83fa1cffa6848827dcdc752487968fa7607fde5a749214d314432d",
    "lib/tests/event_engine.rs": "e156812a782fa146f22903e04e1b1e29bd1eb6b615671ef1f42ee858a36f71de",
    "llm-dlc/tools/loop_review/dependencies.py": "19dbc3ff5c4b769437f2c2bff191bc76a6a3caf70989acacbb502b755b2df8a9",
    "llm-dlc/tools/loop_review/native.py": "ce70469a1d420b0174c1e166e3930b812bedf5530b769b2f5bd15f38c27d4e2b",
    "llm-dlc/tools/loop_review/scope_forks.py": "7d4e55636f018aea1b3180eee086c826c79a2ea3d59599ff1eb457e081792f3c",
    "llm-dlc/tools/loop_review/turn_protocol.py": "25f6b5b0c5ee22374fd75ed3173efaa7d9a3dd3bcba62369ac44ab8884e538ca",
    "llm-dlc/tools/loop_review/turns.py": "5aac58e3f594314265e8593f2775a95090baa0ea373e6d0a0fbaeaad0c2ea14b",
    "llm-dlc/tools/test_loop_engine.py": "8ee627deae4c25b7a686d08dae3ccf31476f7ee8e75034ea1f6e1b55e02a6d76"
  },
  "id": "review-engine",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Rust assesses projected streams in the optional observer and during replay. A reusable dependency graph checks alternative changes in batches and traces them to the complete supplied inventory. The interactive reader checks selected budget groups against the original worker decisions.",
  "title": "Review prompt changes and worker dependencies in process"
}
```
