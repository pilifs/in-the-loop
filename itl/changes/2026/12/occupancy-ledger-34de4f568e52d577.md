# Recover active reservations and their release bounds

A Rust journal rule reconciles sparse claims, prior charges and release clocks. A bounded interval index covers older observations without assuming priority within a clock tick.

- [ARCHITECTURE.md](../../../../ARCHITECTURE.md)
- [README.md](../../../../engine/README.md)
- [lib.rs](../../../../engine/bridge/src/lib.rs)
- [occupancy.rs](../../../../engine/examples/occupancy.rs)
- [occupancy.rs](../../../../engine/src/resources/occupancy.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "ARCHITECTURE.md": "1e4e37762d14c0e28707a4b34d314338f7218d4c411156904a3f9f4651c5f31b",
    "engine/README.md": "71922051aa23d0f46a55f2732984d5e2d949c862edb39997b7cbc921f7b83f11",
    "engine/bridge/src/lib.rs": "eb64fb561d61aef6fe505d8484dd660ed41ef3beca94b08eafa45a44a2e1050c",
    "engine/examples/occupancy.rs": "7b898018f1680cc4ff9211059ea407a0660dcae9a92cb99936b54de0f5a4ab06",
    "engine/src/resources/occupancy.rs": "85e7caf80fd8e9cdfd5a38f693324810a52ad13fed71910f47a844dd912087a8",
    "lib/tests/event_engine.rs": "7c0fcb9e0a5477a1c0b43b33085a5b59b581365729682a1fa17e75143b469ee4"
  },
  "id": "occupancy-ledger",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "A Rust journal rule reconciles sparse claims, prior charges and release clocks. A bounded interval index covers older observations without assuming priority within a clock tick.",
  "title": "Recover active reservations and their release bounds"
}
```
