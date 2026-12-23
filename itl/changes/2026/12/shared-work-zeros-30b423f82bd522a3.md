# Open a shared journal again after a power cut left zeros in it

After a power cut, ext4 can keep the length of the last write with zeros in place of its end. The shared journal took that for damage and stayed closed until a backup was restored. It now removes such a write, as it already did with one that was cut short. Its request was never confirmed and can be sent again. Zeros with other data after them are still damage.

- [tests.rs](../../../../engine/local/src/work/tests.rs)
- [segments.rs](../../../../engine/src/journal/segments.rs)
- [event_engine.rs](../../../../engine/tests/event_engine.rs)
- [README.md](../../../../engine/work/README.md)

```json
{
  "evidence": {
    "engine/local/src/work/tests.rs": "be347a2ce4fa7819577a26c1daee69f0f6e31965f798521859d11daf60ee9853",
    "engine/src/journal/segments.rs": "f1a2e68ee546eb534553d39acc9b7071726093f926c8dc4dd300b5634e05ad3e",
    "engine/tests/event_engine.rs": "b9bb7898f1d34b86a0784024922cd3b2d9828c944eb40d7425b135b8228e5395",
    "engine/work/README.md": "581f66f266007647e3f3451a15e13caf78036f30f9ea2c86221ef86b9b1fe9c2"
  },
  "id": "shared-work-zeros",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "After a power cut, ext4 can keep the length of the last write with zeros in place of its end. The shared journal took that for damage and stayed closed until a backup was restored. It now removes such a write, as it already did with one that was cut short. Its request was never confirmed and can be sent again. Zeros with other data after them are still damage.",
  "title": "Open a shared journal again after a power cut left zeros in it"
}
```
