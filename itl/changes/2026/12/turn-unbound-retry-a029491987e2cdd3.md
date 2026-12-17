# Preserve signed attempts before the first thread binds

Keep the failed registration and fence downstream reply reuse when the client retries before a thread is bound. Check filtered interruption ranges for distinct missing positions. Leave the generic engine strict by default.

- [ARCHITECTURE.md](../../../../ARCHITECTURE.md)
- [README.md](../../../../engine/README.md)
- [lib.rs](../../../../engine/bridge/src/lib.rs)
- [continuity.rs](../../../../engine/src/continuity.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)
- [getintheloop-north-star-2-results.md](../../../../llm-dlc/loops/getintheloop-north-star-2-results.md)
- [turns.md](../../../../llm-dlc/tools/loop_review/turns.md)
- [turns.py](../../../../llm-dlc/tools/loop_review/turns.py)
- [test_loop_recorder.py](../../../../llm-dlc/tools/test_loop_recorder.py)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "ARCHITECTURE.md": "bebe95fd7b8ec47ce980c006972329236023e15d85434000c71c789aa8abe640",
    "engine/README.md": "3dd150cf47c4ceb2f9725f0c622d4d88733f17f6f0bfb56687801e0ff3a4a1e7",
    "engine/bridge/src/lib.rs": "680c3c3ff3e28d5028e0c276cdba82d0bcbd88b5de708d025184417b1c56fff5",
    "engine/src/continuity.rs": "aeb65bed0e2f13ed6eca71c5f6ab96e4f35934819014d1b4f451ea3aa6285ac9",
    "lib/tests/event_engine.rs": "f62ecb254c51c730ec7f26b28529c3199e238f00aab0ed1803c72a71f6f47c39",
    "llm-dlc/loops/getintheloop-north-star-2-results.md": "1674be5a3d1ec8807a1227bb24ba2280ef3a4363d50356b64e84868b4aff9dfe",
    "llm-dlc/tools/loop_review/turns.md": "0597ef15abf45db777d02761fd116d7e0373ea68d744eb0e016e904acbdd746c",
    "llm-dlc/tools/loop_review/turns.py": "1edbdcdb8e4498fd6b429dc009f6e6453a27a643f120d325cb30795e6af6b960",
    "llm-dlc/tools/test_loop_recorder.py": "7354c32d9200f2ba56b4edfd2c98740fa6d90df85914c692f4449340d17cf7a2"
  },
  "id": "turn-unbound-retry",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Keep the failed registration and fence downstream reply reuse when the client retries before a thread is bound. Check filtered interruption ranges for distinct missing positions. Leave the generic engine strict by default.",
  "title": "Preserve signed attempts before the first thread binds"
}
```
