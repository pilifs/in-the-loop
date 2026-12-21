# Distinguish missing turns from contradictory receipt chains

Validate parent identity, session order and continuation tokens across signed local observations before prompt replay.

- [lib.rs](../../../../engine/bridge/src/lib.rs)
- [continuity.rs](../../../../engine/src/continuity.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)
- [getintheloop-north-star-2-results.md](../../../../llm-dlc/loops/getintheloop-north-star-2-results.md)
- [turns.py](../../../../llm-dlc/tools/loop_review/turns.py)
- [test_loop_evidence.py](../../../../llm-dlc/tools/test_loop_evidence.py)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "engine/bridge/src/lib.rs": "4179637fd18721ca9909027a4d79b4331076f200c936d0d2db4e08bd6b4ac380",
    "engine/src/continuity.rs": "60f2ebd3a6ef1cfbb66ff187faeb03e2867094d5a9b717c3c6b0ac6339876cae",
    "lib/tests/event_engine.rs": "f821efeaca4e1c43c2f2004508b9e6b4c12ea820ef1a1547a46fc984f2ca8f68",
    "llm-dlc/loops/getintheloop-north-star-2-results.md": "2d0557837a510597bdb23d1dc74fa769c561da0336c615ea242f845f4a5216c7",
    "llm-dlc/tools/loop_review/turns.py": "2c29721510ca4f70e7c5a6b021c814cf90335a75b062b86578590d3896b254d8",
    "llm-dlc/tools/test_loop_evidence.py": "6bdc92a3eca7e783f1d7c7e635c6bce34f4e472afa07b16b838ef0cb73ecc7b8"
  },
  "id": "signed-stream-continuity",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Validate parent identity, session order and continuation tokens across signed local observations before prompt replay.",
  "title": "Distinguish missing turns from contradictory receipt chains"
}
```
