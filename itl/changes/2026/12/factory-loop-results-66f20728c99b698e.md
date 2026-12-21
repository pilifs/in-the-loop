# Observe loop results, cycle decisions and handover outcomes

Bind each reported result and cycle decision to its own managed invocation. Separate requested compaction from what the client did and distinguish journal grants from unrestricted access.

- [client_events.py](../../../../llm-dlc/tools/client_events.py)
- [feature-loop.sh](../../../../llm-dlc/tools/feature-loop.sh)
- [loop_events.py](../../../../llm-dlc/tools/loop_events.py)
- [run_events.py](../../../../llm-dlc/tools/run_events.py)

```json
{
  "evidence": {
    "llm-dlc/tools/client_events.py": "dbfda31f212cf7da3831384f5166f16f5453fb364e303b2f3f8938dafd3abfef",
    "llm-dlc/tools/feature-loop.sh": "5c9e66e03069b3745df0a61ea27e1b01148384a3fff329c8dae0d3d99ecacc47",
    "llm-dlc/tools/loop_events.py": "fc69f9d0c7deb181bf247e0e9a79a4c147654a220809f97b9bcce0b1f33eb1e5",
    "llm-dlc/tools/run_events.py": "0ea565294a19ebfbea273351c59174ac182db379b54fcdab428842a3304827c7"
  },
  "id": "factory-loop-results",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Bind each reported result and cycle decision to its own managed invocation. Separate requested compaction from what the client did and distinguish journal grants from unrestricted access.",
  "title": "Observe loop results, cycle decisions and handover outcomes"
}
```
