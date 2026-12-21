# Exercise overlapping rechecks and truncation after journal capture

Interleave positional reads across buffers and recheck the same selected revision from two threads. Reject changes to the captured suffix after that revision and truncation that removes an already captured stray byte.

- [lib.rs](../../../../engine/local/src/lib.rs)

```json
{
  "evidence": {
    "engine/local/src/lib.rs": "7139d1b125ba402d49053a49692d665a40da5eb40e0741fa5c871dae6bf264c3"
  },
  "id": "captured-prefix-rechecks",
  "kind": "regression",
  "schema": "itl-change/v1",
  "scope": "Interleave positional reads across buffers and recheck the same selected revision from two threads. Reject changes to the captured suffix after that revision and truncation that removes an already captured stray byte.",
  "title": "Exercise overlapping rechecks and truncation after journal capture"
}
```
