# Follow an application event to the selected session

Event inspection shows the outcome of a recorded pick. The selected session links back to events that used the decision, separately from events that used an invocation directly.

- [events.rs](../../../../engine/cli/src/events.rs)
- [sessions.rs](../../../../engine/cli/src/sessions.rs)
- [adoption.rs](../../../../engine/cli/tests/adoption.rs)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "engine/cli/src/events.rs": "f43cfd4a8e186c6d9481c28f9e9e875d3763718f769cfb425b49cfcbc466de55",
    "engine/cli/src/sessions.rs": "65b016744b4ece1522ad2d5cebe5c86a5c52c398b288b999a61e1b4735ad4a1a",
    "engine/cli/tests/adoption.rs": "8479e2b8251d5ce4e23d474af92bcc5c58cfabaec20ea73d8c50f239769210e2"
  },
  "id": "application-pick-navigation",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Event inspection shows the outcome of a recorded pick. The selected session links back to events that used the decision, separately from events that used an invocation directly.",
  "title": "Follow an application event to the selected session"
}
```
