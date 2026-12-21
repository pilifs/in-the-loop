# Compare worker limits offline and check what missing receipts hide

A reviewer can track one job across thirteen ceilings. In 500 generated schedules the worker snapshots reproduced 25,550 conflicts. Whole-second clocks established a lower bound of 11,736.

- [admissions.md](../../../../llm-dlc/tools/loop_review/admissions.md)
- [worker_page.py](../../../../llm-dlc/tools/loop_review/worker_page.py)
- [worker_simulation.py](../../../../llm-dlc/tools/loop_review/worker_simulation.py)

```json
{
  "brief": "getintheloop-north-star",
  "evidence": {
    "llm-dlc/tools/loop_review/admissions.md": "be08e2f20f246a64d8a87f0886aa75243cb80747be3d2edd9fb3a31717ca59ff",
    "llm-dlc/tools/loop_review/worker_page.py": "780721159e46fbc45047e4bcb726f3db42a14e5c742531b07c3ff1c9136fd03a",
    "llm-dlc/tools/loop_review/worker_simulation.py": "f7fd740218edb24e7607669bf202467542ebbfa07dcfcdfc797f8eef64393842"
  },
  "id": "review-worker-ceilings",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "A reviewer can track one job across thirteen ceilings. In 500 generated schedules the worker snapshots reproduced 25,550 conflicts. Whole-second clocks established a lower bound of 11,736.",
  "title": "Compare worker limits offline and check what missing receipts hide"
}
```
