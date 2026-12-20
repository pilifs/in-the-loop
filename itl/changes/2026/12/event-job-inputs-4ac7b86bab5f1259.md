# Follow exported results and prepared bundles between jobs

Factory job history joins exact collector pins and readiness bundles in either import order. A runner acknowledgment distinguishes a successful export from a request.

- [job_events.py](../../../../jobs/job_events.py)
- [job_input_events.py](../../../../jobs/job_input_events.py)
- [pipeline.py](../../../../jobs/pipeline.py)
- [factory-events.md](../../../../llm-dlc/factory-events.md)
- [event_demo.py](../../../../llm-dlc/tools/event_demo.py)
- [test_job_inputs.py](../../../../llm-dlc/tools/test_job_inputs.py)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "jobs/job_events.py": "092f5122c6981804f001f357ad0f359292277cc421aaa57ecfd5564413d1e7b4",
    "jobs/job_input_events.py": "c914ecdce63ec05edcfa9b86bdb2b26c49e9733281db8eaf2b8a6ca894a37c3c",
    "jobs/pipeline.py": "35e27fc8f207d47afb222f13845f1794436d5757dc59763131146435d5183277",
    "llm-dlc/factory-events.md": "6caa6d2f9c7ec74c386efc499b0f7ef0780e0aaaa37511f52388c6bae838b258",
    "llm-dlc/tools/event_demo.py": "8c9645d75da98c8a09eaa1944d3b88ab435645f1716e28205415a4aab6e549c4",
    "llm-dlc/tools/test_job_inputs.py": "2f147a30fc3b2e631693cb5a6bfc18d6c430204d10b091d326ac57d4cb5f1d47"
  },
  "id": "event-job-inputs",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Factory job history joins exact collector pins and readiness bundles in either import order. A runner acknowledgment distinguishes a successful export from a request.",
  "title": "Follow exported results and prepared bundles between jobs"
}
```
