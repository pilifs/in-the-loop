# Count factory test and job calls in turn timing

The session display and retrospective timing reader counted tests and job waits through factory as other work. Direct factory test runs and change checks now count as tests, and job waits, lists and lookups count as job queue time. Help, submission and waits for an agent remain separate.

- [session_costs.py](../../../../llm-dlc/tools/session_costs.py)
- [test_turn_split.py](../../../../llm-dlc/tools/test_turn_split.py)

```json
{
  "evidence": {
    "llm-dlc/tools/session_costs.py": "57a78ada886e618c4c8f7c0f4733eda4785c82691c44797061eb5f526084ce22",
    "llm-dlc/tools/test_turn_split.py": "c0ca529a5f82200f2ac648456ff64d12c01812b5d3a7bea88a34a4e3b94e2ef6"
  },
  "id": "factory-turn-activities",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "The session display and retrospective timing reader counted tests and job waits through factory as other work. Direct factory test runs and change checks now count as tests, and job waits, lists and lookups count as job queue time. Help, submission and waits for an agent remain separate.",
  "title": "Count factory test and job calls in turn timing"
}
```
