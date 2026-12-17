# Batch candidate calls and gate observations on complete worker requests

Replay each candidate on an immutable Rust plan with separate call and worker identities. Reproduced the signed December comparison, original example reports, and the one-second edit blocking 19 JVM questions.

- [limits.rs](../../../../engine/bridge/src/limits.rs)
- [review_benchmark.py](../../../../engine/review_benchmark.py)
- [conditional.rs](../../../../engine/src/conditional.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)
- [getintheloop-north-star-2-results.md](../../../../llm-dlc/loops/getintheloop-north-star-2-results.md)
- [conditional.py](../../../../llm-dlc/tools/loop_review/conditional.py)
- [impact.py](../../../../llm-dlc/tools/loop_review/impact.py)
- [test_loop_conditional.py](../../../../llm-dlc/tools/test_loop_conditional.py)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "engine/bridge/src/limits.rs": "1734c3a0efb32bea69aa4f84f42eca35cd8a6033c7765367a3ae2b732e77205b",
    "engine/review_benchmark.py": "824f309d98a2323e10badd17436a60530ee2e79705fd8f6c1c255bd2be3c0d56",
    "engine/src/conditional.rs": "42c6ea7a5dc016b8ab89553242b3d943c2626e09abe9c47c72c4121c947b1bb5",
    "lib/tests/event_engine.rs": "c21a7a8ad50bb80e1f0fbdd5ddfe4194ff67ae7dae1a6bd4f1be1903004f1817",
    "llm-dlc/loops/getintheloop-north-star-2-results.md": "b493558fd6d246c52803a9eae6ca54a336e4e2245c7afe21b5e05c4a53cc0a7c",
    "llm-dlc/tools/loop_review/conditional.py": "842945292baf67fbd7b0efbd8a79aa7177302eb0d74b346d5f119e0170631d8e",
    "llm-dlc/tools/loop_review/impact.py": "816bb00008df3a54bdbac746d842e77548b8e50637d6da6f2268a8a35512f2f4",
    "llm-dlc/tools/test_loop_conditional.py": "58ab7a230c7f14e0a3db15343eefa3fdfe374c7096624a360676600f310d31f2"
  },
  "id": "conditional-request-replay",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Replay each candidate on an immutable Rust plan with separate call and worker identities. Reproduced the signed December comparison, original example reports, and the one-second edit blocking 19 JVM questions.",
  "title": "Batch candidate calls and gate observations on complete worker requests"
}
```
