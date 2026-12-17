# Price the remaining experiments on an observed branch

Recheck transferred files and their prerequisites before asking for the least expensive additional independent matches. The lower bound excludes paths already resolved by evidence.

- [check_queries.py](../../../../engine/python/check_queries.py)
- [itl.py](../../../../engine/python/itl.py)
- [forks.rs](../../../../engine/src/dependencies/forks.rs)
- [consequences.rs](../../../../engine/tests/consequences.rs)

```json
{
  "brief": "getintheloop-causal-graph-north-star",
  "evidence": {
    "engine/python/check_queries.py": "0a8d5dd53d2a394c4c5382df729546e880edc39483052f6d118e8fedb8fb00f8",
    "engine/python/itl.py": "f806879bf383b3957c92de3af7de4870ff17f0273f49de13d68676c9beb77f54",
    "engine/src/dependencies/forks.rs": "f7c089c338e01be81ae647678c64ecde1b48088e67ddf10f59e463503d469e44",
    "engine/tests/consequences.rs": "4339a859809682965466f9d404fdb79d7afac6b9fab70a4381c5063f0d159695"
  },
  "id": "price-after-transfer",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Recheck transferred files and their prerequisites before asking for the least expensive additional independent matches. The lower bound excludes paths already resolved by evidence.",
  "title": "Price the remaining experiments on an observed branch"
}
```
