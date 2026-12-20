# Reuse verified timing events when estimating test costs

Cost estimates compare complete measurements in bounded lookups. The journal still decides conflicts and the shared batch writer handles collections that exceed one append.

- [cost_events.py](../../../../lib/tools/cost_events.py)
- [test_cost_observations.py](../../../../lib/tools/test_cost_observations.py)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "lib/tools/cost_events.py": "dcac38bfe126ec94c94b3522546458dee2c95ca5f270eb9c142dffc163503b61",
    "lib/tools/test_cost_observations.py": "ff1e245c7acc1f998459222eebe92afaff108c53a8c7f3088d90e7eda59b3214"
  },
  "id": "reuse-cost-timing-events",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Cost estimates compare complete measurements in bounded lookups. The journal still decides conflicts and the shared batch writer handles collections that exceed one append.",
  "title": "Reuse verified timing events when estimating test costs"
}
```
