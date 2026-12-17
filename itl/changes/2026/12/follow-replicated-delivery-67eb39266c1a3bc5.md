# Recover a replicated delivery from the last verified position

The Rust cursor checks the single outstanding append and the actual output inventory before advancing. Three isolated local peers, a separate restoration and the offline reader reproduced the earlier 213 deliveries.

- [inbox.rs](../../../../engine/bridge/src/inbox.rs)
- [chain.rs](../../../../engine/src/delivery/chain.rs)
- [sequence.rs](../../../../engine/src/journal/sequence.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)
- [getintheloop-north-star-2-results.md](../../../../llm-dlc/loops/getintheloop-north-star-2-results.md)
- [outbox.py](../../../../llm-dlc/tools/loop_review/outbox.py)
- [Journal.java](../../../../llm-dlc/tools/loop_review/quorum/Journal.java)
- [driver.py](../../../../llm-dlc/tools/loop_review/quorum/driver.py)
- [test_loop_inbox.py](../../../../llm-dlc/tools/test_loop_inbox.py)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "engine/bridge/src/inbox.rs": "af5b7be09532057aae4fe96e77f66799285eda48aba04a0236be0343874f0fac",
    "engine/src/delivery/chain.rs": "f3133454b4a1f136b84159b50da429d2f56a9387d794a0deee230fc7d4f3728d",
    "engine/src/journal/sequence.rs": "94ac189e416d31e9687aa94e9c30e9c1b27ca41e8655d116dc091b7600afd55f",
    "lib/tests/event_engine.rs": "34fe36c7a516868fe3844daf4dfd7e54e22ee5b7257500b4203e39158e7fa853",
    "llm-dlc/loops/getintheloop-north-star-2-results.md": "a520e3407c8bd5d08519102580c89c4a397186710a1fc96912c977f8f85c8eb8",
    "llm-dlc/tools/loop_review/outbox.py": "9cac30d1a706e78922ae424125de633aa2f592a1ffbc310c3b93188c0b6582d0",
    "llm-dlc/tools/loop_review/quorum/Journal.java": "e6b616d24af3370db89e5681043b4ca60a758b18ec166568f799d1d6067c15a7",
    "llm-dlc/tools/loop_review/quorum/driver.py": "2c923c0fedd3dc149d4b28da6400c9c94fb87dc14dbb9a1289c25ab7c086ea9a",
    "llm-dlc/tools/test_loop_inbox.py": "8b6edf58f4052e261c4f56442ed919b922ffdb38ebc3b5d83a58395d4d38d6fb"
  },
  "id": "follow-replicated-delivery",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The Rust cursor checks the single outstanding append and the actual output inventory before advancing. Three isolated local peers, a separate restoration and the offline reader reproduced the earlier 213 deliveries.",
  "title": "Recover a replicated delivery from the last verified position"
}
```
