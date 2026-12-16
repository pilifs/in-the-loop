# Keep the inputs to each successful local capacity check

The runner records the active claim reservations and the memory samples it used, including a second check with room for foreground work during early setup.

- [pipeline.py](../../../../jobs/pipeline.py)
- [runner_capacity.py](../../../../jobs/runner_capacity.py)
- [admission_capture.py](../../../../llm-dlc/tools/loop_review/admission_capture.py)
- [test_pipeline.py](../../../../verification/test_pipeline.py)

```json
{
  "brief": "getintheloop-north-star",
  "evidence": {
    "jobs/pipeline.py": "cfe280558e6c15a73e50a977ee26d5d0e9700d7fbe8034dbd65856eae0223e3c",
    "jobs/runner_capacity.py": "f21cb86aa750acbc5b0689273cb260985f0269ded57452208c92485635cd881a",
    "llm-dlc/tools/loop_review/admission_capture.py": "8e0630a269a2827d579815f73e2fd6032242523d462378d59a3752a0725f6a15",
    "verification/test_pipeline.py": "544ddad776cc048e1976294d1cf31bbf83721746fb7fe8d173a832b274b722cd"
  },
  "id": "runner-admission-probes",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The runner records the active claim reservations and the memory samples it used, including a second check with room for foreground work during early setup.",
  "title": "Keep the inputs to each successful local capacity check"
}
```
