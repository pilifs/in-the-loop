# Follow a handoff from either session

The session view follows declared inputs to their later uses. The commit view preserves just the linked steps in start order and the log lists each contributing session once.

- [sessions.rs](../../../../engine/cli/src/sessions.rs)
- [adoption.rs](../../../../engine/cli/tests/adoption.rs)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "engine/cli/src/sessions.rs": "51e1688c32bb2788ebea42d8ebfa0a2cd4a41e461ffb26b49a44b6747bc39ded",
    "engine/cli/tests/adoption.rs": "94cb6f0e169d836397a176144ade61d80f63605ddacb4e346c8a67bb93cab7d0"
  },
  "id": "itl-session-handoffs",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The session view follows declared inputs to their later uses. The commit view preserves just the linked steps in start order and the log lists each contributing session once.",
  "title": "Follow a handoff from either session"
}
```
