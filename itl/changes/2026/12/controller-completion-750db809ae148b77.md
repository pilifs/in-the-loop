# Recheck the same controller before suggesting a restart

The controller can finish between two watcher reads and publish its terminal event a moment later. Check the current leg and live process before reporting a missing end, and prefer the recorded outcome.

- [single_run.py](../../../../llm-dlc/tools/single_run.py)
- [test_single_run.py](../../../../llm-dlc/tools/test_single_run.py)

```json
{
  "evidence": {
    "llm-dlc/tools/single_run.py": "0bb5b33d67f2daa00396e7e544e0887cd96bf50271b25c43495e3093dfb5efab",
    "llm-dlc/tools/test_single_run.py": "eae55c43430ac1e46f956f3b4af9936fe5ae51d198495c716e49cbe0123b5c45"
  },
  "id": "controller-completion",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "The controller can finish between two watcher reads and publish its terminal event a moment later. Check the current leg and live process before reporting a missing end, and prefer the recorded outcome.",
  "title": "Recheck the same controller before suggesting a restart"
}
```
