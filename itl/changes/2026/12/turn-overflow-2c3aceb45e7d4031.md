# Remove message commitments from overlong turn projections

When a stream exceeds the recording limit the last message in the retained prefix may be unrelated to the final reply. Both capture paths now erase it and preserve an invalid marker. The signed start remains independently readable.

- [recorder.rs](../../../../engine/src/stream/recorder.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)
- [turn_capture.py](../../../../llm-dlc/tools/loop_review/turn_capture.py)
- [test_loop_recorder.py](../../../../llm-dlc/tools/test_loop_recorder.py)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "engine/src/stream/recorder.rs": "82a264f7df9a3bb188f7c92434b85f12296b64a6d12c150d36475e2acaa5eae7",
    "lib/tests/event_engine.rs": "7972874b2c284e890ce90d5ff192a98f9496f1f86db186de14ee85ceafc8ec68",
    "llm-dlc/tools/loop_review/turn_capture.py": "941533db4ba344275c9e8a0c2d0177f992da46794bd1b265f5c51501c4bb62b8",
    "llm-dlc/tools/test_loop_recorder.py": "c9894a0fa8cf288966b0a542957a4d504d93999f0159d129aaf1dea64587d7f9"
  },
  "id": "turn-overflow",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "When a stream exceeds the recording limit the last message in the retained prefix may be unrelated to the final reply. Both capture paths now erase it and preserve an invalid marker. The signed start remains independently readable.",
  "title": "Remove message commitments from overlong turn projections"
}
```
