# Confirm signed exchange events before exposing their effects

The Rust feed validates proposed successors without advancing the committed view. A replayed or locally synced record must match that stage exactly. A signed review of the expanded Tika scope reproduced its six requests at every restart and returned an independently checked draft.

- [feed.rs](../../../../engine/bridge/src/feed.rs)
- [pending.rs](../../../../engine/examples/pending.rs)
- [feed.rs](../../../../engine/src/journal/feed.rs)
- [pending.rs](../../../../engine/src/journal/pending.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)
- [exchange.py](../../../../llm-dlc/tools/loop_review/exchange.py)
- [scope.md](../../../../llm-dlc/tools/loop_review/scope.md)
- [witness.py](../../../../llm-dlc/tools/loop_review/witness.py)
- [test_loop_exchange.py](../../../../llm-dlc/tools/test_loop_exchange.py)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "engine/bridge/src/feed.rs": "e6d5d71e6331b94a135a538d164769dc1739329c7dea27cdf3a9d1f074e289f6",
    "engine/examples/pending.rs": "6c02a7db3ea4e087812a2cea86f96b544bbbb3f180facdd3f169ffeb8deaf0b0",
    "engine/src/journal/feed.rs": "b9b7729eccfa7ffe6dfee727fdd673f4d6c7d0a5c2332bf4f1584cd2261061e9",
    "engine/src/journal/pending.rs": "5a0a8cdd05d30b44d6246f4ad3fbd2875071d5067c7ca62b9f20f84168d9ea68",
    "lib/tests/event_engine.rs": "52d1af9923fe8ae5bbc05fbbe399b308ba5b4bc35ad6072d2d4286c6009b1799",
    "llm-dlc/tools/loop_review/exchange.py": "360230e3d4ff6e80fdd69af32474be34689f4b5387dea5f7adcd270aa699548d",
    "llm-dlc/tools/loop_review/scope.md": "aa63f7dc7abd93cf9e1c4a4e21dd794fbb6883644b866751ba02365f4f85107a",
    "llm-dlc/tools/loop_review/witness.py": "cd853142afd4b1a4f46b7eac24ce20e1e3aad608f59bb2c98683591002dfab35",
    "llm-dlc/tools/test_loop_exchange.py": "94c0b39a1ee6201b8902fbb5bee75ec6185323c48d2a18505f6114868326f5e3"
  },
  "id": "staged-exchange-events",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The Rust feed validates proposed successors without advancing the committed view. A replayed or locally synced record must match that stage exactly. A signed review of the expanded Tika scope reproduced its six requests at every restart and returned an independently checked draft.",
  "title": "Confirm signed exchange events before exposing their effects"
}
```
