# Show the registered submission command for shared setup jobs

The setup tool now distinguishes an ordinary submission from a whole-brief setup. Both the pin and task commands use the registered route in a whole-brief setup session. Generated job bytes and per-position admission checks stay the same.

- [README.md](../../../../jobs/README.md)
- [setup.py](../../../../jobs/setup.py)
- [test_setup.py](../../../../jobs/test_setup.py)
- [batch_evidence.py](../../../../llm-dlc/tools/batch_evidence.py)
- [test_brief_batch.py](../../../../llm-dlc/tools/test_brief_batch.py)

```json
{
  "brief": "itl-documentation-north-star",
  "evidence": {
    "jobs/README.md": "c390b37f085fc71459bddc6199ab9429a2f063661b484711395db2d856018c8f",
    "jobs/setup.py": "c67fb6c3d2f09f2803cb1ea203425d135b8292e6f273acf1107d9bf28aa93605",
    "jobs/test_setup.py": "bf6f0c33153a4a2a2a65a6fd7178c329df99bb629280d1f3072c8c4e9e9193f4",
    "llm-dlc/tools/batch_evidence.py": "888301cc7e3214fe872113921a3fef604a72ac42964c94aba281d406c7ea89bc",
    "llm-dlc/tools/test_brief_batch.py": "9fa95a17cea8cde3c63d85ba65d0000d1fe42c4b6d6029d7f221e0d54fbc48d6"
  },
  "id": "shared-setup-guidance",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "The setup tool now distinguishes an ordinary submission from a whole-brief setup. Both the pin and task commands use the registered route in a whole-brief setup session. Generated job bytes and per-position admission checks stay the same.",
  "title": "Show the registered submission command for shared setup jobs"
}
```
