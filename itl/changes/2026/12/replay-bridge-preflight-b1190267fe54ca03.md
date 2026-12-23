# Give a rebuild command when the test bridge cannot load

Stop before running tests if the selected library cannot load or lacks a required symbol. Preserve the loader diagnostic and show the build command for the selected target.

- [test_costs.py](../../../../lib/tools/test_costs.py)
- [test_test_costs.py](../../../../lib/tools/test_test_costs.py)

```json
{
  "evidence": {
    "lib/tools/test_costs.py": "484d63db495cf7a18fd49d8c7ab205605f75ce14ce1950ff4474482e1b478f9e",
    "lib/tools/test_test_costs.py": "287f33cef04e78a0900ac401a81aa0c17723b9d6cf62f45911c765696257a10a"
  },
  "id": "replay-bridge-preflight",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Stop before running tests if the selected library cannot load or lacks a required symbol. Preserve the loader diagnostic and show the build command for the selected target.",
  "title": "Give a rebuild command when the test bridge cannot load"
}
```
