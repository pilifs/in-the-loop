# Compare coordinated edits and affected submissions in one pass per 64 alternatives

The Rust dependency graph counts independent edits and reached observations by label. Signed turn reviews reuse one index, retain gaps and interruptions, and check a chosen proposal by replay before export.

- [observations.rs](../../../../engine/bridge/src/observations.rs)
- [frontiers.rs](../../../../engine/examples/frontiers.rs)
- [review_benchmark.py](../../../../engine/review_benchmark.py)
- [dependencies.rs](../../../../engine/src/dependencies.rs)
- [forks.rs](../../../../engine/src/turns/forks.rs)
- [sweep.rs](../../../../engine/src/turns/sweep.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)
- [getintheloop-north-star-2-results.md](../../../../llm-dlc/loops/getintheloop-north-star-2-results.md)
- [lineage.py](../../../../llm-dlc/tools/loop_review/lineage.py)
- [turns.md](../../../../llm-dlc/tools/loop_review/turns.md)
- [turns.py](../../../../llm-dlc/tools/loop_review/turns.py)
- [test_loop_engine.py](../../../../llm-dlc/tools/test_loop_engine.py)
- [test_loop_lineage.py](../../../../llm-dlc/tools/test_loop_lineage.py)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "engine/bridge/src/observations.rs": "2a999e0584b42b31ed764a363ac09dc067bf43188e5a8840d97aad670be7437b",
    "engine/examples/frontiers.rs": "d7208a280bce309d43da80c6a2cfdee10f77679939088a67e8f75cfb67394a61",
    "engine/review_benchmark.py": "88aac7092166def00b495e54bfaac3a32980eb75c164b2cc2714770ee79bda4d",
    "engine/src/dependencies.rs": "2e222a6e152a6cade8ab2edb3ce342a369f6514613e61452392719ee20654fd1",
    "engine/src/turns/forks.rs": "96c89e36ca5db53ec19307eb002107671b0b98a4e7f62d7fbdabc96077be42aa",
    "engine/src/turns/sweep.rs": "f9fdfc7b434a806ba5f299403582b23fb8c6edf5d935f7b755d4961aba76dcb7",
    "lib/tests/event_engine.rs": "66c42e3d3f6822927a836c39774f2157ac9de38d56ac8a9d63fb6867d4132d76",
    "llm-dlc/loops/getintheloop-north-star-2-results.md": "c81517a717d88987519574146d54e2f5b736c108f977f3df92496109aee4795b",
    "llm-dlc/tools/loop_review/lineage.py": "4878e18e7f62dedeadfe952ce4fda9c9a153f4cb97eb1469cbf23f0ef1656b3c",
    "llm-dlc/tools/loop_review/turns.md": "23b68e2cc5142b9c8a0dba3d0b3fd96bfb55cae92aa2a8af2d673ce07ffae052",
    "llm-dlc/tools/loop_review/turns.py": "358d4be718892dff8f8fb99c6a19bf227f33b01bb9a4a199f49f74b2724c68f8",
    "llm-dlc/tools/test_loop_engine.py": "7b6562838bd5e854b0ca209114fc1f8a7d46cf567fe183a386d8a1152b9678d5",
    "llm-dlc/tools/test_loop_lineage.py": "f9759194b949b8e1e30e52d2e08caeb9a8d9b16485725d11d35d57826d5bb305"
  },
  "id": "coordinated-turn-alternatives",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The Rust dependency graph counts independent edits and reached observations by label. Signed turn reviews reuse one index, retain gaps and interruptions, and check a chosen proposal by replay before export.",
  "title": "Compare coordinated edits and affected submissions in one pass per 64 alternatives"
}
```
