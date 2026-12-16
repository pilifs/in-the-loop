# Reuse measured progress across earlier thresholds

The Rust engine checks live and preview observations together and retains the interval of thresholds making the same requests. A changed stop or an open decision blocks later stages on that sequence. The budget sweep exposes changed stages in order.

- [README.md](../../../../engine/README.md)
- [sweep.rs](../../../../engine/src/budget/sweep.rs)
- [timeout.rs](../../../../engine/src/timeout.rs)
- [comparison.rs](../../../../engine/src/timeout/comparison.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "engine/README.md": "bc2a3cab95f6cd7a7152ab4ea1a896dc2f782738c914d54e9b72daa78704d27d",
    "engine/src/budget/sweep.rs": "e9f2ebc6049d6e7a4440ea951c3320632658359a170f072a5b24e83efe238073",
    "engine/src/timeout.rs": "f5d857bf1eab17a56196e31bd2e6dcd22584f038684c1ad7996d41fc3c6e605b",
    "engine/src/timeout/comparison.rs": "f33fb303a347b9c6d6c70958d2ec9d107fdd9df8864c9894f42bd246a8bc04d6",
    "lib/tests/event_engine.rs": "da7ef9fa891ef604c8121fd87bdf824f3ef9fb5fc14e6a7eb6a11b868ee0bb07"
  },
  "id": "stall-sample-intervals",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The Rust engine checks live and preview observations together and retains the interval of thresholds making the same requests. A changed stop or an open decision blocks later stages on that sequence. The budget sweep exposes changed stages in order.",
  "title": "Reuse measured progress across earlier thresholds"
}
```
