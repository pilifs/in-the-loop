# Keep independent briefs and controller receipts visible after a history gap

History reports identify a skipped admission, decision, launch or binding by event ID. An incomplete binding cannot attach a session to a controller, and a receipt cannot replace its rejected decision.

- [factory-events.md](../../../../llm-dlc/factory-events.md)
- [intake_events.py](../../../../llm-dlc/tools/intake_events.py)
- [run_events.py](../../../../llm-dlc/tools/run_events.py)
- [test_brief_intake.py](../../../../llm-dlc/tools/test_brief_intake.py)
- [test_factory_events.py](../../../../llm-dlc/tools/test_factory_events.py)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "llm-dlc/factory-events.md": "74c1c5fc30011d8e76eb9fb6138eb9fa12074bfda9e436d3a9b47be1eefd1572",
    "llm-dlc/tools/intake_events.py": "399ce1125976db0b0ae21d10ce089a73cca4fead94413a8097a60516373ce42c",
    "llm-dlc/tools/run_events.py": "a36e94b8a9e66a9530d671f25c86f76c17a56905f7b341e39546e59015e3f014",
    "llm-dlc/tools/test_brief_intake.py": "5519e7a6cd3268233fffeb3eda7267b98f2f1a5a8e2309814fdcf06853afa3d3",
    "llm-dlc/tools/test_factory_events.py": "f4b229f5c0a973fa0dacfb8675d75333955e89cdc1a50eadaf19c6bf3f7aa723"
  },
  "id": "events-independent-controller-history",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "History reports identify a skipped admission, decision, launch or binding by event ID. An incomplete binding cannot attach a session to a controller, and a receipt cannot replace its rejected decision.",
  "title": "Keep independent briefs and controller receipts visible after a history gap"
}
```
