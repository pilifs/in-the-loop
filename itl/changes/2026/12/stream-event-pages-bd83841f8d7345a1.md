# Resume an event projection with one journal read

The CLI and Python client stream complete pages at one revision while recording continues. Test cost history keeps only its own rows and waits for the complete stream before printing.

- [events.rs](../../../../engine/cli/src/events.rs)
- [adoption.rs](../../../../engine/cli/tests/adoption.rs)
- [lib.rs](../../../../engine/local/src/lib.rs)
- [events.md](../../../../engine/python/events.md)
- [itl_events.py](../../../../engine/python/itl_events.py)
- [test_events.py](../../../../engine/python/test_events.py)
- [test_cost_observations.py](../../../../lib/tools/test_cost_observations.py)
- [test_costs.py](../../../../lib/tools/test_costs.py)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "engine/cli/src/events.rs": "5307724d80a2185398e3d0ec85da1c8d6aebfc29bd88ef93e4c7e0873d712db2",
    "engine/cli/tests/adoption.rs": "8c215d6f2dd1b4f42a9145b50fe7e3c381f5c3a08819955db21ba7164c16a7d7",
    "engine/local/src/lib.rs": "0487749bae0ef27e01e69c4e13c2db96e1cffd86b189196f267296e8a4e19abc",
    "engine/python/events.md": "ab28f3f7cce492c47f221c60e1e6fb63702639079c4250420031348aa79277a3",
    "engine/python/itl_events.py": "c375d1687f88019baa9d4f435891c0ac2d14e941f9a1feffec22bad481a15624",
    "engine/python/test_events.py": "3e3a93e721d38cd6b5a3bed3763e4722217b10bf5a713f25446c9c5490bd5955",
    "lib/tools/test_cost_observations.py": "e735d09ee0e3cd137ac9e6bf40e4785934a947d54eea3258fedf48ee1344070c",
    "lib/tools/test_costs.py": "b5ddadaef441888420611ae441ba4a34e66f38d6ed5bc1073a0199b767fc94fd"
  },
  "id": "stream-event-pages",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The CLI and Python client stream complete pages at one revision while recording continues. Test cost history keeps only its own rows and waits for the complete stream before printing.",
  "title": "Resume an event projection with one journal read"
}
```
