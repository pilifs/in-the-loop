# Test further evidence losses on a saved support view

Replay a restricted answer and test one more missing record at a time. Compare transitions by record and case across views. Two npm readings each have 26 records whose loss costs an answer, with three changed effects and two unpaired trials.

- [itl_catalog.py](../../../../engine/python/itl_catalog.py)
- [itl_support.py](../../../../engine/python/itl_support.py)
- [test_catalog.py](../../../../engine/python/test_catalog.py)
- [getintheloop-questions-north-star-results.md](../../../../llm-dlc/loops/getintheloop-questions-north-star-results.md)

```json
{
  "brief": "getintheloop-questions-north-star",
  "evidence": {
    "engine/python/itl_catalog.py": "60b23bb89ab1b3aa8bf03681e0add904a53719c0f23316ce56a8c8ee9b4d6a4d",
    "engine/python/itl_support.py": "a4bddddc660bf47105f34587aa8b27ebd57ade3d29cb0833cb8a319e6c1ee312",
    "engine/python/test_catalog.py": "d5de0c4b08cfa12f5eb05a476c34bd4406dba7c7857d531ff015c8331603c00e",
    "llm-dlc/loops/getintheloop-questions-north-star-results.md": "c63918c071bce297f2ca248bafdd6abf1850a15fc3c5067aeb308ba8fba41611"
  },
  "id": "questions-further-loss",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Replay a restricted answer and test one more missing record at a time. Compare transitions by record and case across views. Two npm readings each have 26 records whose loss costs an answer, with three changed effects and two unpaired trials.",
  "title": "Test further evidence losses on a saved support view"
}
```
