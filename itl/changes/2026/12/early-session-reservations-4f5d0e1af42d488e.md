# Recheck the setup slot as the machine reservation is written

Advance setup rechecks the configured session count under the budget lock. A repeated request keeps its slot. Existing work and foreground launches keep their previous access when limits fall.

- [assembly_capacity.py](../../../../jobs/assembly_capacity.py)
- [early_dispatch.py](../../../../llm-dlc/tools/early_dispatch.py)
- [machine_budget.py](../../../../llm-dlc/tools/machine_budget.py)
- [test_machine_budget.py](../../../../llm-dlc/tools/test_machine_budget.py)

```json
{
  "evidence": {
    "jobs/assembly_capacity.py": "50c5713b3b24a5115ca7c7fabca47f398bf78b98160c5d07a56592e11161e2dc",
    "llm-dlc/tools/early_dispatch.py": "ed82f4eb54944ccb66a9669846b9c1cf0158a0e1e56bf70031f55dd20dec7eb1",
    "llm-dlc/tools/machine_budget.py": "804bffe48626408b201125eb995ad88591127d44fba657f25c24b6d14402ff56",
    "llm-dlc/tools/test_machine_budget.py": "8b7d8ab0289ee81b13065527be0e01af78a504a6fffc410ed42ea069201855ad"
  },
  "id": "early-session-reservations",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Advance setup rechecks the configured session count under the budget lock. A repeated request keeps its slot. Existing work and foreground launches keep their previous access when limits fall.",
  "title": "Recheck the setup slot as the machine reservation is written"
}
```
