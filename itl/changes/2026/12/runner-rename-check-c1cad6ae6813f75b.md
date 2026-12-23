# Check both sides of a rename before handing over a runner

Git can list a move between a test and a live runner module in one row. Filtering that row as a test let a runner hand over to uncommitted code. Ask for each path separately. In a disposable checkout, moves in either direction now block handover until the change is committed or undone.

- [pipeline.py](../../../../jobs/pipeline.py)
- [test_view.py](../../../../jobs/test_view.py)

```json
{
  "evidence": {
    "jobs/pipeline.py": "477da0964ba24364a32cabb71edf10bb5d0efd2127dfc2a75148dbee10d720b4",
    "jobs/test_view.py": "81f7f8c56740853f49b24d60aa741841e986d5b42b6945668defd2fcb9297cc5"
  },
  "id": "runner-rename-check",
  "kind": "regression",
  "schema": "itl-change/v1",
  "scope": "Git can list a move between a test and a live runner module in one row. Filtering that row as a test let a runner hand over to uncommitted code. Ask for each path separately. In a disposable checkout, moves in either direction now block handover until the change is committed or undone.",
  "title": "Check both sides of a rename before handing over a runner"
}
```
