# Write itl impact, pick and demo through one buffered writer that ends quietly on a closed pipe

itl impact, itl pick and itl demo no longer end in a panic and exit 101 when their reader leaves (as with | head): their 129 print sites in eleven files now write to one buffered writer shared with itl inference, and a closed pipe ends them with exit 0 after whatever they save is saved. impact takes 4 to 8% less on journals of 8,000 and 32,000 steps. Output is byte-identical to the binary before on 74, 600 and twice 656 commands, apart from freshly made random IDs; one test extended, 50 ms.

- [impact.rs](../../../../engine/cli/src/impact.rs)
- [protect.rs](../../../../engine/cli/src/impact/protect.rs)
- [request.rs](../../../../engine/cli/src/impact/request.rs)
- [inference.rs](../../../../engine/cli/src/inference.rs)
- [pick.rs](../../../../engine/cli/src/pick.rs)
- [queries.rs](../../../../engine/cli/tests/queries.rs)
- [events-review-refactor-results.md](../../../../llm-dlc/loops/events-review-refactor-results.md)

```json
{
  "evidence": {
    "engine/cli/src/impact.rs": "017f5670a33629bc992fcbc53f615b186d80a316ddd33d1ed2f6ef16e1a370e4",
    "engine/cli/src/impact/protect.rs": "0f136c757c7d516c2573564919037ec2f3bf036c156ff11c504c2fe1422df33a",
    "engine/cli/src/impact/request.rs": "884d3b77a21bf7e8ff2a4c84f8dd38fe18d9b905ed9d350fcd2a61391925787e",
    "engine/cli/src/inference.rs": "a4278fdd0af8cc60f49d548687fda942ff4b47c46f37a6e795aff8495e21dc8d",
    "engine/cli/src/pick.rs": "ec27dac17d4115b343ffb0803cdc89218f75d1e3c72d6feff1a0be91c4e13684",
    "engine/cli/tests/queries.rs": "876c2bf4793520be052b52e20b99e6db8ba006bb3267a9d7e58064490ce3ac50",
    "llm-dlc/loops/events-review-refactor-results.md": "e342b125f23ef23754491575082523aefe3e11548a580dd93b70e79122fd1d5a"
  },
  "id": "impact-one-writer",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "itl impact, itl pick and itl demo no longer end in a panic and exit 101 when their reader leaves (as with | head): their 129 print sites in eleven files now write to one buffered writer shared with itl inference, and a closed pipe ends them with exit 0 after whatever they save is saved. impact takes 4 to 8% less on journals of 8,000 and 32,000 steps. Output is byte-identical to the binary before on 74, 600 and twice 656 commands, apart from freshly made random IDs; one test extended, 50 ms.",
  "title": "Write itl impact, pick and demo through one buffered writer that ends quietly on a closed pipe"
}
```
