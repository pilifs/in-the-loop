# Keep assembly alerts pending until the watcher flushes its report

An interrupted poll or broken output pipe leaves the assembly notification available on the next poll. A failure after the flush can repeat a report.

- [queue_keeping.py](../../../../llm-dlc/tools/queue_keeping.py)
- [single_run.py](../../../../llm-dlc/tools/single_run.py)
- [test_queue_keeping.py](../../../../llm-dlc/tools/test_queue_keeping.py)

```json
{
  "brief": "getintheloop-north-star",
  "evidence": {
    "llm-dlc/tools/queue_keeping.py": "298557c11504c84014064fb18a9a2f731c23ebe3a871913c657592e5e9e56148",
    "llm-dlc/tools/single_run.py": "b65df28e2dd5d74dc110058777d5082f851429508c8f5a8fcd5e41b9c8b6947b",
    "llm-dlc/tools/test_queue_keeping.py": "99c742c64fe54183e3724dee1841bfff65c7a604ea1d8543a2dc44909a26a7f9"
  },
  "id": "watcher-inbox-acknowledgement",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "An interrupted poll or broken output pipe leaves the assembly notification available on the next poll. A failure after the flush can repeat a report.",
  "title": "Keep assembly alerts pending until the watcher flushes its report"
}
```
