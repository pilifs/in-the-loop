# Avoid repeated scans when building session metrics

Each table now tallies rows by their assigned prompt, commit or window. With one call and one tool per prompt, grouping 512 prompts reads the 1,024 source rows once each, down from 524,288 visits. A mixed session pins the bytes of all four outputs.

- [metrics.py](../../../../llm-dlc/tools/metrics.py)
- [test_metrics.py](../../../../llm-dlc/tools/test_metrics.py)

```json
{
  "evidence": {
    "llm-dlc/tools/metrics.py": "881d9c3940f7ff56d5a0047a77b7c47b176e9a0818cbc33d8ee4180cd8aa441f",
    "llm-dlc/tools/test_metrics.py": "1934f14d5f6c3e308f92c9708c413e44c2c28e3a1a2c84315f365daf09078648"
  },
  "id": "session-metrics-grouping",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Each table now tallies rows by their assigned prompt, commit or window. With one call and one tool per prompt, grouping 512 prompts reads the 1,024 source rows once each, down from 524,288 visits. A mixed session pins the bytes of all four outputs.",
  "title": "Avoid repeated scans when building session metrics"
}
```
