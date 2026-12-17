# Restart a tracked writer from a pinned local segment

Hold one writer lock across generation changes. Seal the preceding frames and carry pending effects into the checkpoint. The 204544-event comparison exported the original journal byte for byte and reopened in a median 7.10 ms with cached files.

- [pending.rs](../../../../engine/examples/pending.rs)
- [segments.rs](../../../../engine/src/journal/segments.rs)
- [snapshot.rs](../../../../engine/src/journal/snapshot.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)
- [getintheloop-north-star-2-results.md](../../../../llm-dlc/loops/getintheloop-north-star-2-results.md)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "engine/examples/pending.rs": "21eb8da759fc9070b8ac641d1ce629ac13854543a2a42957119fbd6f2f6ff461",
    "engine/src/journal/segments.rs": "edff616446ea94dff83257dbd75f428ced0a62ea499228fac744171feb45c18b",
    "engine/src/journal/snapshot.rs": "6ad046151501e14da27e646b27fcce84954cdc6175f5364e7a0a68e67c80bf0e",
    "lib/tests/event_engine.rs": "f78be3967e7a01ed5164a1b8ccf32b45eda676b5b3e23118da649389d2adf852",
    "llm-dlc/loops/getintheloop-north-star-2-results.md": "8343a74ed2c6d70f4c0362b2f8aaa7ae0ab19c03ec28ee3d8ad731bd8d12a91c"
  },
  "id": "rotate-tracked-journals",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Hold one writer lock across generation changes. Seal the preceding frames and carry pending effects into the checkpoint. The 204544-event comparison exported the original journal byte for byte and reopened in a median 7.10 ms with cached files.",
  "title": "Restart a tracked writer from a pinned local segment"
}
```
