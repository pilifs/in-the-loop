# Let a question leave the rows that it had to make

If one version of itl writes to a shared journal and another only reads it, the first question of the second saves the new entries once and leaves its rows. It saved them twice before. The next question writes nothing.

- [work.rs](../../../../engine/local/src/work.rs)
- [tests.rs](../../../../engine/local/src/work/tests.rs)
- [Previous change](../../2026/12/shared-work-questions-leave-rows-07c5bdcf56202fe2.md)

```json
{
  "evidence": {
    "engine/local/src/work.rs": "7e6ec92a2a324841c5c025b8abb531f643cff86e83bbbd15da62982f121d4102",
    "engine/local/src/work/tests.rs": "d2ab7a64da0adec9889a766af823eb50d5becaeb73bb367e3c3a2cd64c178425"
  },
  "id": "shared-work-questions-leave-rows",
  "kind": "correction",
  "previous": "itl/changes/2026/12/shared-work-questions-leave-rows-07c5bdcf56202fe2.md",
  "schema": "itl-change/v1",
  "scope": "If one version of itl writes to a shared journal and another only reads it, the first question of the second saves the new entries once and leaves its rows. It saved them twice before. The next question writes nothing.",
  "title": "Let a question leave the rows that it had to make"
}
```
