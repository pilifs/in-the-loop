# Keep distinct integer payloads from collapsing into one observation

The CLI checks original integer tokens before recording a batch. A direct producer can send wider identifiers as strings, with the same bounds as the Python client.

- [events.rs](../../../../engine/cli/src/events.rs)
- [adoption.rs](../../../../engine/cli/tests/adoption.rs)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "engine/cli/src/events.rs": "8c060d88f7608168582b86b00338814621dcf9ecd5ea421189c6b138fd7180b2",
    "engine/cli/tests/adoption.rs": "1440acfb3899cd947c48ee2e827af8eafb54d9bbfb6cb9a801727d8ae2ccb97e"
  },
  "id": "event-integer-range",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "The CLI checks original integer tokens before recording a batch. A direct producer can send wider identifiers as strings, with the same bounds as the Python client.",
  "title": "Keep distinct integer payloads from collapsing into one observation"
}
```
