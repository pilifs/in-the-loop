# Give the live step rule only the inputs its review can reproduce

A command-sensitive control differed at all 5,793 recorded steps before the adapter and none afterwards. The runner preserves the existing timeout behavior.

- [pipeline.py](../../../../jobs/pipeline.py)
- [getintheloop-north-star-results.md](../../../../llm-dlc/loops/getintheloop-north-star-results.md)
- [test_runner_history.py](../../../../llm-dlc/tools/test_runner_history.py)

```json
{
  "brief": "getintheloop-north-star",
  "evidence": {
    "jobs/pipeline.py": "e396d03134e209d0ddd68bcaf0cdba09cf445b9dcaf639e03d5de83d3a44aa00",
    "llm-dlc/loops/getintheloop-north-star-results.md": "c4e2d0f709909ec48a2aa22332303f596aa8b61eca6b6708e9803035e8ae3b0e",
    "llm-dlc/tools/test_runner_history.py": "9d0b95344f974e1c9017a052faa3a43ebb31a35d848d8678654c054c2d3403e6"
  },
  "id": "normalize-step-rule-inputs",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "A command-sensitive control differed at all 5,793 recorded steps before the adapter and none afterwards. The runner preserves the existing timeout behavior.",
  "title": "Give the live step rule only the inputs its review can reproduce"
}
```
