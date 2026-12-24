# Record a consistent view of jobs finishing during a pass

A worker could finish between the read of running jobs and the list of recent completions. The saved pass then put a single attempt in both. Copy those fields together under the lock that protects worker completion. Formatting, storage and reporting failures stay outside the lock. A test exercises a completion at the timestamp boundary.

- [admission_look.py](../../../../jobs/admission_look.py)
- [costs.json](../../../../lib/tests/costs.json)
- [test_pipeline.py](../../../../verification/test_pipeline.py)

```json
{
  "evidence": {
    "jobs/admission_look.py": "6f2fb6368de15d5ad888aaae04f85a541519c736a1d3d4c49a286b4b198659d4",
    "lib/tests/costs.json": "94ec89158a17858f0b778f6f53146f8dd6abcd67abe756215375b1ff29760e40",
    "verification/test_pipeline.py": "e8312b84e43545706df2bf7d9661f82f56ed63fc147af6549d7e281cf5cd63b8"
  },
  "id": "runner-pass-boundary",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "A worker could finish between the read of running jobs and the list of recent completions. The saved pass then put a single attempt in both. Copy those fields together under the lock that protects worker completion. Formatting, storage and reporting failures stay outside the lock. A test exercises a completion at the timestamp boundary.",
  "title": "Record a consistent view of jobs finishing during a pass"
}
```
