# Rebuild an interrupted dark journal from the writer's own Git objects

The timer checks that the journal directory still belongs to the saved comparison. A restart after recreating that directory repopulates the journal even with unchanged Git refs. The feed ignores replacement objects and replays both receipt layouts in ledger order.

- [dark_run.py](../../../../factory/services/dark_run.py)
- [test_dark_run.py](../../../../factory/test_dark_run.py)
- [component.py](../../../../replays/landings/component.py)

```json
{
  "evidence": {
    "factory/services/dark_run.py": "ae3d232f36ed351507a606e6c6b9adfca7f1db638e96ab3669f477121eadd287",
    "factory/test_dark_run.py": "037e932afe937207e1c68a8d8754df0c36cccc42452c1569c2cce957a05202e8",
    "replays/landings/component.py": "27a6660bef5f2a46266517ae13e14e0a6aedea9b46163de9040884d4d0d40ab1"
  },
  "id": "dark-run-recovery",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "The timer checks that the journal directory still belongs to the saved comparison. A restart after recreating that directory repopulates the journal even with unchanged Git refs. The feed ignores replacement objects and replays both receipt layouts in ledger order.",
  "title": "Rebuild an interrupted dark journal from the writer's own Git objects"
}
```
