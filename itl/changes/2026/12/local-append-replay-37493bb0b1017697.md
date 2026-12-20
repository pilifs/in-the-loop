# Reuse the verified history when appending local events

The local writer replays a clean journal once. It rechecks every frame under the file lock before saving an intent. Both release builds read the same 40,022 events after alternating appends.

- [README.md](../../../../engine/local/README.md)
- [lib.rs](../../../../engine/local/src/lib.rs)
- [journal.rs](../../../../engine/src/journal.rs)
- [event_engine.rs](../../../../engine/tests/event_engine.rs)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "engine/local/README.md": "61e20012b3f2dd2402e4585e5d533ed9924cd700b4585e99dd2051b2a96a2286",
    "engine/local/src/lib.rs": "1855ce712cb7305411136f7ce6a78e60c37c0f93338c9a0936c35fae537b3534",
    "engine/src/journal.rs": "750b0cffb70b13b1a90b9ed0db937289e1ef9fc76daf0f664b1c1eed667986e8",
    "engine/tests/event_engine.rs": "fe3556bb7e1768fa3a7538c2d59314d4cbda9fa3a3a3a5da7c6ff12934712c49"
  },
  "id": "local-append-replay",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The local writer replays a clean journal once. It rechecks every frame under the file lock before saving an intent. Both release builds read the same 40,022 events after alternating appends.",
  "title": "Reuse the verified history when appending local events"
}
```
