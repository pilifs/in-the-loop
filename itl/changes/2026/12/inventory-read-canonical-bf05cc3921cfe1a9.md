# Decode an inventory's rows once, as canonical

Reading and checking an inventory in the catalog's Python (Ledger.read, and every row lookup after it) takes about 40% less: a row the ledger holds is decoded by the JSON scanner directly, the check for a repeated key is left to the canonical comparison that already refuses such a row, and one encoder is kept. The same ledger or the same error for 55,054 inventories, whole and broken; 349 commands in process and 146 runs through the binary print the same bytes. ask pelican/winner does 8.7 ms of work where it did 13.3.

- [itl_inference.py](../../../../engine/python/itl_inference.py)
- [test_inference.py](../../../../engine/python/test_inference.py)
- [events-review-refactor-results.md](../../../../llm-dlc/loops/events-review-refactor-results.md)

```json
{
  "evidence": {
    "engine/python/itl_inference.py": "963610a90c67509879bfca65a2099f11b98996a1903bfb51e116727acd1b4436",
    "engine/python/test_inference.py": "4c54a1d20070e44b0e1d86fc9e22ac36fbd0d56908ea792fb81c4b77fdf23b9b",
    "llm-dlc/loops/events-review-refactor-results.md": "776105cbc6a21b5800b41416dc006026c249d3a5cbddd4aecd219532292eeea7"
  },
  "id": "inventory-read-canonical",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Reading and checking an inventory in the catalog's Python (Ledger.read, and every row lookup after it) takes about 40% less: a row the ledger holds is decoded by the JSON scanner directly, the check for a repeated key is left to the canonical comparison that already refuses such a row, and one encoder is kept. The same ledger or the same error for 55,054 inventories, whole and broken; 349 commands in process and 146 runs through the binary print the same bytes. ask pelican/winner does 8.7 ms of work where it did 13.3.",
  "title": "Decode an inventory's rows once, as canonical"
}
```
