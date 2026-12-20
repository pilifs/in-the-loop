# Read a journal at two heads in one replay

TrialWindow::read (engine/standard/src/workflow.rs) projected the history twice from its first group. The projection's carried state is now a value, Replay, that is advanced to the earlier head, copied, and advanced to the later. 1,318 of 1,319 compared commands print the same bytes (the other is pick --json's random ID); impact --since exports take 16 to 17% less time and 26 to 29% less memory when the earlier head is recent. An existing test now covers every pair of heads; five deliberate mistakes each fail a test.

- [workflow.rs](../../../../engine/standard/src/workflow.rs)
- [observations.rs](../../../../engine/standard/tests/observations.rs)
- [events-review-refactor-results.md](../../../../llm-dlc/loops/events-review-refactor-results.md)

```json
{
  "evidence": {
    "engine/standard/src/workflow.rs": "f5da3ce87be36b7321cd5bdecc0d72252b86d9a5fae0536ee315b1db48eb11c3",
    "engine/standard/tests/observations.rs": "619732fe993b172f92dabc08f34d241c6263f191357a0761f0b55bb133f0fa1b",
    "llm-dlc/loops/events-review-refactor-results.md": "c27f0a8ca7d6260099e74e8f9b2a6b7384f5bd042c4a17ef91eef32af8635c60"
  },
  "id": "trial-one-replay",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "TrialWindow::read (engine/standard/src/workflow.rs) projected the history twice from its first group. The projection's carried state is now a value, Replay, that is advanced to the earlier head, copied, and advanced to the later. 1,318 of 1,319 compared commands print the same bytes (the other is pick --json's random ID); impact --since exports take 16 to 17% less time and 26 to 29% less memory when the earlier head is recent. An existing test now covers every pair of heads; five deliberate mistakes each fail a test.",
  "title": "Read a journal at two heads in one replay"
}
```
