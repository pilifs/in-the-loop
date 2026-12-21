# Reject contradictory fork ancestry and thread reassignment

Signed turn selection, disclosure and incremental replay check one immutable fork origin and resume binding per stream. The engine refuses cycles across batches without installing any of their links. Inherited state stays unknown.

- [ARCHITECTURE.md](../../../../ARCHITECTURE.md)
- [README.md](../../../../engine/README.md)
- [evidence.rs](../../../../engine/bridge/src/evidence.rs)
- [continuity.rs](../../../../engine/src/continuity.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)
- [getintheloop-north-star-2-results.md](../../../../llm-dlc/loops/getintheloop-north-star-2-results.md)
- [turn_protocol.py](../../../../llm-dlc/tools/loop_review/turn_protocol.py)
- [turns.md](../../../../llm-dlc/tools/loop_review/turns.md)
- [turns.py](../../../../llm-dlc/tools/loop_review/turns.py)
- [test_loop_evidence.py](../../../../llm-dlc/tools/test_loop_evidence.py)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "ARCHITECTURE.md": "b100baa087a60e6541b776c2fa1e1d8b57188943a7ad919a024607fa84a34226",
    "engine/README.md": "1f76c258dfa9a244a0d30a4f3679ddc1d90d8707eb6618fa14479015ef10bd28",
    "engine/bridge/src/evidence.rs": "d9c82adfffd38ff07d3f0f8f8897ed75b5f66a3de9e3de0db86bee3f411f8eeb",
    "engine/src/continuity.rs": "416a78dd45c5e223e61e0197fd8321e23c202b125ab1e6bc82b5ba59e865d08d",
    "lib/tests/event_engine.rs": "1212654bf3db3db656bf81c9777965802252977589121bf7cf28416190d25471",
    "llm-dlc/loops/getintheloop-north-star-2-results.md": "d56cd1b23598c5dd6fe3023bb45ae051a19f21050b899b5090a2938fc891e742",
    "llm-dlc/tools/loop_review/turn_protocol.py": "f72bc8502a854ca2417c77eaa80c093397a0fa1c777c7f96556be5941cd3c0d6",
    "llm-dlc/tools/loop_review/turns.md": "f466dbcb6dd63e031b4541a579659ddf79d2bcde47a98de25b7f2c6d2f22b359",
    "llm-dlc/tools/loop_review/turns.py": "e33131b7b371696b27f9a8d266b8022ea17ad9ccd260cbcffb84daa3cff4ec0d",
    "llm-dlc/tools/test_loop_evidence.py": "0f4bd942deb329a8812b09e528a656b390e4cd147689f550f19664aaf8a73019"
  },
  "id": "turn-review-immutable-ancestry",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Signed turn selection, disclosure and incremental replay check one immutable fork origin and resume binding per stream. The engine refuses cycles across batches without installing any of their links. Inherited state stays unknown.",
  "title": "Reject contradictory fork ancestry and thread reassignment"
}
```
