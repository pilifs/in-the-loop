# Compare coordinated edits across independent event histories

The Rust index replays each touched slot once. Journal comparison audits the complete suffix from the first change, including snapshot-backed histories.

- [edits.rs](../../../../engine/examples/edits.rs)
- [indexed.rs](../../../../engine/src/indexed.rs)
- [comparison.rs](../../../../engine/src/journal/comparison.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "engine/examples/edits.rs": "469857a1b24081eef390f6bf62712b6eb41835f743ae97023a3ae425c8b91e37",
    "engine/src/indexed.rs": "059d953841deb9f0b911e612770bf45c1e4b8f15550e0db7e58f8ce9dc33266c",
    "engine/src/journal/comparison.rs": "eed291a76300fb121af88b525cde37127d31c2c94cb7f14fa568397f16ed806c",
    "lib/tests/event_engine.rs": "e269081a7c4b8e906b334f598b1c2dfb92cbf1d442b5785fff6d34782c2368cf"
  },
  "id": "coordinated-replay",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The Rust index replays each touched slot once. Journal comparison audits the complete suffix from the first change, including snapshot-backed histories.",
  "title": "Compare coordinated edits across independent event histories"
}
```
