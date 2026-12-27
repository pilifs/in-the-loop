# Read only the collector's result indexes at a pinned commit

The two pinned script queries read the root, daily and undated result indexes. Job outputs never enter the result rows or input digest, even when named index.json. Every job and selected index must still validate.

- [README.md](../../../../jobs/README.md)
- [script_inventory.py](../../../../jobs/script_inventory.py)
- [test_script_inventory.py](../../../../jobs/test_script_inventory.py)
- [test_script_inventory_commit.py](../../../../jobs/test_script_inventory_commit.py)
- [Previous change](../../2026/12/script-inventory-at-commit-ea1a61dfc6f5d420.md)

```json
{
  "evidence": {
    "jobs/README.md": "a545d15a222faecd48f15c3f3a4349f573af32fe20cb5f1126e388e61e4d112f",
    "jobs/script_inventory.py": "200db5e0b96cfd9c00477f2bf95c8b90e34d7b5a753ecc0c1910d9f9a79e07b1",
    "jobs/test_script_inventory.py": "3a5635d69f60b63ef32fb127a9497252a6fb3b7aa655318b3dc6f7fdb38ceab6",
    "jobs/test_script_inventory_commit.py": "cf85c62268f5c30ee124ae44fc2ea3ff830b3b64fa33a72a897b0afc0e0ac241"
  },
  "id": "script-inventory-at-commit",
  "kind": "correction",
  "previous": "itl/changes/2026/12/script-inventory-at-commit-ea1a61dfc6f5d420.md",
  "schema": "itl-change/v1",
  "scope": "The two pinned script queries read the root, daily and undated result indexes. Job outputs never enter the result rows or input digest, even when named index.json. Every job and selected index must still validate.",
  "title": "Read only the collector's result indexes at a pinned commit"
}
```
