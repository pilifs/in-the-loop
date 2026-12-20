# Keep independent client and job history readable across gaps

The turns, jobs and legs reports identify malformed client and submission events on stderr. The join checks each record before using it and keeps strict evidence checks.

- [job_events.py](../../../../jobs/job_events.py)
- [test_batch_observation.py](../../../../jobs/test_batch_observation.py)
- [client_events.py](../../../../llm-dlc/tools/client_events.py)
- [factory_events.py](../../../../llm-dlc/tools/factory_events.py)
- [test_factory_events.py](../../../../llm-dlc/tools/test_factory_events.py)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "jobs/job_events.py": "78e47d40e95488534ec3a4971de58378fc7a08150b6e8b8a0cbb34d77bd4dfa7",
    "jobs/test_batch_observation.py": "070c8b9aa3fbbb6eb8833f807246687f190e86ddbcd5184f5985873a690aa59c",
    "llm-dlc/tools/client_events.py": "dd1a4f7fcdea72ba706696aa6781cb9553049f1df8c7bea968404f9cf4e15819",
    "llm-dlc/tools/factory_events.py": "38ddae47252664bd55c20c00ee1632ace3ff8ad49864db4c6504a9a4c34a8fc9",
    "llm-dlc/tools/test_factory_events.py": "c4bbc41ee70b0334edd9fb192e0255491800f6c232e80cbf307d24344f0729e4"
  },
  "id": "events-client-request-gaps",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "The turns, jobs and legs reports identify malformed client and submission events on stderr. The join checks each record before using it and keeps strict evidence checks.",
  "title": "Keep independent client and job history readable across gaps"
}
```
