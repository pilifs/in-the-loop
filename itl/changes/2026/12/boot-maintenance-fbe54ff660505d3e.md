# Explain stale forecasts and private transfer delays

Expose changed inputs, refresh outcomes, snapshot age and outstanding private transfers in maintenance health. A pause never advances the snapshot or relaxes trace checks.

- [test_writer_maintenance.py](../../../../llm-dlc/tools/test_writer_maintenance.py)
- [test_writer_upcoming.py](../../../../llm-dlc/tools/test_writer_upcoming.py)
- [writer_service.py](../../../../llm-dlc/tools/writer_service.py)
- [writer_upcoming.py](../../../../llm-dlc/tools/writer_upcoming.py)

```json
{
  "evidence": {
    "llm-dlc/tools/test_writer_maintenance.py": "6ca1efe796f0c3c04910cb79295c66669380dcb05f0362e6a80d741926f97a90",
    "llm-dlc/tools/test_writer_upcoming.py": "9f1a04ca3718b4a16bf843c35ffce1edd5c54ad4fc4d6c9b08d18f25c82fc440",
    "llm-dlc/tools/writer_service.py": "7a7e9b2ea3b93eaed56064261d46ace452b18a9da0bd41074fd48894c16e75ef",
    "llm-dlc/tools/writer_upcoming.py": "bdd7841c94905ff45b1f69933f2b2afa52a5f8b7abb8e6435b02a17c0a0d0deb"
  },
  "id": "boot-maintenance",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Expose changed inputs, refresh outcomes, snapshot age and outstanding private transfers in maintenance health. A pause never advances the snapshot or relaxes trace checks.",
  "title": "Explain stale forecasts and private transfer delays"
}
```
