# Read spooled observations once and qualify fields before counting

Inventory import checks canonical bytes without reading each stored row again. Counts use the prepared facts and gaps. Threshold and any-match reports share their bounds calculation while keeping the original witnesses.

- [itl_inference.py](../../../../engine/python/itl_inference.py)
- [itl_questions.py](../../../../engine/python/itl_questions.py)
- [itl_support.py](../../../../engine/python/itl_support.py)
- [test_inference.py](../../../../engine/python/test_inference.py)
- [test_questions.py](../../../../engine/python/test_questions.py)
- [test_support.py](../../../../engine/python/test_support.py)

```json
{
  "evidence": {
    "engine/python/itl_inference.py": "30d77cdc1fb2cf94fde4de8b5dfe43c7a526788d988cb39cd6e54829388a58d1",
    "engine/python/itl_questions.py": "f1e534a6beb3facebb7a826576ecf8d038356d99118b745e88e63976d85bba56",
    "engine/python/itl_support.py": "5e59652152828e58b1b066293d294b96659e48d73e82b86fe44f48444fff2a68",
    "engine/python/test_inference.py": "cc17e39da8931427aa4ff2104c50575dd13424392995b53beeb659c77189e593",
    "engine/python/test_questions.py": "49ff156fed45da38f48551a6fb0d037710639ceacd985da39b8838745683045e",
    "engine/python/test_support.py": "b3849716cff2194e48601360b04b1c65d6bafb58de2313f15bf255d4bd069896"
  },
  "id": "inference-import-and-readings",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Inventory import checks canonical bytes without reading each stored row again. Counts use the prepared facts and gaps. Threshold and any-match reports share their bounds calculation while keeping the original witnesses.",
  "title": "Read spooled observations once and qualify fields before counting"
}
```
