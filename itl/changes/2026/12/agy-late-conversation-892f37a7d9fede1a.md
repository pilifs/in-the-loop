# Keep one agy tool history when identities arrive late

The local importer and foreground recorder accept matching steps confirmed by a result and isolate other conversations after a named init. Skipped updates stay in the input digest.

- [agy.rs](../../../../engine/cli/src/events/agy.rs)
- [stream.rs](../../../../engine/cli/src/events/stream.rs)
- [turns.rs](../../../../engine/cli/src/events/turns.rs)
- [adoption.rs](../../../../engine/cli/tests/adoption.rs)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "engine/cli/src/events/agy.rs": "a1244bdcbf9877b265c7929e328ed99a041005d0f99a68626a318198737ce434",
    "engine/cli/src/events/stream.rs": "8b8eb83edb30109005040566da4659917d79a590861001db941e7d9125c77393",
    "engine/cli/src/events/turns.rs": "fbdd3605a1e1bfd6eeb3be1b2e6e33663cb42900ef458043f374e198bbd0c872",
    "engine/cli/tests/adoption.rs": "639471a65671b6f3b4669035d926dac8e629e3f41dac32b93ec5ecbd46cebff8"
  },
  "id": "agy-late-conversation",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The local importer and foreground recorder accept matching steps confirmed by a result and isolate other conversations after a named init. Skipped updates stay in the input digest.",
  "title": "Keep one agy tool history when identities arrive late"
}
```
