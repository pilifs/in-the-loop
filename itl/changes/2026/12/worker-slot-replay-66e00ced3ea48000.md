# Record worker assignments and bound historical conflicts

A lower limit of eight workers conflicts with at least 44 recorded admissions, including 37 passes. New claims and results record the active assignments so the reader can resolve jobs started in the same second.

- [worker_slots.py](../../../../jobs/worker_slots.py)
- [admissions.md](../../../../llm-dlc/tools/loop_review/admissions.md)
- [workers.py](../../../../llm-dlc/tools/loop_review/workers.py)
- [test_pipeline.py](../../../../verification/test_pipeline.py)

```json
{
  "brief": "getintheloop-north-star",
  "evidence": {
    "jobs/worker_slots.py": "27cf29e36da9f18ba5c79d7e67347f53b5ca2f773e92aeb12a21db0a79693573",
    "llm-dlc/tools/loop_review/admissions.md": "a717ceaadd56cf9696c85fce719d3e85384c3c46cb838aa2bbebaa73e023acff",
    "llm-dlc/tools/loop_review/workers.py": "7975b3dfc4ea614f3cb9b69045480c1567e148fc03b9a4297fe2ac06c76ed5a4",
    "verification/test_pipeline.py": "ff6d596fa47bf8d42fa9fa05c6b3d6abaec7b3e0fdb8bdfafbe106a1cb985df2"
  },
  "id": "worker-slot-replay",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "A lower limit of eight workers conflicts with at least 44 recorded admissions, including 37 passes. New claims and results record the active assignments so the reader can resolve jobs started in the same second.",
  "title": "Record worker assignments and bound historical conflicts"
}
```
