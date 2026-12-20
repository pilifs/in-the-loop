# The job runner sleeps a second a turn: a wait a finishing job ends takes 25% off the pipeline's tests (not applied)

jobs/pipeline.py run ends each loop turn with time.sleep(1), so a finished job is noticed up to a second later. A trial on two exports replaces the sleep with an event the worker sets as it ends and keeps the memory floor's look once a second (without that, the relief test stops a second job). The 35 test files of jobs/ and the pipeline take 329.7 s where they took 442.3, same outcomes. Not applied: the file is one the events run changes. The patch is in the results page.

- [events-review-refactor-results.md](../../../../llm-dlc/loops/events-review-refactor-results.md)

```json
{
  "evidence": {
    "llm-dlc/loops/events-review-refactor-results.md": "2786101e0d81f8fe939a7ecf303d841def4236b23d89020b8b8218dc7938a53a"
  },
  "id": "runner-wakes-at-a-jobs-end-proposal",
  "kind": "finding",
  "schema": "itl-change/v1",
  "scope": "jobs/pipeline.py run ends each loop turn with time.sleep(1), so a finished job is noticed up to a second later. A trial on two exports replaces the sleep with an event the worker sets as it ends and keeps the memory floor's look once a second (without that, the relief test stops a second job). The 35 test files of jobs/ and the pipeline take 329.7 s where they took 442.3, same outcomes. Not applied: the file is one the events run changes. The patch is in the results page.",
  "title": "The job runner sleeps a second a turn: a wait a finishing job ends takes 25% off the pipeline's tests (not applied)"
}
```
