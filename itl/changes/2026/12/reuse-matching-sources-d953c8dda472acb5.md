# Reassess competing file matches under a new combination of edits

The graph checks which files have a grounded source. Replaying an allocation can carry its actual substitutions into another proposal, with each omission checked again.

- [check_queries.py](../../../../engine/python/check_queries.py)
- [itl.py](../../../../engine/python/itl.py)
- [forks.rs](../../../../engine/src/dependencies/forks.rs)
- [grounding.rs](../../../../engine/src/dependencies/forks/grounding.rs)
- [consequences.rs](../../../../engine/tests/consequences.rs)
- [getintheloop-causal-graph-north-star-results.md](../../../../llm-dlc/loops/getintheloop-causal-graph-north-star-results.md)

```json
{
  "brief": "getintheloop-causal-graph-north-star",
  "evidence": {
    "engine/python/check_queries.py": "71bc9844ed51eb9e6aa85e096d1fddfbc07a12ab66ce345b7fb5eaba4aa756a7",
    "engine/python/itl.py": "f1f37be62f9c219de432541c293d316694ca6c39b5b4243b22c211adda0ab5b3",
    "engine/src/dependencies/forks.rs": "b1e36ff5d4a69035c869c68cffef6db6f4cd8bbb53cfb1c9e14afa6109d2ed59",
    "engine/src/dependencies/forks/grounding.rs": "8fccb6367ff99f0f23180d75ebf06d352873eba5be12afb656869fc50f16cdbc",
    "engine/tests/consequences.rs": "9a4b82b6b3599a3324e8d96785f35e7524422eaec478ce1b2d7d902b30a1e45d",
    "llm-dlc/loops/getintheloop-causal-graph-north-star-results.md": "b6e5b07c50a097ef7a5f51751c84812d0db2eacd571eb87825d95b8187c27250"
  },
  "id": "reuse-matching-sources",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The graph checks which files have a grounded source. Replaying an allocation can carry its actual substitutions into another proposal, with each omission checked again.",
  "title": "Reassess competing file matches under a new combination of edits"
}
```
