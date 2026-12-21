# Keep writer progress intact when importing an older scan

The history reader selects one scan covering all recorded settlements. An exact delivery snapshot remains available by ID even when the full history has incompatible observations.

- [writer.py](../../../../llm-dlc/tools/sync_commands/writer.py)
- [test_factory_events.py](../../../../llm-dlc/tools/test_factory_events.py)
- [writer_events.py](../../../../llm-dlc/tools/writer_events.py)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "llm-dlc/tools/sync_commands/writer.py": "a9bf1f966e7f7b40354f6ca7c766fc69c8ea6260127445319cfae74c2ff1f540",
    "llm-dlc/tools/test_factory_events.py": "6d9ef482a8c1d118d009c124d49408323320ff11473beff1710d3dc9ab2deaf9",
    "llm-dlc/tools/writer_events.py": "e35565a946fabd81eb076ddb91c0d2d96fbbfef3e499f44825f07448454838a6"
  },
  "id": "writer-progress-backfill",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "The history reader selects one scan covering all recorded settlements. An exact delivery snapshot remains available by ID even when the full history has incompatible observations.",
  "title": "Keep writer progress intact when importing an older scan"
}
```
