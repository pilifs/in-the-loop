# Check native transfers and split large policy queries

The reader bounds borrowed buffers and callbacks and limits graph batches to 4,096 edits. Explicit Rust selection accepts a trusted alternate Cargo target and the isolated rehearsal uses that same build.

- [lib.rs](../../../../engine/bridge/src/lib.rs)
- [native.py](../../../../llm-dlc/tools/loop_review/native.py)
- [rehearse.py](../../../../llm-dlc/tools/loop_review/quorum/rehearse.py)
- [test_loop_engine.py](../../../../llm-dlc/tools/test_loop_engine.py)

```json
{
  "brief": "getintheloop-causal-graph-north-star",
  "evidence": {
    "engine/bridge/src/lib.rs": "0c472212b6bbb6927185498f2ad29b4bff7a4b35d3334bd5e0209d257d96a2b0",
    "llm-dlc/tools/loop_review/native.py": "5497c1cba3df39a6509cf96b42d894c625a3033bae6fced480ee080b9f111991",
    "llm-dlc/tools/loop_review/quorum/rehearse.py": "fc0586f661f4003c8ad63bc422ccdf95f70e92c9fb8609fac000301048d6f93f",
    "llm-dlc/tools/test_loop_engine.py": "593df34b066bd1a52bf97dd3f40d46b4f53da05343c1f240e1a8feeff7fc4295"
  },
  "id": "native-reader-limits",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "The reader bounds borrowed buffers and callbacks and limits graph batches to 4,096 edits. Explicit Rust selection accepts a trusted alternate Cargo target and the isolated rehearsal uses that same build.",
  "title": "Check native transfers and split large policy queries"
}
```
