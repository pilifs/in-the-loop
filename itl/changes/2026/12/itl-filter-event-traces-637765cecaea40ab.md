# Follow a chain of events and show only selected sources and kinds

Trace a submission to its resolutions or an accepted review back to its judgments. Filters keep the links through hidden steps and preserve the original offsets and page boundaries.

- [events.rs](../../../../engine/cli/src/events.rs)
- [adoption.rs](../../../../engine/cli/tests/adoption.rs)
- [itl_events.py](../../../../engine/python/itl_events.py)
- [test_events.py](../../../../engine/python/test_events.py)
- [factory-events.md](../../../../llm-dlc/factory-events.md)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "engine/cli/src/events.rs": "e32ef906a45306ef35a1c7818008eea95288628d3aff47bb6b57a0bc3b601855",
    "engine/cli/tests/adoption.rs": "65f216a94088ee2c6916b2cbaca943f6dd9eebdab5196102f70f4f6598c1683e",
    "engine/python/itl_events.py": "62c388a2f29ee1e7782646d2cfa656e8c3af3e596ffbb2c24904e716936b9b99",
    "engine/python/test_events.py": "9603eff1359646ca94261f80d8642c0faa6bb0118f091fdc773c07985701f473",
    "llm-dlc/factory-events.md": "7f4c387cddaee5916d31c808cba10af3d664b3d71903fddf62c093db44b41aed"
  },
  "id": "itl-filter-event-traces",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Trace a submission to its resolutions or an accepted review back to its judgments. Filters keep the links through hidden steps and preserve the original offsets and page boundaries.",
  "title": "Follow a chain of events and show only selected sources and kinds"
}
```
