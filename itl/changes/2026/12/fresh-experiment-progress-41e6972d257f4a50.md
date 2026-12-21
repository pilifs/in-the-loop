# Check partial returns against the entire proposed change

Compare supported outcomes after each local experiment while preserving the original scope, outstanding turns and unconfirmed starts. Conflicting requests suppress interim support.

- [request.rs](../../../../engine/cli/src/impact/request.rs)
- [check_queries.py](../../../../engine/python/check_queries.py)
- [itl.py](../../../../engine/python/itl.py)
- [workflow.rs](../../../../engine/standard/src/workflow.rs)
- [getintheloop-causal-graph-north-star-results.md](../../../../llm-dlc/loops/getintheloop-causal-graph-north-star-results.md)

```json
{
  "brief": "getintheloop-causal-graph-north-star",
  "evidence": {
    "engine/cli/src/impact/request.rs": "149d68e5c5d7e192a0534699025e0ae18a15f2a94d80d994dba02058183a5ac6",
    "engine/python/check_queries.py": "e8f2120c995d0b01d1bea73eda775da147631396b2c3d6f79e5a5a9fff33953e",
    "engine/python/itl.py": "084f39b458ce7bc6d4f5164ca3ca4629c60d6b4ac5be9f5784e2ecedc3d6a4cf",
    "engine/standard/src/workflow.rs": "94c80a44abd1b6196c1e4e32d579d5e861890f264fdb60913a69f13181844232",
    "llm-dlc/loops/getintheloop-causal-graph-north-star-results.md": "7f5dc4127221b84efac6463c0e746cd983ea99a190aa9dc2829a7ff8112066cf"
  },
  "id": "fresh-experiment-progress",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Compare supported outcomes after each local experiment while preserving the original scope, outstanding turns and unconfirmed starts. Conflicting requests suppress interim support.",
  "title": "Check partial returns against the entire proposed change"
}
```
