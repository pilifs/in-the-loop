# Keep application event objects intact across dispatch and replay

Reject duplicate JSON names and non-string Python keys before recording. Isolate rejected result payloads from unrelated reactions.

- [events.rs](../../../../engine/cli/src/events.rs)
- [adoption.rs](../../../../engine/cli/tests/adoption.rs)
- [itl_events.py](../../../../engine/python/itl_events.py)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "engine/cli/src/events.rs": "29d0efe623ce4aed1d276603b023135c3ae4cf131b9bbdf23eaa167b17fdda5e",
    "engine/cli/tests/adoption.rs": "a6462ae01c115943b8db7367001daaa66ea7f9776633ddc21e994be92e732226",
    "engine/python/itl_events.py": "1f29bf6030ac2c42ebe1f33f9aa1dbb82d59eaa4edeabe16d81fe6046e3be360"
  },
  "id": "event-object-fidelity",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Reject duplicate JSON names and non-string Python keys before recording. Isolate rejected result payloads from unrelated reactions.",
  "title": "Keep application event objects intact across dispatch and replay"
}
```
