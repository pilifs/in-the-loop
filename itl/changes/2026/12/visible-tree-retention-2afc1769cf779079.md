# Preserve recent results trees through successive evictions

Keep the canonical and visible trees first on each necessary save, then keep older entries in their saved order. A warm hit avoids rewriting the cache. Give each save an exclusive temporary so failure cannot discard the prior cache or another save. The runner admission rules and clocks are unchanged.

- [pipeline.py](../../../../jobs/pipeline.py)
- [test_view.py](../../../../jobs/test_view.py)
- [capacity_versions.py](../../../../llm-dlc/tools/loop_review/capacity_versions.py)

```json
{
  "evidence": {
    "jobs/pipeline.py": "9948a4de0e470dcc9bc098cfd9e0eef8267e5804cdc22cdc240023f64410ec17",
    "jobs/test_view.py": "11b632e1df3c9a68f02ac9908ea43d08fc6a46eed0aba90ec17bd98a0d6ebf17",
    "llm-dlc/tools/loop_review/capacity_versions.py": "1a60f66b9122261747f62258d96c559d215a1957321653e7651742ec83d864fe"
  },
  "id": "visible-tree-retention",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Keep the canonical and visible trees first on each necessary save, then keep older entries in their saved order. A warm hit avoids rewriting the cache. Give each save an exclusive temporary so failure cannot discard the prior cache or another save. The runner admission rules and clocks are unchanged.",
  "title": "Preserve recent results trees through successive evictions"
}
```
