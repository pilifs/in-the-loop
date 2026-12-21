# Poll short stand-in cycles at 50 ms in the shared test helper

Reuse the review fixture’s module-local clock in single-run and brief-queue tests. Only the wait helper shortens single_run sleeps. Live polling, clock readings, deadlines and terminal assertions stay intact.

- [test_review_phase.py](../../../../llm-dlc/tools/test_review_phase.py)
- [test_single_run.py](../../../../llm-dlc/tools/test_single_run.py)

```json
{
  "evidence": {
    "llm-dlc/tools/test_review_phase.py": "6fe16bc7e9ac1be52cf9ad3a647d29da8f1e07952169d64e85ab09aa20b2b134",
    "llm-dlc/tools/test_single_run.py": "aa2c57962a5f1a9a8bc941073cff48c73d74481674e6bc7a3f93f009f3dba28b"
  },
  "id": "short-stand-in-polling",
  "kind": "regression",
  "schema": "itl-change/v1",
  "scope": "Reuse the review fixture’s module-local clock in single-run and brief-queue tests. Only the wait helper shortens single_run sleeps. Live polling, clock readings, deadlines and terminal assertions stay intact.",
  "title": "Poll short stand-in cycles at 50 ms in the shared test helper"
}
```
