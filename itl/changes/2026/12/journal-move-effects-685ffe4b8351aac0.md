# Bind receipts to the effects that the writer serialized

Move requests into retained groups and reject multiline records that would break recovery. The synthetic lease and turn journals retained identical bytes.

- [lib.rs](../../../../engine/bridge/src/lib.rs)
- [journal.rs](../../../../engine/src/journal.rs)
- [lib.rs](../../../../engine/src/lib.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "engine/bridge/src/lib.rs": "75191ba790ba7bbe2b59fbd89ecde45d5324b0285285269f8934c90f26b458cc",
    "engine/src/journal.rs": "1b69b7ec751dd7ee991d5d05140fc64cd0d6f4a98e68984d6a87e229c32d31e0",
    "engine/src/lib.rs": "7e45aa8789aa0a6637e44afac270003849c729308571cbc51e9c4b97806bd4e7",
    "lib/tests/event_engine.rs": "561da565f4a615551fb60f6985d3141f22d7221a12469105252fc74c8d94d2ac"
  },
  "id": "journal-move-effects",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Move requests into retained groups and reject multiline records that would break recovery. The synthetic lease and turn journals retained identical bytes.",
  "title": "Bind receipts to the effects that the writer serialized"
}
```
