# Hold the first fixture job until the second result is observed

The nudge and polling tests now release the first job explicitly. Even on a busy host they exercise admission of a second job while the first is still running. They keep the strict comparison of finish times at whole-second precision.

- [test_pipeline.py](../../../../verification/test_pipeline.py)

```json
{
  "evidence": {
    "verification/test_pipeline.py": "b31dbf477f97906f3d06a509e44fd6b6fab6e6318bbee95008627086d627ba97"
  },
  "id": "deterministic-pipeline-overlap",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "The nudge and polling tests now release the first job explicitly. Even on a busy host they exercise admission of a second job while the first is still running. They keep the strict comparison of finish times at whole-second precision.",
  "title": "Hold the first fixture job until the second result is observed"
}
```
