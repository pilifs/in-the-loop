# Expose private receipt failures on the affected attempt

Keep independent receipt failures separate from missing matches. Mark a denied or uncertain write on the existing dispatch, submission intent or physical plan outcome. Preserve reusable plan facts, observer behavior and client permissions. Show only the failure category, with no path or exception text.

- [factory_launch.py](../../../../engine/python/factory_launch.py)
- [job_attempt_events.py](../../../../jobs/job_attempt_events.py)
- [test_job_attempt_events.py](../../../../jobs/test_job_attempt_events.py)
- [client_events.py](../../../../llm-dlc/tools/client_events.py)
- [evidence_coverage.py](../../../../llm-dlc/tools/evidence_coverage.py)
- [evidence_match.py](../../../../llm-dlc/tools/evidence_match.py)
- [evidence_projection.py](../../../../llm-dlc/tools/evidence_projection.py)
- [plan_attempts.py](../../../../llm-dlc/tools/plan_attempts.py)
- [project_plan.py](../../../../llm-dlc/tools/project_plan.py)
- [test_evidence_attempts.py](../../../../llm-dlc/tools/test_evidence_attempts.py)
- [test_plan_attempts.py](../../../../llm-dlc/tools/test_plan_attempts.py)

```json
{
  "evidence": {
    "engine/python/factory_launch.py": "fbd84ae30404273974eae5ea442131fb525110540923172e9bacfc6fe5fcb9bf",
    "jobs/job_attempt_events.py": "ceb807699b82f1dd657402986081bc32e1ffb564ff63527f927a5e6f9ecff946",
    "jobs/test_job_attempt_events.py": "382805fe459540da2d2cc36788ae5b79eb4484b07af32b6c5c89ee34d445e830",
    "llm-dlc/tools/client_events.py": "27c9a62ca9fdf9dee9033f437ecfaff6fc075ed81b3dbd71ad8a23b3e8b7d057",
    "llm-dlc/tools/evidence_coverage.py": "6b928b1c1bd11fddfb56453f11d3c7d4c4fee95fbc46f05586c706cba75a903d",
    "llm-dlc/tools/evidence_match.py": "6ad0f2507b318c81ec4e1f417686b157863d19d66185fa6c536b746cefcc5786",
    "llm-dlc/tools/evidence_projection.py": "f29b1117f53859f134cc192b59513d951f0f6bdeacf41865da2ab54822ecb587",
    "llm-dlc/tools/plan_attempts.py": "457d7c59842778e647b94bf4cd06ed25a3f47cccaaf308d8e91c734e29b4cf8b",
    "llm-dlc/tools/project_plan.py": "981a13a63502854597c1c401cced7089796662f513c5afecc76d93098ef6b7d3",
    "llm-dlc/tools/test_evidence_attempts.py": "d13fa5b0673f1b63f572e7b4e85f2fb71e0f5827dac1d1d36710cb5bdbbb9228",
    "llm-dlc/tools/test_plan_attempts.py": "d92abe80b4bf7535bfd6be6a8e7a0e13115c5a9f7d3698b8af887ddd687b7ba1"
  },
  "id": "boot-u11-receipts",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Keep independent receipt failures separate from missing matches. Mark a denied or uncertain write on the existing dispatch, submission intent or physical plan outcome. Preserve reusable plan facts, observer behavior and client permissions. Show only the failure category, with no path or exception text.",
  "title": "Expose private receipt failures on the affected attempt"
}
```
