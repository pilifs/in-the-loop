# Verify pending work and fork history from a checkpoint and its tail

A read-only peer verifies a trusted checkpoint and successor frames, retaining original pending request IDs or a forkable state history. An isolated reader matched all 256 requests from a full audit using 213222 bytes. Writable recovery still verifies every frame.

- [README.md](../../../../engine/README.md)
- [pending.rs](../../../../engine/examples/pending.rs)
- [pending.rs](../../../../engine/src/journal/pending.rs)
- [snapshot.rs](../../../../engine/src/journal/snapshot.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "engine/README.md": "062f791b4ac5e89f87b77c20c902d78f4928b8c66bbce8a6dc5b6cdec67ab590",
    "engine/examples/pending.rs": "70962c8b8a106a4414448b0d628be0727d61d5014a186859ee34caf7dd1d182b",
    "engine/src/journal/pending.rs": "142d96e8a82283fb1fdb05e355b7c17c8793f302a2623f0f47b7c95ef52e6e55",
    "engine/src/journal/snapshot.rs": "21facfae4852931421a1e4fbd5a2f3b8cefd9d893ae861f6998ed11367c7bba9",
    "lib/tests/event_engine.rs": "52e9061277819374000c07b01af8386e46eb713ff68b4a6d4ca15643590e4640"
  },
  "id": "detached-checkpoint-views",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "A read-only peer verifies a trusted checkpoint and successor frames, retaining original pending request IDs or a forkable state history. An isolated reader matched all 256 requests from a full audit using 213222 bytes. Writable recovery still verifies every frame.",
  "title": "Verify pending work and fork history from a checkpoint and its tail"
}
```
