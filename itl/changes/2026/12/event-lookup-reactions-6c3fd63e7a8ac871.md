# Check selected events and their reactions in one read

A bounded lookup returns known application IDs at one journal head. The exported client checks a reaction request and its optional outcome together. Intake recovers earlier callers without reading unrelated payloads.

- [events.rs](../../../../engine/cli/src/events.rs)
- [adoption.rs](../../../../engine/cli/tests/adoption.rs)
- [itl_events.py](../../../../engine/python/itl_events.py)
- [event_demo.py](../../../../llm-dlc/tools/event_demo.py)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "engine/cli/src/events.rs": "1d26fd9d30935e1339c1631cea388521629ee43d8b26840786f94c7a9c57b8a0",
    "engine/cli/tests/adoption.rs": "92c5860b21b7293dcb9e45a53cef5fb16dc751bb7e727de904a589e2687b386b",
    "engine/python/itl_events.py": "0746f423b79e2a73b895551cb01d72f158c3e2401389ec49c1483416f7c4d736",
    "llm-dlc/tools/event_demo.py": "4af312da9bdabadb3e6c275d05603bad4da1a62805287d14eb7e01a006138008"
  },
  "id": "event-lookup-reactions",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "A bounded lookup returns known application IDs at one journal head. The exported client checks a reaction request and its optional outcome together. Intake recovers earlier callers without reading unrelated payloads.",
  "title": "Check selected events and their reactions in one read"
}
```
