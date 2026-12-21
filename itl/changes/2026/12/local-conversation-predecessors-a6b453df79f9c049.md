# Record the previous turn and test a conversation split

Local workflows can distinguish conversation context from another use of the same result. Replaying a split retains independent dependencies and keeps completions separate from starts observed by earlier choices.

- [adoption.rs](../../../../engine/cli/tests/adoption.rs)
- [check_queries.py](../../../../engine/python/check_queries.py)
- [itl.py](../../../../engine/python/itl.py)
- [partition.rs](../../../../engine/src/dependencies/partition.rs)
- [workflow.rs](../../../../engine/standard/src/workflow.rs)

```json
{
  "brief": "getintheloop-causal-graph-north-star",
  "evidence": {
    "engine/cli/tests/adoption.rs": "d0def0bb1c25686025544905a1b0ca871f8b8f6c56120897ccb68c9c0f67da4e",
    "engine/python/check_queries.py": "269a44d85aa7ef3c1d6dbf1a95ce3a53b9a365ca630e8a0758edcd2577c98664",
    "engine/python/itl.py": "4db2f41dba83e47f4e9e0adcea32d00e731e538471fabe9ac662e5b58ffad67b",
    "engine/src/dependencies/partition.rs": "fa0449f1abc976d8d1ee19657e9566908cc6c9674185bd1b8e3566bd74a144d6",
    "engine/standard/src/workflow.rs": "330845840a3c959413c1dae1ea0fc5a9e133b24081784f2e0b03b4567024936d"
  },
  "id": "local-conversation-predecessors",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Local workflows can distinguish conversation context from another use of the same result. Replaying a split retains independent dependencies and keeps completions separate from starts observed by earlier choices.",
  "title": "Record the previous turn and test a conversation split"
}
```
