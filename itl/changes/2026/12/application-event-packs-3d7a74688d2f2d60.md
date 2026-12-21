# Share one durable payload across a batch of local events

Preserve each event identity and input list while reducing file syncs. The reader accepts both earlier single-object payloads and new bounded arrays, including after offline snapshot recovery.

- [events.rs](../../../../engine/cli/src/events.rs)
- [adoption.rs](../../../../engine/cli/tests/adoption.rs)
- [snapshot.rs](../../../../engine/local/src/snapshot.rs)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "engine/cli/src/events.rs": "823c6d54def7ded4a2c0b4217a40e2d53298eeaa2a758d3866d61532816d5487",
    "engine/cli/tests/adoption.rs": "24139662444bd7c9263cf0f0b5235a10352aca24ec793a5c2b3a0c00fe130d95",
    "engine/local/src/snapshot.rs": "63ed3729f4ba40dc2809018ed8eb86003ce9f55fc871a02a342b9bcc791a1bcc"
  },
  "id": "application-event-packs",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Preserve each event identity and input list while reducing file syncs. The reader accepts both earlier single-object payloads and new bounded arrays, including after offline snapshot recovery.",
  "title": "Share one durable payload across a batch of local events"
}
```
