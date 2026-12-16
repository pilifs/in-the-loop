# Compare planner budgets at the first unsupported model request

Replay all 17 observable admission decisions from four operator reports. Inspect exact token thresholds and see why a changed prompt needs a new context measurement before another model call.

- [operator.json](../../../../lib/benchmark/external-upgrades/operator/claude-native-resume-results/opening-reports/V0/u-d8e01af4/operator.json)
- [meter.py](../../../../llm-dlc/tools/loop_review/meter.py)
- [model-budget.md](../../../../llm-dlc/tools/loop_review/model-budget.md)

```json
{
  "brief": "getintheloop-north-star",
  "evidence": {
    "lib/benchmark/external-upgrades/operator/claude-native-resume-results/opening-reports/V0/u-d8e01af4/operator.json": "3083c75cd1778d44d0a42b971d5a9d0ff520d662c431d4796b9418c636f4db81",
    "llm-dlc/tools/loop_review/meter.py": "a24fb40ba43c938654a07f255535cd06797b6babfef3cf1effb5499600b012fe",
    "llm-dlc/tools/loop_review/model-budget.md": "3201f5b8d78c94c675966032496c8d14bdcb033497a7d74afac05fe01b203728"
  },
  "id": "planner-token-review",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Replay all 17 observable admission decisions from four operator reports. Inspect exact token thresholds and see why a changed prompt needs a new context measurement before another model call.",
  "title": "Compare planner budgets at the first unsupported model request"
}
```
