# Stage one atomic journal batch until the store confirms it

A remote store can accept the same Rust journal frames as local commit. Requests, decisions and snapshots advance only on an exact acknowledgement or matching fenced suffix. Independent simulations compared 201,271 events with synchronous execution.

- [ARCHITECTURE.md](../../../../ARCHITECTURE.md)
- [README.md](../../../../engine/README.md)
- [journal.rs](../../../../engine/src/journal.rs)
- [conditional.rs](../../../../engine/src/journal/conditional.rs)
- [pending.rs](../../../../engine/src/journal/pending.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)
- [getintheloop-north-star-2-results.md](../../../../llm-dlc/loops/getintheloop-north-star-2-results.md)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "ARCHITECTURE.md": "7eafaf274281841d10aa49374e91c18e42e6d03b4038e98fe938cf7b504d25bb",
    "engine/README.md": "32809dd7b54463a4b1e527cecf5d73f034bea81b6a589d197311ebab19367821",
    "engine/src/journal.rs": "ddb4b511811f0deef6262e6025eda2ed69e688cee998a22400b829b64e1fcddd",
    "engine/src/journal/conditional.rs": "b8f99f51b3cb4d5b4e9d65a088e8c9ed6a7d5fede04c31541a85153a65cf773f",
    "engine/src/journal/pending.rs": "8e417184d0ae1b1da639ff663fec23b47b32c9b8411fd48af7c5502ee686c39b",
    "lib/tests/event_engine.rs": "ce35fa44a23e471a91da5545364a00087d0298d26648639e3416a5c904c962f3",
    "llm-dlc/loops/getintheloop-north-star-2-results.md": "944852b9a4177e8468b0957c26aaf26450776629fb6f47ec73e83ac5ad9fe441"
  },
  "id": "engine-conditional-journal",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "A remote store can accept the same Rust journal frames as local commit. Requests, decisions and snapshots advance only on an exact acknowledgement or matching fenced suffix. Independent simulations compared 201,271 events with synchronous execution.",
  "title": "Stage one atomic journal batch until the store confirms it"
}
```
