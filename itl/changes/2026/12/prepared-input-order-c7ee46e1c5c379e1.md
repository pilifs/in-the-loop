# Check result availability before adding dependency edges

Bind each prepared result to its actual resolver step and reject impossible timing even when a clock is missing. All 777 simulated contradictions were caught. Both historical imports retained all four early uses and 159 gaps with unchanged pins.

- [lib.rs](../../../../engine/bridge/src/lib.rs)
- [handoffs.rs](../../../../engine/src/precedence/handoffs.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)
- [gates.py](../../../../llm-dlc/tools/loop_review/gates.py)
- [path_graph.py](../../../../llm-dlc/tools/loop_review/path_graph.py)
- [supply_capture.py](../../../../llm-dlc/tools/loop_review/supply_capture.py)
- [test_loop_supply.py](../../../../llm-dlc/tools/test_loop_supply.py)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "engine/bridge/src/lib.rs": "bb4311359e411259d045895a63f04915ff9e074439eb16eeee6363d777df11db",
    "engine/src/precedence/handoffs.rs": "eebb0b6f887743beb6b999192e97d4d160dc390c77326c940f1022b602d587e2",
    "lib/tests/event_engine.rs": "bd33ac44a8936e112c25c02df5201284062ac5e0e718bc88dd528b1071d078d6",
    "llm-dlc/tools/loop_review/gates.py": "d1ea1105a0826c1d66c547256be240ee96338e317281fc40bfa54b4b8f995430",
    "llm-dlc/tools/loop_review/path_graph.py": "1a8dca014572bb5d829d49f49a4a26cd5005ed0489e8a1f66522797db7d3145e",
    "llm-dlc/tools/loop_review/supply_capture.py": "2deb7e7e27994505eb7fbb0f19c58b950a332e32f2b29f42d321fe03e62a0011",
    "llm-dlc/tools/test_loop_supply.py": "086fb6f27dbf2c1e3fc631a1b6ffaf95e7f7ec5a88854f7809d59c3b445e61a0"
  },
  "id": "prepared-input-order",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Bind each prepared result to its actual resolver step and reject impossible timing even when a clock is missing. All 777 simulated contradictions were caught. Both historical imports retained all four early uses and 159 gaps with unchanged pins.",
  "title": "Check result availability before adding dependency edges"
}
```
