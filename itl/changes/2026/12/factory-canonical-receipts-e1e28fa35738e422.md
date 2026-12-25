# Trace canonical job and receipt versions through writer admissions

Factory can follow one job across admissions, distinguish a missing job from a matching receipt, and compare the saved history with a fresh replay at the same cut. A verified rebuild replaces the views in one transaction while readers keep their snapshots.

- [README.md](../../../../factory/operational/README.md)
- [admissions.py](../../../../factory/operational/admissions.py)
- [catalog.py](../../../../factory/operational/catalog.py)
- [maintenance.py](../../../../factory/operational/maintenance.py)
- [test_maintenance.py](../../../../factory/operational/test_maintenance.py)

```json
{
  "evidence": {
    "factory/operational/README.md": "e7b482618155e67357d43b041356e20395a25190470bfa5ebc76e994529b9a84",
    "factory/operational/admissions.py": "54dcab95a5434b61a58d084aa6c1e38542d3653ab566f9e628b475d4ecfba8b0",
    "factory/operational/catalog.py": "7ebc202bfbc1e5d5bf09835f6c51dafb82f9e655170e6f40cc04b5060e76621f",
    "factory/operational/maintenance.py": "94e6569ad07ba5e31b7cd17f3cadb5784d3139cc2cb42df731c616bf75b2c69c",
    "factory/operational/test_maintenance.py": "44414724506fecd0d460e8f595b96dcb48e32d8b3597d37ec82c88e968a8770a"
  },
  "id": "factory-canonical-receipts",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Factory can follow one job across admissions, distinguish a missing job from a matching receipt, and compare the saved history with a fresh replay at the same cut. A verified rebuild replaces the views in one transaction while readers keep their snapshots.",
  "title": "Trace canonical job and receipt versions through writer admissions"
}
```
