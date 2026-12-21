# Require matching evidence before preferring a different attempt

A selection can compare named files with the original winner before ranking, including after a wait. The checked proposal retains the evidence for excluding candidates.

- [check_queries.py](../../../../engine/python/check_queries.py)
- [itl.py](../../../../engine/python/itl.py)
- [selection.rs](../../../../engine/src/selection.rs)
- [consequences.rs](../../../../engine/tests/consequences.rs)

```json
{
  "brief": "getintheloop-causal-graph-north-star",
  "evidence": {
    "engine/python/check_queries.py": "42779010be6ae8dcafab581e5af05e6a56c0e2f6af69d518f9d705f8d6ffa96a",
    "engine/python/itl.py": "33e52703692428d5438089e83035c49e0b2886953c24271e360dcc645ffcd1f2",
    "engine/src/selection.rs": "af832be1836e6604f9a06452e51f4fca9cb68ac93bddc559784d5c7916257bf7",
    "engine/tests/consequences.rs": "6879f5a71f5167d17f05e7f88fa113d4fd6ea7c8a538fdc42193b46299e0e1a5"
  },
  "id": "require-output-match",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "A selection can compare named files with the original winner before ranking, including after a wait. The checked proposal retains the evidence for excluding candidates.",
  "title": "Require matching evidence before preferring a different attempt"
}
```
