# Combine several observed files in one checked comparison

One verified local journal extension. Count shared inputs once, retain dependent matches, report which assessments stay open.

- [check_queries.py](../../../../engine/python/check_queries.py)
- [itl.py](../../../../engine/python/itl.py)
- [forks.rs](../../../../engine/src/dependencies/forks.rs)
- [workflow.rs](../../../../engine/standard/src/workflow.rs)
- [getintheloop-causal-graph-north-star-results.md](../../../../llm-dlc/loops/getintheloop-causal-graph-north-star-results.md)

```json
{
  "brief": "getintheloop-causal-graph-north-star",
  "evidence": {
    "engine/python/check_queries.py": "9e1dd8b8f017fcff965b21c2537b5161a7cea837c180e1e95d563584728cd0dd",
    "engine/python/itl.py": "e27f3ba832d91c362773bd004c030e5bdee52fa5c0ae5de2f4f6987e6fb7c3d7",
    "engine/src/dependencies/forks.rs": "debdc26c0480a476d1182c7711bcd23d721b345fa911a0251d04578e477a739f",
    "engine/standard/src/workflow.rs": "170e8ba2d89b18d2860db24f5043d59b624505d4f213a4208820e02d80055198",
    "llm-dlc/loops/getintheloop-causal-graph-north-star-results.md": "faae75ea20f4cceb0df40305e3262051c89e16029d29fa9e732c3d4771f122ab"
  },
  "id": "combined-trial-replay",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "One verified local journal extension. Count shared inputs once, retain dependent matches, report which assessments stay open.",
  "title": "Combine several observed files in one checked comparison"
}
```
