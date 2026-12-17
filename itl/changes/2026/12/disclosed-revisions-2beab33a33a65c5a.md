# Recompute a complete evidence root from edits to disclosed records

The Rust evidence index shares the paths of simultaneous edits and updates overlapping label counts. A sparse reader can edit only verified positions and retains the original view for further queries. The lease experiment checks each result against a full rebuild.

- [evidence.rs](../../../../engine/bridge/src/evidence.rs)
- [evidence.rs](../../../../engine/examples/evidence.rs)
- [disclosure.rs](../../../../engine/src/evidence/disclosure.rs)
- [revision.rs](../../../../engine/src/evidence/revision.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)
- [merkle.py](../../../../llm-dlc/tools/loop_review/merkle.py)
- [test_loop_selection.py](../../../../llm-dlc/tools/test_loop_selection.py)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "engine/bridge/src/evidence.rs": "71563fa7f18d0af9bd4c0e0b64b6dbf01a55d5278c4f03dc86f364ed26ec5ea5",
    "engine/examples/evidence.rs": "8bfe37bfd5c17094b5daec14d8ebdc2593baac560e23a4ef14d2750d589e271a",
    "engine/src/evidence/disclosure.rs": "0cd35cc63a1be0a460d30da5ed184f7ea45ab8fcc66b2fc657446340ac954ae8",
    "engine/src/evidence/revision.rs": "0f48dae39ac2b7dc28d00a464e7bec245e3cf5fe9a317dbfeed4f85bce70f618",
    "lib/tests/event_engine.rs": "46724e2eef14440e06e7763c1d6ae8ba2188a7cfe57e748c19817d0699a3f1c2",
    "llm-dlc/tools/loop_review/merkle.py": "323cf7c210f024523aaa6451ff070e6f5b92a7257bcc92027327bb9ad89b0d0b",
    "llm-dlc/tools/test_loop_selection.py": "e94e09bddf3c7cce4687fc468484671dbb3d673ae35fa7d0345a9f3ebc15a478"
  },
  "id": "disclosed-revisions",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The Rust evidence index shares the paths of simultaneous edits and updates overlapping label counts. A sparse reader can edit only verified positions and retains the original view for further queries. The lease experiment checks each result against a full rebuild.",
  "title": "Recompute a complete evidence root from edits to disclosed records"
}
```
