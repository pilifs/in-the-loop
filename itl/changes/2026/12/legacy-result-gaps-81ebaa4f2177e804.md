# Withhold conflicting legacy results and dependent captures

An older supplied prompt may have multiple incompatible binding snapshots. Preserve the supplied prompt and report the conflicting rows as gaps, without selecting whichever came last. Strict reads refuse the ambiguity. Preserve modern results and typed historical attempts.

- [ARCHITECTURE.md](../../../../ARCHITECTURE.md)
- [factory-events.md](../../../../llm-dlc/factory-events.md)
- [client_events.py](../../../../llm-dlc/tools/client_events.py)
- [test_factory_events.py](../../../../llm-dlc/tools/test_factory_events.py)

```json
{
  "evidence": {
    "ARCHITECTURE.md": "9740512845585380cba13bb442617503db3c460659a5e1585b44a39089e118e4",
    "llm-dlc/factory-events.md": "7a54c5919aa910daad103ae39da95937cd1db8619b647c0d3c4ad1b1305ef682",
    "llm-dlc/tools/client_events.py": "ad57fc9129eea716ad94fdd6b0dfcc164c1a8d8182904a591f96adcd7c6565c3",
    "llm-dlc/tools/test_factory_events.py": "8dd4d06f1e862138b7fac81ff2320244fcd15b65bcbcf1222445188686db1eb3"
  },
  "id": "legacy-result-gaps",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "An older supplied prompt may have multiple incompatible binding snapshots. Preserve the supplied prompt and report the conflicting rows as gaps, without selecting whichever came last. Strict reads refuse the ambiguity. Preserve modern results and typed historical attempts.",
  "title": "Withhold conflicting legacy results and dependent captures"
}
```
