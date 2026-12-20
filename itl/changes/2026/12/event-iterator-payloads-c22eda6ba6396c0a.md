# Record each yielded event before advancing the producer

A producer can reuse its Python objects between yields. Each handler receives the value that was recorded for its event and subscription changes during iteration apply to later calls.

- [events.md](../../../../engine/python/events.md)
- [itl_events.py](../../../../engine/python/itl_events.py)
- [test_events.py](../../../../engine/python/test_events.py)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "engine/python/events.md": "8ff283e3905ccea53b16c17062efb714f3b36b77b3573d9536ba06d13a70220d",
    "engine/python/itl_events.py": "f1a9f446f6aa5de95814a8c010c7cb763781e1e5c3a6f46b06f437b54dbf9862",
    "engine/python/test_events.py": "da619856b708204e7100ba3bd6937c691cac260e90eb54e803996cd50b6a6230"
  },
  "id": "event-iterator-payloads",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "A producer can reuse its Python objects between yields. Each handler receives the value that was recorded for its event and subscription changes during iteration apply to later calls.",
  "title": "Record each yielded event before advancing the producer"
}
```
