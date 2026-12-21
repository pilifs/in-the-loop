# Follow job requests and their results from a factory turn

The jobs, turns and legs views share the returned work and matching receipts at a selected journal revision. A direct reuse separates the new request from the run on the stored file. A direct retry records whether the batch row advanced and still requires its own specification.

- [job_events.py](../../../../jobs/job_events.py)
- [pipeline.py](../../../../jobs/pipeline.py)
- [test_batch_observation.py](../../../../jobs/test_batch_observation.py)
- [factory-events.md](../../../../llm-dlc/factory-events.md)
- [event_demo.py](../../../../llm-dlc/tools/event_demo.py)
- [factory_events.py](../../../../llm-dlc/tools/factory_events.py)
- [test_factory_events.py](../../../../llm-dlc/tools/test_factory_events.py)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "jobs/job_events.py": "ac2666c265ba35c05ce60f072aaa191abe18865852ac44fc8eeb3f483147fa3f",
    "jobs/pipeline.py": "7001ceed493aa091e272bf65730272f177f81e01db7d3b7546c2f2943345a4bd",
    "jobs/test_batch_observation.py": "4ee49e8b7b1ad82fcb71dd6cd175b102917994e6e19a18a9a33af378b0e7c996",
    "llm-dlc/factory-events.md": "60490713b8f5cde46a0b0fc9e5e158f370ff658b08062d43ff6fb968132dc3b8",
    "llm-dlc/tools/event_demo.py": "ab53526dcbe534ebdf6fc749a8a5fb8585968e3ab92d07f3cef045a517a8c154",
    "llm-dlc/tools/factory_events.py": "acbef22d74a635b4119286aa8b1ab7f25001aadf2e0f9654c32f12f3f766b58f",
    "llm-dlc/tools/test_factory_events.py": "4a908d268497ea78a8859520a40fe3866cef164b97834c863d1b8992e74b84ba"
  },
  "id": "event-job-turns",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The jobs, turns and legs views share the returned work and matching receipts at a selected journal revision. A direct reuse separates the new request from the run on the stored file. A direct retry records whether the batch row advanced and still requires its own specification.",
  "title": "Follow job requests and their results from a factory turn"
}
```
