# Keep checkpoint fixture pushes in sync with origin

A copied fixture now changes only the Git origin URL, so subsequent retargeting moves fetch and push together as it does in a fresh repository. Cleanup ignores a missing directory at removal time while retaining the process ownership check.

- [test_checkpoint.py](../../../../llm-dlc/tools/test_checkpoint.py)

```json
{
  "evidence": {
    "llm-dlc/tools/test_checkpoint.py": "3ec34e6b116f6756b279659fed632a3273ab7b267427ed9e0dc6e8ef64c6d979"
  },
  "id": "checkpoint-origin-retargeting",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "A copied fixture now changes only the Git origin URL, so subsequent retargeting moves fetch and push together as it does in a fresh repository. Cleanup ignores a missing directory at removal time while retaining the process ownership check.",
  "title": "Keep checkpoint fixture pushes in sync with origin"
}
```
