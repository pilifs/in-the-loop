# Resume late edits from retained states on each affected slot

Allow a replay index to retain selected intermediate states across repeated forks. The prompt adapter bounds copies of growing contexts. The late lease experiment checks the complete changed suffix against ordinary execution.

- [README.md](../../../../engine/README.md)
- [edits.rs](../../../../engine/examples/edits.rs)
- [indexed.rs](../../../../engine/src/indexed.rs)
- [forks.rs](../../../../engine/src/turns/forks.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)
- [getintheloop-north-star-2-results.md](../../../../llm-dlc/loops/getintheloop-north-star-2-results.md)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "engine/README.md": "dfb826cbc7d5e2b62f776a7b09fb672cb5fa4447ad79318df50c5f8349d7a824",
    "engine/examples/edits.rs": "c5ad024ce1f9c557018ce8606c4224bfb09b62d4146f5afc2d83a6d0dcc82e9e",
    "engine/src/indexed.rs": "7282775563a705cfe9d44ef87e1f23490d4778486147031e04996e9e71893571",
    "engine/src/turns/forks.rs": "e847c03f6c769d5cbd4d26b093e04f89d5dcaa6f6fcde88dfb79a40f7d52e610",
    "lib/tests/event_engine.rs": "650db92045a58bf3d40c55fb256eb5111a8b657586220f2505cb16ef66e2e5af",
    "llm-dlc/loops/getintheloop-north-star-2-results.md": "553f0fb7a6dd86de2a804ce927d399cfb055b123b7c03f86f76648922650aca0"
  },
  "id": "indexed-replay-checkpoints",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Allow a replay index to retain selected intermediate states across repeated forks. The prompt adapter bounds copies of growing contexts. The late lease experiment checks the complete changed suffix against ordinary execution.",
  "title": "Resume late edits from retained states on each affected slot"
}
```
