# Reconcile managed dispatches and plan checks with private receipts

Preserve dispatch and plan action receipts separately from journal appends. Match repeated prompts by exact leg, selection and invocation, preserve shared plan facts and only suggest contribution links for unambiguous included commits without prior assertions.

- [attempt_roster.py](../../../../jobs/attempt_roster.py)
- [brief_evidence.py](../../../../llm-dlc/tools/brief_evidence.py)
- [client_events.py](../../../../llm-dlc/tools/client_events.py)
- [evidence_coverage.py](../../../../llm-dlc/tools/evidence_coverage.py)
- [evidence_projection.py](../../../../llm-dlc/tools/evidence_projection.py)
- [observation_roster.py](../../../../llm-dlc/tools/observation_roster.py)
- [project_plan.py](../../../../llm-dlc/tools/project_plan.py)
- [recording_archive.py](../../../../llm-dlc/tools/recording_archive.py)
- [test_evidence_attempts.py](../../../../llm-dlc/tools/test_evidence_attempts.py)
- [test_evidence_coverage.py](../../../../llm-dlc/tools/test_evidence_coverage.py)

```json
{
  "evidence": {
    "jobs/attempt_roster.py": "f49c3ea6ba260995509ffcecbb0dda5b95feec4dd39cf2a000eac9938628eabc",
    "llm-dlc/tools/brief_evidence.py": "e6ac1a8008fbb850e862bcc123b01175ca69ea7bba52f63aaa7c6c997990a17e",
    "llm-dlc/tools/client_events.py": "eb849fe2d4eabc4063c4f85187e0cf95333e16e1fa6a54a9ede9734f75e7c3e5",
    "llm-dlc/tools/evidence_coverage.py": "f03bd7894eb8bac2ed8f4354598ed3310a24195ceae7bf687107c5833a173826",
    "llm-dlc/tools/evidence_projection.py": "72f59faaf0767e288e353f010b08102b0ba78be1facd82cf2fbc9b205d5d4a8b",
    "llm-dlc/tools/observation_roster.py": "0c02caae593571d6ad2af03c72854f1b2de0409bb2528f330841f1b6748bf86a",
    "llm-dlc/tools/project_plan.py": "8aa306fc0a3478aa4abc738e615447bb4b92490979461edb6dc8078c4d6856ff",
    "llm-dlc/tools/recording_archive.py": "ae5688cb0d593a6dffc36a2912df49b63688abc33385a218dab5d4f836e1c69d",
    "llm-dlc/tools/test_evidence_attempts.py": "3a660e041b13e1543d23c392062eb059802e6d4da47cfdfe6c472161407c2b2f",
    "llm-dlc/tools/test_evidence_coverage.py": "8a83ea5f5736cf9e44253594b3678af16c5a4fcbeb3ffc8172a8343fa2626e25"
  },
  "id": "boot-dispatch-receipts",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Preserve dispatch and plan action receipts separately from journal appends. Match repeated prompts by exact leg, selection and invocation, preserve shared plan facts and only suggest contribution links for unambiguous included commits without prior assertions.",
  "title": "Reconcile managed dispatches and plan checks with private receipts"
}
```
