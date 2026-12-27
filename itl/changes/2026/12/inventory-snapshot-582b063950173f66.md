# Rehearse a script inventory snapshot at an admitted landing

One explicit ITL request can commit both inventory files in a disposable repository, reconcile a lost reply and recover the input and renderer from Git. The exercise leaves legacy deliveries and live publication alone.

- [inventory-snapshot.md](../../../../factory/inventory-snapshot.md)
- [inventory-snapshot.toml](../../../../factory/services/inventory-snapshot.toml)
- [inventory_snapshot.py](../../../../factory/services/inventory_snapshot.py)
- [inventory_snapshot_lab.py](../../../../factory/services/inventory_snapshot_lab.py)
- [test_inventory_snapshot.py](../../../../factory/test_inventory_snapshot.py)
- [inventory-snapshot.json](../../../../llm-dlc/regressions/strategies/inventory-snapshot.json)

```json
{
  "evidence": {
    "factory/inventory-snapshot.md": "9e68d0057dea22dada0e2de05da7df920ba916e9ff8d94bd4c5cbfe30d14ae81",
    "factory/services/inventory-snapshot.toml": "991c96db1a3f21af0b0026396f304317d1dafe682e69662163ef8cbbe605fe6a",
    "factory/services/inventory_snapshot.py": "f763ebb921c24ecb2b197d0f445e92c9f87bf7848d1fbc0b2a8f2166a25a9bad",
    "factory/services/inventory_snapshot_lab.py": "fcdc60bf6dc4dc46c5cb6d2dc7105346f7b48c0b1ca831de487205a712939e85",
    "factory/test_inventory_snapshot.py": "6510c8e4e98511927ab7b6a3078c5559c90836fb85060fcad9c51a661c43c85b",
    "llm-dlc/regressions/strategies/inventory-snapshot.json": "743016d62494493c85918e53b673fcdf00eee0585ad9139d0411d37f6a8a1640"
  },
  "id": "inventory-snapshot",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "One explicit ITL request can commit both inventory files in a disposable repository, reconcile a lost reply and recover the input and renderer from Git. The exercise leaves legacy deliveries and live publication alone.",
  "title": "Rehearse a script inventory snapshot at an admitted landing"
}
```
