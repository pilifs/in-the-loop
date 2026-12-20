# Reopen session history when private attachments are missing

Text views preserve verified handoffs and process outcomes on earlier snapshots. A missing withdrawal cannot revive a step link. Linking or correcting other invocations still works.

- [README.md](../../../../engine/cli/README.md)
- [main.rs](../../../../engine/cli/src/main.rs)
- [sessions.rs](../../../../engine/cli/src/sessions.rs)
- [adoption.rs](../../../../engine/cli/tests/adoption.rs)
- [payload.rs](../../../../engine/local/src/payload.rs)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "engine/cli/README.md": "32c6d24053723bf4328980c52e75bd76f0cb92a130a57cc67da45b2cae82f91e",
    "engine/cli/src/main.rs": "4c7682b2ebf9028e37aadeedb6824246f8f1ba7a034008a4e546d2c348951193",
    "engine/cli/src/sessions.rs": "e5038d3af1e3069c581094125453b982be91337dc2f30ad7f79d80fa311568e5",
    "engine/cli/tests/adoption.rs": "2baeef01c6c204a0c1c772d9188119b9c7f53f4dc1158e0fe2277ef9032f4f0d",
    "engine/local/src/payload.rs": "cce6900462a72d83d86839242e93862eb0214fc3d409a006d812aca8159c4d5b"
  },
  "id": "itl-missing-session-details",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Text views preserve verified handoffs and process outcomes on earlier snapshots. A missing withdrawal cannot revive a step link. Linking or correcting other invocations still works.",
  "title": "Reopen session history when private attachments are missing"
}
```
