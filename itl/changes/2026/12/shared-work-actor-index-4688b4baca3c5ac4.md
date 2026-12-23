# Renew a claim in the request that took it

A renewal without event IDs sees claims made earlier in the same request. A failed check gives names as they were written, and long choice lists are compared quickly. There is no format 3 and no grouping by actor. Each version of itl keeps rows of its own instead, so rows without an actor index are never used.

- [work.rs](../../../../engine/local/src/work.rs)
- [tests.rs](../../../../engine/local/src/work/tests.rs)
- [facts.rs](../../../../engine/work/src/facts.rs)
- [rules.rs](../../../../engine/work/src/rules.rs)
- [rules.rs](../../../../engine/work/tests/rules.rs)
- [Previous change](../../2026/12/shared-work-actor-index-bafc703a831b3fbf.md)

```json
{
  "evidence": {
    "engine/local/src/work.rs": "7e6ec92a2a324841c5c025b8abb531f643cff86e83bbbd15da62982f121d4102",
    "engine/local/src/work/tests.rs": "d2ab7a64da0adec9889a766af823eb50d5becaeb73bb367e3c3a2cd64c178425",
    "engine/work/src/facts.rs": "eec8b74def6f1d0510291ae79eb33facaa8e8c91ae377105a8e631f625f506c6",
    "engine/work/src/rules.rs": "bc39bd5bd898d1b3df09e465e2531d99b9c1d8684b0f20e31c0e7dac6724e316",
    "engine/work/tests/rules.rs": "4f9b8b87e010b18ca1c898c16ec8f3a34b2b8af0aaf6e7ccb332968bc6d67012"
  },
  "id": "shared-work-actor-index",
  "kind": "correction",
  "previous": "itl/changes/2026/12/shared-work-actor-index-bafc703a831b3fbf.md",
  "schema": "itl-change/v1",
  "scope": "A renewal without event IDs sees claims made earlier in the same request. A failed check gives names as they were written, and long choice lists are compared quickly. There is no format 3 and no grouping by actor. Each version of itl keeps rows of its own instead, so rows without an actor index are never used.",
  "title": "Renew a claim in the request that took it"
}
```
