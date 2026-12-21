# Point a blocked factory import to the conflicting event

On an unresolved conflict, factory imports exit 5 and print a local inspection command. The diagnostic leaves the event payload in the private journal.

- [factory_events.py](../../../../llm-dlc/tools/factory_events.py)
- [test_factory_events.py](../../../../llm-dlc/tools/test_factory_events.py)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "llm-dlc/tools/factory_events.py": "94a50febc023992e487273993bfa70ed68b836224a8b9357827caa78a9d328cf",
    "llm-dlc/tools/test_factory_events.py": "488b3f16cb7eb6abd8b2778ac80bb7df469302d5a5b6cf6463b94505d36536e7"
  },
  "id": "itl-factory-conflict-report",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "On an unresolved conflict, factory imports exit 5 and print a local inspection command. The diagnostic leaves the event payload in the private journal.",
  "title": "Point a blocked factory import to the conflicting event"
}
```
