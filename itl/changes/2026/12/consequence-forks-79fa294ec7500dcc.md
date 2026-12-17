# Trace changes through local invocations and transfer matching bytes

Declared file and context dependencies share the observed start or completion frame. A sparse Rust fork can preserve a file consumer while reopening a review that used the producer context.

- [impact.rs](../../../../engine/cli/src/impact.rs)
- [adoption.rs](../../../../engine/cli/tests/adoption.rs)
- [forks.rs](../../../../engine/src/dependencies/forks.rs)
- [workflow.rs](../../../../engine/standard/src/workflow.rs)
- [consequences.rs](../../../../engine/tests/consequences.rs)

```json
{
  "brief": "getintheloop-causal-graph-north-star",
  "evidence": {
    "engine/cli/src/impact.rs": "2f8aa056acf91ec658eff611946f8c49964243b8a9d9a7c33715f85f03de94a1",
    "engine/cli/tests/adoption.rs": "643ca91f57e547bffa5a909c7fe5e375a27c2ddbbb2d0ec3f22e095b9650d41a",
    "engine/src/dependencies/forks.rs": "4ba6c0c135985027df66ffea45750ae88b71b74857565040951c56e5b78f5300",
    "engine/standard/src/workflow.rs": "8c0cfcee3fbba37e07551472dd32a45fa58ff7586b51ff1fa1ef0c54d37e15e4",
    "engine/tests/consequences.rs": "2f2cceee9242f05bb63b476c63afbe400a6f3813a3c5002653dfa55dcd8b8ed9"
  },
  "id": "consequence-forks",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Declared file and context dependencies share the observed start or completion frame. A sparse Rust fork can preserve a file consumer while reopening a review that used the producer context.",
  "title": "Trace changes through local invocations and transfer matching bytes"
}
```
