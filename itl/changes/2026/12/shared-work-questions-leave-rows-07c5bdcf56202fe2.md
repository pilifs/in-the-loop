# Let a question leave the rows that it had to make

If one version of itl writes to a shared journal and another only reads it, each question of the second made the same rows again. Since the last changes it would also have written up to 512 KiB of entries again each time. The first question leaves its rows now, unless somebody is using the journal at that moment, and the next one writes nothing.

- [work.rs](../../../../engine/local/src/work.rs)
- [tests.rs](../../../../engine/local/src/work/tests.rs)

```json
{
  "evidence": {
    "engine/local/src/work.rs": "2517032727f3f3869e198c7e516bdd4d05a33fdb47c151d9c53f3dded23e8e74",
    "engine/local/src/work/tests.rs": "c083175d4b14d4962ec3037352745b924f96c501e8c38c3cce2422b8e6cd84ae"
  },
  "id": "shared-work-questions-leave-rows",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "If one version of itl writes to a shared journal and another only reads it, each question of the second made the same rows again. Since the last changes it would also have written up to 512 KiB of entries again each time. The first question leaves its rows now, unless somebody is using the journal at that moment, and the next one writes nothing.",
  "title": "Let a question leave the rows that it had to make"
}
```
