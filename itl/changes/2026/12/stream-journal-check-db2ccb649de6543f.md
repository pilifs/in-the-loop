# Check a journal one group at a time

Verify the captured head, accepted payloads and packs without retaining the full history. A synthetic 300,000-event packed copy passed within 128 MiB, with matching outcomes on intact and damaged copies.

- [tests.rs](../../../../engine/local/src/lookup/tests.rs)
- [verify.rs](../../../../engine/local/src/upkeep/verify.rs)
- [sha-7-results.md](../../../../llm-dlc/loops/sha-7-results.md)

```json
{
  "evidence": {
    "engine/local/src/lookup/tests.rs": "ab5a7cf2646b9495e0982b25868fe20c53afd10cd498643b437ec7c8fc4b095c",
    "engine/local/src/upkeep/verify.rs": "c151a3eb33bd4bed420e2f216a022f5c8bc6c76a218df7700c5b5f0f1fa39f62",
    "llm-dlc/loops/sha-7-results.md": "a43feb1800cdf657fbaa2f7b63f3a9748866d6034877a58d22f87052fc307fc9"
  },
  "id": "stream-journal-check",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Verify the captured head, accepted payloads and packs without retaining the full history. A synthetic 300,000-event packed copy passed within 128 MiB, with matching outcomes on intact and damaged copies.",
  "title": "Check a journal one group at a time"
}
```
