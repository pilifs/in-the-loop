# Keep a passing replacement closed across runner handover

When a replacement passed in one workspace and its receipt awaited collection, a new runner in another workspace started the original again. Both the queue view and the runner now use the staged result to prevent that duplicate start. Jobs depending on the outputs still wait. An isolated two-workspace test exercised the view before and after handover, the fresh job and the skipped original.

- [pipeline.py](../../../../jobs/pipeline.py)
- [scheduling.py](../../../../jobs/scheduling.py)
- [test_view.py](../../../../jobs/test_view.py)

```json
{
  "evidence": {
    "jobs/pipeline.py": "33e04e5f998feb6471c594a6eaef7283654f97f7ea5fbf2e3a38ff13199db3b6",
    "jobs/scheduling.py": "3bf921d645d853e6e65c7e41edc83034fd0f3d97db873ed73c3b0302a67bc820",
    "jobs/test_view.py": "93b7536810b0fa7d8241aeddca545222da69cfd0949bebc3a55097f561736acf"
  },
  "id": "staged-replacement",
  "kind": "regression",
  "schema": "itl-change/v1",
  "scope": "When a replacement passed in one workspace and its receipt awaited collection, a new runner in another workspace started the original again. Both the queue view and the runner now use the staged result to prevent that duplicate start. Jobs depending on the outputs still wait. An isolated two-workspace test exercised the view before and after handover, the fresh job and the skipped original.",
  "title": "Keep a passing replacement closed across runner handover"
}
```
