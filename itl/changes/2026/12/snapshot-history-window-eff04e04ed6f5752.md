# Fork at any verified offset after a snapshot

Verify the complete journal tail before borrowing a suffix or applying an edit. A 100,000-event lease comparison at offset 99,664 reproduced every request and the complete edited suffix from both starting points.

- [README.md](../../../../engine/README.md)
- [storage.rs](../../../../engine/examples/storage.rs)
- [journal.rs](../../../../engine/src/journal.rs)
- [snapshot.rs](../../../../engine/src/journal/snapshot.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "engine/README.md": "3c75a8ee92b6eb538e420bdb261952cb53a84aa9f2669fe0f644f7d8e832f582",
    "engine/examples/storage.rs": "da2e5f32ea335fbe0565146b311be383dacc520a70f302c924516d1688ecc854",
    "engine/src/journal.rs": "689f94e522f44d20e6a8f77264d0e6320684c6ca390d1ffc944b6520e941b1dd",
    "engine/src/journal/snapshot.rs": "d4d5350a6ee05445a011f6b4bb730828264531b058dd31b900f7a5b274bd82f5",
    "lib/tests/event_engine.rs": "5b746e7a6820a49178e486f0bd7330e03b39c9a51c6a2a7fa1480c8a6fe7b28a"
  },
  "id": "snapshot-history-window",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Verify the complete journal tail before borrowing a suffix or applying an edit. A 100,000-event lease comparison at offset 99,664 reproduced every request and the complete edited suffix from both starting points.",
  "title": "Fork at any verified offset after a snapshot"
}
```
