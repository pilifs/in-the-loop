# Match test decorators to the source being tagged

Reusing a Python parse by file size and timestamp could tag a different test after a reorder or hide an edited base class. Source text now identifies the parse alongside its path.

- [cost_inventory.py](../../../../lib/tools/cost_inventory.py)
- [test_cost_inventory.py](../../../../lib/tools/test_cost_inventory.py)
- [Previous change](../../2026/12/test-inventory-view-d4e99e43ae01b667.md)

```json
{
  "evidence": {
    "lib/tools/cost_inventory.py": "e65e7bdfdb1c161fc7cd57ce82a39f20bed1f77f6c3eb385919100eda7c2b290",
    "lib/tools/test_cost_inventory.py": "5f23e4c86c42ca261fa05d83f401b87369505277a7844651bd404b5e96f83114"
  },
  "id": "test-inventory-view",
  "kind": "correction",
  "previous": "itl/changes/2026/12/test-inventory-view-d4e99e43ae01b667.md",
  "schema": "itl-change/v1",
  "scope": "Reusing a Python parse by file size and timestamp could tag a different test after a reorder or hide an edited base class. Source text now identifies the parse alongside its path.",
  "title": "Match test decorators to the source being tagged"
}
```
