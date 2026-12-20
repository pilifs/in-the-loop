# Group independent reaction results and their follow-ups

An application can limit how many requests and outcomes share a write. Only fresh completions feed the next group, and a refused payload can be isolated without rerunning its handler. Invalid selectors leave registered handlers in place.

- [adoption.rs](../../../../engine/cli/tests/adoption.rs)
- [events.md](../../../../engine/python/events.md)
- [itl_events.py](../../../../engine/python/itl_events.py)
- [test_events.py](../../../../engine/python/test_events.py)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "engine/cli/tests/adoption.rs": "50086d0340f4b356a23ce447459f82b4f18152ca4530cd7b2b58d31db92531fe",
    "engine/python/events.md": "b01732a55e37fa6f23eb5ef037444d2ab71872e20b8fcb8c1b70751d3074c05d",
    "engine/python/itl_events.py": "29b592ee46734f1b86c89521bc411631c5c51cda63e367efa354aba90c02b937",
    "engine/python/test_events.py": "e1fc8260592b6183090430e43db4c2f0737b642e482108dc1dd5d567dbe41372"
  },
  "id": "itl-group-reactions",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "An application can limit how many requests and outcomes share a write. Only fresh completions feed the next group, and a refused payload can be isolated without rerunning its handler. Invalid selectors leave registered handlers in place.",
  "title": "Group independent reaction results and their follow-ups"
}
```
