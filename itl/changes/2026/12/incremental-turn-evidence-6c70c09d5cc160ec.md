# Record signed turns incrementally through the Rust stream rule

The opt-in client observer sends only projected signals to a bounded recorder. It admits one close at the current cursor, erases earlier message commitments and returns the canonical event array to the existing signer. An interrupted observer leaves the request unconfirmed.

- [ARCHITECTURE.md](../../../../ARCHITECTURE.md)
- [observations.rs](../../../../engine/bridge/src/observations.rs)
- [review_benchmark.py](../../../../engine/review_benchmark.py)
- [recorder.rs](../../../../engine/src/stream/recorder.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)
- [exchange.py](../../../../llm-dlc/tools/loop_review/exchange.py)
- [files.py](../../../../llm-dlc/tools/loop_review/files.py)
- [turn_capture.py](../../../../llm-dlc/tools/loop_review/turn_capture.py)
- [turn_protocol.py](../../../../llm-dlc/tools/loop_review/turn_protocol.py)
- [test_loop_recorder.py](../../../../llm-dlc/tools/test_loop_recorder.py)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "ARCHITECTURE.md": "fef958c8410b579814bff855dbc3335e2e8315deeba09fc1cfe10a836b3484b6",
    "engine/bridge/src/observations.rs": "3b3727f2a1e585d5cf28de10d4562ea511ce0a8350ae8bcf552f46f618b0d42a",
    "engine/review_benchmark.py": "15b2f19cce55e93e312a49f2ac4b54ba7fb97b891a313ecc4a4accbd481dec23",
    "engine/src/stream/recorder.rs": "3c3306cda9754f218b65a3241f733c863305bcceeecb6deaa93083efccad7bd7",
    "lib/tests/event_engine.rs": "675903b48eb8a4b86f84bd1ee18358c6c597f76102e41f6756f6d1794a3adbe1",
    "llm-dlc/tools/loop_review/exchange.py": "8856d6ce11c04dedcbe692a86b05af13b85876d775d2e3c85de4f4296eca7a5e",
    "llm-dlc/tools/loop_review/files.py": "889091e3c0edb7c497e8e878e65139f92047ffcdabac4a4b35a7da604ab92fd0",
    "llm-dlc/tools/loop_review/turn_capture.py": "04dbc5c140f72269d34afc18769bb096dd4a2d9d89dc63a98dc1297bebf8e9c4",
    "llm-dlc/tools/loop_review/turn_protocol.py": "a8463031520d829bd0c8f375316a19a807e04fd1de760c90bed28e3204d3a9ad",
    "llm-dlc/tools/test_loop_recorder.py": "e8b3969f893c0090b456a5d12013ce1653ae01fb44a480bd7cb31e62d9e500f5"
  },
  "id": "incremental-turn-evidence",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The opt-in client observer sends only projected signals to a bounded recorder. It admits one close at the current cursor, erases earlier message commitments and returns the canonical event array to the existing signer. An interrupted observer leaves the request unconfirmed.",
  "title": "Record signed turns incrementally through the Rust stream rule"
}
```
