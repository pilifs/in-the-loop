# Seven tenths of a warm sync.py check are two things left unchanged

A warm sync.py check takes 7.7 s of processor time. 3.5 s restore each of 59 captured logs from its index (237,190 segments, 364 MB; writer_checks.py, capture_store.py, capture_index.py), and 2.1 s decode every readiness receipt (620 files, 701 MB, one of 196 MB; jobs/pipeline.py proposed_sources). Both measured, with fixes; one file is the events run's and the others the commit writer's.

- [events-review-refactor-results.md](../../../../llm-dlc/loops/events-review-refactor-results.md)

```json
{
  "evidence": {
    "llm-dlc/loops/events-review-refactor-results.md": "90bb67b9ec0c17a547a3204c757284dc3380f6ac1ebe4aae78198da07ab4e6f8"
  },
  "id": "warm-check-two-costs",
  "kind": "finding",
  "schema": "itl-change/v1",
  "scope": "A warm sync.py check takes 7.7 s of processor time. 3.5 s restore each of 59 captured logs from its index (237,190 segments, 364 MB; writer_checks.py, capture_store.py, capture_index.py), and 2.1 s decode every readiness receipt (620 files, 701 MB, one of 196 MB; jobs/pipeline.py proposed_sources). Both measured, with fixes; one file is the events run's and the others the commit writer's.",
  "title": "Seven tenths of a warm sync.py check are two things left unchanged"
}
```
