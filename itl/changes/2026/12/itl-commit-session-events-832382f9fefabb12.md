# Trace application events from a commit or session

Follow active contribution assertions or a session and its steps through explicit references. The CLI and Python client return each shared result once, preserving its input IDs and journal order through source and kind filters.

- [events.rs](../../../../engine/cli/src/events.rs)
- [sessions.rs](../../../../engine/cli/src/sessions.rs)
- [adoption.rs](../../../../engine/cli/tests/adoption.rs)
- [itl_events.py](../../../../engine/python/itl_events.py)
- [event_demo.py](../../../../llm-dlc/tools/event_demo.py)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "engine/cli/src/events.rs": "21509aeef0d9367c81096320c87610ed0e0498369b3d064fd3851e60eaad0082",
    "engine/cli/src/sessions.rs": "6fb59702ca3f94d14f17661669cc61a764518ec5ca8086f4bac1a0de25f83df2",
    "engine/cli/tests/adoption.rs": "3b93359f82f0ab1b254fdf79b51f761c0cbe3c8e5a7796192b98f8a5b9f78b10",
    "engine/python/itl_events.py": "35f6b884f82e9943f79ee412dbad51d14aef1be9602ba8b56b1a5cf063b69f64",
    "llm-dlc/tools/event_demo.py": "0722eb291f235a48222902ca5e4f341f36ddfdc5d3eab05a2daa78f479a3cf90"
  },
  "id": "itl-commit-session-events",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Follow active contribution assertions or a session and its steps through explicit references. The CLI and Python client return each shared result once, preserving its input IDs and journal order through source and kind filters.",
  "title": "Trace application events from a commit or session"
}
```
