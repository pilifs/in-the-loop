# Keep requested reports and the original operation during setup

A partial fetch must use the same specification as the full task. The separate verification job now hands on optional Maven reports along with the archive inventory and stops when one is missing.

- [case_task.py](../../../../jobs/case_task.py)
- [readiness.py](../../../../jobs/readiness.py)
- [template.py](../../../../jobs/template.py)
- [test_case_task.py](../../../../jobs/test_case_task.py)
- [test_door.py](../../../../jobs/test_door.py)

```json
{
  "evidence": {
    "jobs/case_task.py": "b6905f4fcc087c2b85429ea9e594d6eb38d8ae07b53ad07cf11751faf1a57efc",
    "jobs/readiness.py": "fabff276077875394771516e1b0906b28d7f5009c94e8cd78f2362b97b1a25b0",
    "jobs/template.py": "82f30f1aac67606aba613c31cae1dfb36a698358a45c0da7be010ea6087d3409",
    "jobs/test_case_task.py": "5f0a16913f2c0ad3bfa3c28db9ca4618903dfe503d26c7f8d4a08aaf65a777d6",
    "jobs/test_door.py": "c1679994a3c87660371a37e85c982f8af653de17c18f077930cf8a8e0d25159f"
  },
  "id": "setup-task-readback",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "A partial fetch must use the same specification as the full task. The separate verification job now hands on optional Maven reports along with the archive inventory and stops when one is missing.",
  "title": "Keep requested reports and the original operation during setup"
}
```
