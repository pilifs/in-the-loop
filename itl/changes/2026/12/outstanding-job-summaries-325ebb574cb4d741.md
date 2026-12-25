# Summarize outstanding jobs in one pass

The watcher counts jobs by state and keeps only the first few names for its preview. For 2,000 alternating finished and queued jobs, it reads 2,000 IDs once and avoids 1,499,500 equality comparisons. The collection hint, reasons and remaining counts stay the same.

- [machine_budget.py](../../../../factory/briefs/machine_budget.py)
- [test_machine_budget.py](../../../../llm-dlc/tools/test_machine_budget.py)

```json
{
  "evidence": {
    "factory/briefs/machine_budget.py": "2436a4601d5b96197f1041163ba22e7f4eb767b25b794a4ac0b27175772d6eb7",
    "llm-dlc/tools/test_machine_budget.py": "26366bf35524626241e91f996da996dca60d3dfdcba994a1c7133fcbb2b23cf2"
  },
  "id": "outstanding-job-summaries",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The watcher counts jobs by state and keeps only the first few names for its preview. For 2,000 alternating finished and queued jobs, it reads 2,000 IDs once and avoids 1,499,500 equality comparisons. The collection hint, reasons and remaining counts stay the same.",
  "title": "Summarize outstanding jobs in one pass"
}
```
