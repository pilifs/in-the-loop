# Check that committed inputs and snapshot states preserve their encoding

Reject codecs that change bytes on recovery even when decoded values compare equal. Repeated the local storage workload and verified the original journal bytes and state.

- [journal.rs](../../../../engine/src/journal.rs)
- [snapshot.rs](../../../../engine/src/journal/snapshot.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)
- [getintheloop-north-star-2-results.md](../../../../llm-dlc/loops/getintheloop-north-star-2-results.md)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "engine/src/journal.rs": "151397099918c1b87c204156e3ac8ae760f84f64fdc84618999797446895291b",
    "engine/src/journal/snapshot.rs": "a5e455776fafbf9c5c01be1bbf1212a9c1135491bd38b1caaa2f9efe651085f1",
    "lib/tests/event_engine.rs": "efdc239714d93c7a0934ff74fff37c850d91351282fd1a69fef9630188f604fb",
    "llm-dlc/loops/getintheloop-north-star-2-results.md": "6de82624c19bfc37f164b013ebf015131e66c7c42763c18d53694ec0946e2bee"
  },
  "id": "journal-encoding-round-trip",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Reject codecs that change bytes on recovery even when decoded values compare equal. Repeated the local storage workload and verified the original journal bytes and state.",
  "title": "Check that committed inputs and snapshot states preserve their encoding"
}
```
