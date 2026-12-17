# Recover original request identities under the writer lock

Local journals and simulated restarts retain only the outstanding group in each active slot. Delivery checks the whole output inventory before reporting missing effects.

- [pending.rs](../../../../engine/examples/pending.rs)
- [delivery.rs](../../../../engine/src/delivery.rs)
- [experiment.rs](../../../../engine/src/delivery/experiment.rs)
- [pending.rs](../../../../engine/src/journal/pending.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)
- [getintheloop-north-star-2-results.md](../../../../llm-dlc/loops/getintheloop-north-star-2-results.md)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "engine/examples/pending.rs": "d73addb27ca31868bfb1d280f2035a2115e7b4f77a01aedf94a21fdf89dde122",
    "engine/src/delivery.rs": "1ed3e0075a986461876aabea5ff36d4d892fc1510d553e156b8c5bf77f1d89b3",
    "engine/src/delivery/experiment.rs": "bd9133fc382c6b2f418feaed4fd81032f231cc3b055bc3bffee9bdb73595e6c4",
    "engine/src/journal/pending.rs": "a7c7dcc3d79f6083425151e5bd5ad3aa61a9e315ce4f6b662d3c528228805bc1",
    "lib/tests/event_engine.rs": "5e89645107691db73cd76ffc4188797937cd3d5a742ea8df134a058e18d0674f",
    "llm-dlc/loops/getintheloop-north-star-2-results.md": "d043b6792890c3ec9b2a194e27feae10209f66138de257cd83defd4b4bf8fc12"
  },
  "id": "recover-pending-effects",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Local journals and simulated restarts retain only the outstanding group in each active slot. Delivery checks the whole output inventory before reporting missing effects.",
  "title": "Recover original request identities under the writer lock"
}
```
