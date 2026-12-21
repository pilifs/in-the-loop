# Replay alternative sample requests at their original poll positions

Verify the common clock through the live stop. Seek to each subsequent request without scanning idle polls, reuse only matching observations and stop dependent stages at the first missing sample.

- [budgets.rs](../../../../engine/bridge/src/budgets.rs)
- [lib.rs](../../../../engine/bridge/src/lib.rs)
- [timeout.rs](../../../../engine/examples/timeout.rs)
- [timeout.rs](../../../../engine/src/timeout.rs)
- [comparison.rs](../../../../engine/src/timeout/comparison.rs)
- [history.rs](../../../../engine/src/timeout/history.rs)
- [timeline.rs](../../../../engine/src/timeout/timeline.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "engine/bridge/src/budgets.rs": "60e8d383164738f3c900039416b204e50b7ed6615ae055dc7dee23c24d910d76",
    "engine/bridge/src/lib.rs": "5210a800ff697c64d685df0fbd9a724511cd71285ba9e7b3ab5ae7db67b267cc",
    "engine/examples/timeout.rs": "2f128106b11890e3898d32a8f34cdf30fcb51a9ee820c854d4ec12f1f612e34f",
    "engine/src/timeout.rs": "cf6e6ba522f04d435f19c325668a875325eca9556c5976853482e0110d56f05f",
    "engine/src/timeout/comparison.rs": "888503eaf7fa342fd68cad1617f4bfc979a9e3982fa7781bc74c08ddd5275d7c",
    "engine/src/timeout/history.rs": "5657ddadcb50f43b84847fe0f9e00b3f2e82dafa3a6e5b406700e2ebf2fc46b0",
    "engine/src/timeout/timeline.rs": "58fc02353e89c1dc0593c92dd8dfb6695e5155d628b489c51dbec3a44e9462a3",
    "lib/tests/event_engine.rs": "aec9b6a9f731ef33c215655582b369612dbaeaf25b1ba93d0fbdd2ccbd59aaa1"
  },
  "id": "replay-poll-timeline",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Verify the common clock through the live stop. Seek to each subsequent request without scanning idle polls, reuse only matching observations and stop dependent stages at the first missing sample.",
  "title": "Replay alternative sample requests at their original poll positions"
}
```
