# Rebuild writer progress across multiple journal groups

Large scans reuse delivery pages and advance progress only when the last observation selects a complete set. A repeat import fills gaps without dispatching pending work.

- [factory-events.md](../../../../llm-dlc/factory-events.md)
- [factory_events.py](../../../../llm-dlc/tools/factory_events.py)
- [test_factory_events.py](../../../../llm-dlc/tools/test_factory_events.py)
- [writer_events.py](../../../../llm-dlc/tools/writer_events.py)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "llm-dlc/factory-events.md": "d85582512590fba8455d3602a4fead1d2d41de5eb49a6129ed1f29d878c1cbb6",
    "llm-dlc/tools/factory_events.py": "9e4152df954bac68c5b47c352a0caa1a8fb907350f50f14f0f21a446b4e7879e",
    "llm-dlc/tools/test_factory_events.py": "606b9ef05cbd14042889f581be4a9c6a7770b0ce05f2788e23734cbc934dbaeb",
    "llm-dlc/tools/writer_events.py": "6d158b6d0f014206980543af11c0ef6e0093fa5dc304c275e1608ca941e1b14c"
  },
  "id": "writer-history-pages",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Large scans reuse delivery pages and advance progress only when the last observation selects a complete set. A repeat import fills gaps without dispatching pending work.",
  "title": "Rebuild writer progress across multiple journal groups"
}
```
