# Build a local workflow in the Python client without copying every record

History in engine/python/itl.py made its pin's inventory with dataclasses.asdict, a recursive copy of each of up to 128,000 records, and encoded each step's verdict with an encoder of its own. The five record kinds that check their own fields are now taken as they are, and each distinct outcome is encoded once. Same inventory, pin, order and verdicts on 14 stores; 860 tests pass. The build takes 16 to 35% less, and a local read from Python 16 to 24% less with the typed export.

- [itl.py](../../../../engine/python/itl.py)
- [events-review-refactor-results.md](../../../../llm-dlc/loops/events-review-refactor-results.md)

```json
{
  "evidence": {
    "engine/python/itl.py": "c070c8f6f8dd447445ebcdf73fd75a7a20d4b9c975fd2c80e33703503a7de5cb",
    "llm-dlc/loops/events-review-refactor-results.md": "6acec6beaf8f897f3dcc8a239db0ca35fdfb4653f104fb86cb03e94e8771e15e"
  },
  "id": "client-history-build",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "History in engine/python/itl.py made its pin's inventory with dataclasses.asdict, a recursive copy of each of up to 128,000 records, and encoded each step's verdict with an encoder of its own. The five record kinds that check their own fields are now taken as they are, and each distinct outcome is encoded once. Same inventory, pin, order and verdicts on 14 stores; 860 tests pass. The build takes 16 to 35% less, and a local read from Python 16 to 24% less with the typed export.",
  "title": "Build a local workflow in the Python client without copying every record"
}
```
