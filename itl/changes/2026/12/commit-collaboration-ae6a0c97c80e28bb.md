# Explain review coverage and follow-up work in itl why

The optional collaboration view checks pair reports against exact Git ranges. It separates earlier lines, later corrections, recorded preparations and advice decisions. An incoming review cannot cover a merge resolution on its own.

- [ranges.rs](../../../../engine/adapters/src/git/ranges.rs)
- [collaboration.rs](../../../../engine/cli/src/provenance/collaboration.rs)
- [advice.rs](../../../../engine/cli/src/provenance/collaboration/advice.rs)
- [timeline.rs](../../../../engine/cli/src/provenance/collaboration/timeline.rs)
- [agents.rs](../../../../engine/cli/tests/agents.rs)

```json
{
  "evidence": {
    "engine/adapters/src/git/ranges.rs": "83f3e104314f53ab5650e76f4fe09178204290287a53595772cfd88329022088",
    "engine/cli/src/provenance/collaboration.rs": "2f8671e532bf29241c23aa59de2a12d75f0c80f3c5034bbc25d4d3858db7d1ee",
    "engine/cli/src/provenance/collaboration/advice.rs": "9806c3b60fbb88c53f5d98a22ced523abe271d211a162387a0f87082a4458e2d",
    "engine/cli/src/provenance/collaboration/timeline.rs": "7b611c83ab1290c1fb2c01b41599a433293a7ddf350515685fe182e5b8bb1fcd",
    "engine/cli/tests/agents.rs": "d7160a76efbe9d8b474494193ae207cbe94e09ff487eccdfbc9e75bdaab5d5dc"
  },
  "id": "commit-collaboration",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The optional collaboration view checks pair reports against exact Git ranges. It separates earlier lines, later corrections, recorded preparations and advice decisions. An incoming review cannot cover a merge resolution on its own.",
  "title": "Explain review coverage and follow-up work in itl why"
}
```
