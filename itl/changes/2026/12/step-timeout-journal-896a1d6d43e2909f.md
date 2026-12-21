# Replay the runner’s decisions about stalled work

Each executed step now keeps a bounded record of the CPU and output samples the runner used. The runner and the offline reader share the time rules and can compare a recorded stop with the replayed decision.

- [pipeline.py](../../../../jobs/pipeline.py)
- [timeout_policy.py](../../../../jobs/timeout_policy.py)
- [test_pipeline.py](../../../../verification/test_pipeline.py)

```json
{
  "brief": "getintheloop-north-star",
  "evidence": {
    "jobs/pipeline.py": "6480f28123acb82f64c79933d5af4936fba73302674e65f92096aa3f8c265250",
    "jobs/timeout_policy.py": "a057339317cbd443899415c69a4b88fb2f9ceb7e9e5e4ec92e397e0d60db0fdf",
    "verification/test_pipeline.py": "d22629aa310d13bd3a4f445866dad3d816c5618b16dfb41dd53419b8e330acfd"
  },
  "id": "step-timeout-journal",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Each executed step now keeps a bounded record of the CPU and output samples the runner used. The runner and the offline reader share the time rules and can compare a recorded stop with the replayed decision.",
  "title": "Replay the runner’s decisions about stalled work"
}
```
