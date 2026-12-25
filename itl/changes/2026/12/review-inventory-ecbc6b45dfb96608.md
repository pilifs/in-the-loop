# Look up indexed review items without walking unrelated logs

An explicit refresh records observations and publication evidence separately. Private inspection verifies only selected snapshots. A missing index never replaces or prevents a hold check.

- [redaction.py](../../../../factory/commands/redaction.py)
- [inventory.py](../../../../factory/older/sync_commands/inventory.py)
- [review_index.py](../../../../llm-dlc/tools/review_index.py)
- [test_review_inventory.py](../../../../llm-dlc/tools/test_review_inventory.py)

```json
{
  "evidence": {
    "factory/commands/redaction.py": "6f4d5886c4a4f0ef16c6e0ad75884db41be7e2ed19cfa3916bd866f027400710",
    "factory/older/sync_commands/inventory.py": "5a2d2f5b3f62422b6a4d865c9dae0785c2037886f671fed7b172fa9550285c2b",
    "llm-dlc/tools/review_index.py": "b7f6ffa15c930d42ce9aea4b2a0014b146dcd53709e4a44429e548aa159c2c5a",
    "llm-dlc/tools/test_review_inventory.py": "cb48209b02110a9b2cc55272b20776c9623c0d4f6f819427536abac9e2c10d64"
  },
  "id": "review-inventory",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "An explicit refresh records observations and publication evidence separately. Private inspection verifies only selected snapshots. A missing index never replaces or prevents a hold check.",
  "title": "Look up indexed review items without walking unrelated logs"
}
```
