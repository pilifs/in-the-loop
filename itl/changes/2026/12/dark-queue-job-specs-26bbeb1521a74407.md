# Reuse parsed job files within one queue comparison batch

Each batch keeps a bounded set of job files by Git blob ID. Each look rechecks types, source commits and eligibility. A missing or mismatched blob stops the comparison before a later head can substitute its version. A malformed job still permits the next valid version.

- [dark_queue.py](../../../../factory/services/dark_queue.py)
- [test_dark_queue.py](../../../../factory/test_dark_queue.py)
- [pipeline.py](../../../../jobs/pipeline.py)

```json
{
  "evidence": {
    "factory/services/dark_queue.py": "24a7abf1d3eb49b42123b9360704e41e6fcf288445e9624c78875341009348a5",
    "factory/test_dark_queue.py": "5bad330bd838e3ab5465bab46468ecb3948f1b51653ef92ecd5d2703ec860000",
    "jobs/pipeline.py": "493c6da46a8ca31cd320cd4c743fe6ff56ff9ae37968ee1f40c8e75cabd6f398"
  },
  "id": "dark-queue-job-specs",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Each batch keeps a bounded set of job files by Git blob ID. Each look rechecks types, source commits and eligibility. A missing or mismatched blob stops the comparison before a later head can substitute its version. A malformed job still permits the next valid version.",
  "title": "Reuse parsed job files within one queue comparison batch"
}
```
