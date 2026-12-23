# Require a full run header before publishing under a session

A run record needs the original start line, including its clock, cycle count and client settings. A mention or a truncated header leaves its session unknown. Existing summaries can still display shorter start lines.

- [test_runs.py](../../../../llm-dlc/tools/test_runs.py)
- [trace_publisher.py](../../../../llm-dlc/tools/trace_publisher.py)

```json
{
  "evidence": {
    "llm-dlc/tools/test_runs.py": "25b78cfc2d45bd7cc4adf92370e3cf358cfa944d02f2070dd2f47ff013034339",
    "llm-dlc/tools/trace_publisher.py": "1104503bcd6e5c4d15e5716d5f34a32ffec2d54313a909929eb11e83ad0691c8"
  },
  "id": "loop-record-attribution",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "A run record needs the original start line, including its clock, cycle count and client settings. A mention or a truncated header leaves its session unknown. Existing summaries can still display shorter start lines.",
  "title": "Require a full run header before publishing under a session"
}
```
