# Read only new job paths after the first complete workspace

Factory now batches Git checks and lists only added job paths once the first tree has supplied every job. Missing or uncertain answers still get full lookups. The report keeps collected passes in the successor chain without opening old attempts.

- [README.md](../../../../factory/README.md)
- [job_report.py](../../../../jobs/job_report.py)
- [pipeline.py](../../../../jobs/pipeline.py)
- [test_job_report.py](../../../../jobs/test_job_report.py)
- [layout.py](../../../../verification/layout.py)
- [Previous change](../../2026/12/factory-now-job-report-343f4f761c6525f7.md)

```json
{
  "evidence": {
    "factory/README.md": "4fdc5416719473ca797b84f00b71c8dcb1ce2f5c4c1c82d8559b6239d9258045",
    "jobs/job_report.py": "669304aead13550a78fc424474e0db68bcde8afab633c5016185656de4c0725a",
    "jobs/pipeline.py": "7d3e190ec86925b63005db42d39860ee8ec0ff969b4357505363e905fd61d448",
    "jobs/test_job_report.py": "233c5a4a432e4ad050959ce5ba330f005fa1789fe6e73cf6e5b44b10a8836775",
    "verification/layout.py": "c17acb4fe80ec003c750839adece116d69a5846a0cd313b60d4dd28e5ff1f72d"
  },
  "id": "factory-now-job-report",
  "kind": "capability",
  "previous": "itl/changes/2026/12/factory-now-job-report-343f4f761c6525f7.md",
  "schema": "itl-change/v1",
  "scope": "Factory now batches Git checks and lists only added job paths once the first tree has supplied every job. Missing or uncertain answers still get full lookups. The report keeps collected passes in the successor chain without opening old attempts.",
  "title": "Read only new job paths after the first complete workspace"
}
```
