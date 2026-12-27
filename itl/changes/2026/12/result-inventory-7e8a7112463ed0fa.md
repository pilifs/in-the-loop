# Rebuild result indexes from an admitted receipt tree

A bounded offline reader checks a frozen ITL landing and returns the collector’s root and shard bytes without reading generated indexes.

- [result_inventory.py](../../../../jobs/result_inventory.py)
- [test_result_inventory.py](../../../../jobs/test_result_inventory.py)
- [result-inventory-results.md](../../../../llm-dlc/loops/result-inventory-results.md)

```json
{
  "evidence": {
    "jobs/result_inventory.py": "34db3f471ec8a0951f61c65dcfe777eebc88b0159459a5f74c6e28047ff96fd0",
    "jobs/test_result_inventory.py": "45820b96ddbeea8decb8387467d28a3dbe4550f102756973754c67f77abf6960",
    "llm-dlc/loops/result-inventory-results.md": "5f274cd5971d2982e381d3cdb5f36a336439bd111ac7c74a981d679ff7e4ad9d"
  },
  "id": "result-inventory",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "A bounded offline reader checks a frozen ITL landing and returns the collector’s root and shard bytes without reading generated indexes.",
  "title": "Rebuild result indexes from an admitted receipt tree"
}
```
