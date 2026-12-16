# Recover a pinned state and replay only later groups

A read-only fork can start from checked snapshot pages and a verified tail. Reopening for writes and reconstructing past effect requests still check the entire journal.

- [storage.rs](../../../../engine/examples/storage.rs)
- [journal.rs](../../../../engine/src/journal.rs)
- [snapshot.rs](../../../../engine/src/journal/snapshot.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "engine/examples/storage.rs": "65cdbb7c43520966a3240afc60aea38ea140cefe602e705ab2488b3fe0dbfaf7",
    "engine/src/journal.rs": "e8da0d14417522018beecd6750f8ae564f65cef77f8057855be4e8335a82cd39",
    "engine/src/journal/snapshot.rs": "c9dedca78d254aab55d457e9ddc10223acdd708a2850f47adc4d095f982cb621",
    "lib/tests/event_engine.rs": "3f5c5439067465016cbc65478497a099c8e0dd191161111991bb9f28b8486022"
  },
  "id": "engine-snapshot-recovery",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "A read-only fork can start from checked snapshot pages and a verified tail. Reopening for writes and reconstructing past effect requests still check the entire journal.",
  "title": "Recover a pinned state and replay only later groups"
}
```
