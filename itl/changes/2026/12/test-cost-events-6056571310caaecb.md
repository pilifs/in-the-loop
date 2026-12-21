# Follow an inventory estimate to the measured attempts it considered

The cost tool records requests, verified timings and completed inventory writes separately. Local estimates use existing observations without running tests or clearing a pending writer delivery.

- [cost_events.py](../../../../lib/tools/cost_events.py)
- [test_cost_observations.py](../../../../lib/tools/test_cost_observations.py)
- [test_costs.py](../../../../lib/tools/test_costs.py)
- [event_demo.py](../../../../llm-dlc/tools/event_demo.py)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "lib/tools/cost_events.py": "94d77f0531d3e69d1f95f6609e7581e96bec27d002b696dd179e8289c1f2a4d7",
    "lib/tools/test_cost_observations.py": "3fdf0bb04042bea306e2e37715f1ac444e8dfd0ffe3102fc3414dbdd72f62f27",
    "lib/tools/test_costs.py": "69b01b65d46dda7293caf554dc287eeed29de912cdc4b7ee11fc3f83bc87687a",
    "llm-dlc/tools/event_demo.py": "459077f61489cc1e64dcebfa25613bb28d9cfec615e565e32b0d9c5f26d4f31f"
  },
  "id": "test-cost-events",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The cost tool records requests, verified timings and completed inventory writes separately. Local estimates use existing observations without running tests or clearing a pending writer delivery.",
  "title": "Follow an inventory estimate to the measured attempts it considered"
}
```
