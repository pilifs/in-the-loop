# Recheck decisions from every marking pass before reusing a record

New captures and corrected prefixes account for both review ID forms and decisions reached after earlier marks. The original cuts and their bindings remain intact.

- [capture-decisions.json](../../../../llm-dlc/regressions/strategies/capture-decisions.json)
- [specification.md](../../../../llm-dlc/specification.md)
- [capture_store.py](../../../../llm-dlc/tools/capture_store.py)
- [test_capture_decisions.py](../../../../llm-dlc/tools/test_capture_decisions.py)

```json
{
  "evidence": {
    "llm-dlc/regressions/strategies/capture-decisions.json": "10d08f0c61981577f923ceea4c37ac4a2bc0a4b196a1c8ff6b983a82bb7ebc98",
    "llm-dlc/specification.md": "b411d71c687689b5f12d3b9a2769042f3e8f1668a0f1dbbbf1605e507194ab85",
    "llm-dlc/tools/capture_store.py": "eaff9e0b678b2a4dfad1633a9796a1626f3719415bc1f1ae141069276a6e772c",
    "llm-dlc/tools/test_capture_decisions.py": "59d5056944ce7066eea7d716f054735486e514a2480fb1d42aea8c1a965c9f1c"
  },
  "id": "capture-decisions",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "New captures and corrected prefixes account for both review ID forms and decisions reached after earlier marks. The original cuts and their bindings remain intact.",
  "title": "Recheck decisions from every marking pass before reusing a record"
}
```
