# Follow release selections to recorded delivery receipts

The offline factory report separates proposed finding actions, decisions, selected versions and destination receipts. A partial delivery leaves whole-version matches empty.

- [event_demo.py](../../../../llm-dlc/tools/event_demo.py)
- [test_factory_events.py](../../../../llm-dlc/tools/test_factory_events.py)
- [writer_events.py](../../../../llm-dlc/tools/writer_events.py)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "llm-dlc/tools/event_demo.py": "02f7b1529b6c38667e729b878ee05db3eaeae6cff849f11ab236bb5a31c4f78c",
    "llm-dlc/tools/test_factory_events.py": "02b4a52bc04f9eb1c847e71d9789bdfd2e246a76fca9f468ddeb8e2e23cd414c",
    "llm-dlc/tools/writer_events.py": "58628b7d8caa3315cba617827b89b47537932ee5ad00df4d4de712ca7866018b"
  },
  "id": "disclosure-receipt-history",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The offline factory report separates proposed finding actions, decisions, selected versions and destination receipts. A partial delivery leaves whole-version matches empty.",
  "title": "Follow release selections to recorded delivery receipts"
}
```
