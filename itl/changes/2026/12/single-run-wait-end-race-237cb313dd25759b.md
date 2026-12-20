# single_run.py wait can say a loop is gone while its controller records the end

llm-dlc/tools/single_run.py next_thing judges by a record read before the check that the loop runs: between the controller's record of the end and its event, wait answers that the process is gone and that start continues the run. Reproduced on a made-up run. Met once in test_single_run.py under load; its helper now looks once more when an end comes without its event. The fix in single_run.py waits: the file is the events run's.

- [events-review-refactor-results.md](../../../../llm-dlc/loops/events-review-refactor-results.md)
- [test_single_run.py](../../../../llm-dlc/tools/test_single_run.py)

```json
{
  "evidence": {
    "llm-dlc/loops/events-review-refactor-results.md": "9bcb9534054c417f1a40310b53070646b6d41d6f827e05b8dfdff81bc0d2a971",
    "llm-dlc/tools/test_single_run.py": "00d665825e94c7d911a9fb4586337b6a71fa4f280e23711f2f01d1f9ee7f464d"
  },
  "id": "single-run-wait-end-race",
  "kind": "finding",
  "schema": "itl-change/v1",
  "scope": "llm-dlc/tools/single_run.py next_thing judges by a record read before the check that the loop runs: between the controller's record of the end and its event, wait answers that the process is gone and that start continues the run. Reproduced on a made-up run. Met once in test_single_run.py under load; its helper now looks once more when an end comes without its event. The fix in single_run.py waits: the file is the events run's.",
  "title": "single_run.py wait can say a loop is gone while its controller records the end"
}
```
