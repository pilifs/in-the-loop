# Recover outstanding requests from a committed snapshot

A tracked Rust writer commits settlement decisions in order and preserves original effect IDs through restart and lost append replies. A 204,544-event sample recovered the same 256 requests by snapshot, full projection and retained history.

- [pending.rs](../../../../engine/examples/pending.rs)
- [journal.rs](../../../../engine/src/journal.rs)
- [pending.rs](../../../../engine/src/journal/pending.rs)
- [snapshot.rs](../../../../engine/src/journal/snapshot.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "engine/examples/pending.rs": "979c4ce486de8acc83ff3d116552503276ec281808a77f6f83033abc8077639d",
    "engine/src/journal.rs": "d9b99f85e0293de01d6ecbfb929800d9a221b6f5843f68b6acd377834a6183fc",
    "engine/src/journal/pending.rs": "90a2620e9fcbbbc14b342626a38e58728640d49a468f6b1fca7310b27ba0f827",
    "engine/src/journal/snapshot.rs": "eb9fbf507a931ef3f7ef93c64df44eb304356c46c95c45380ed6f550fde8bc03",
    "lib/tests/event_engine.rs": "c3761014e5324dff74e430d3e7405494095653928d673c686a5e78bf1c23b0bd"
  },
  "id": "pending-effects-snapshot",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "A tracked Rust writer commits settlement decisions in order and preserves original effect IDs through restart and lost append replies. A 204,544-event sample recovered the same 256 requests by snapshot, full projection and retained history.",
  "title": "Recover outstanding requests from a committed snapshot"
}
```
