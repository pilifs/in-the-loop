# Write the itl inference export from typed rows, without a tree of JSON values

itl inference --json, which the catalog reads for every question about the local journal, serialises each step straight to its writer from a structure whose fields are declared in the sorted order the tree printed. Same bytes on 111 runs over generated journals, 656 commands on each of two recorded journals and 600 on the demo. 19 to 25% less time at 2,000 to 32,000 steps (268 to 210 ms at 8,000) and half the peak memory (473 to 235 MB at 32,000). One unit test pins the key order.

- [inference.rs](../../../../engine/cli/src/inference.rs)
- [events-review-refactor-results.md](../../../../llm-dlc/loops/events-review-refactor-results.md)

```json
{
  "evidence": {
    "engine/cli/src/inference.rs": "c26656ed7978b3aee2ca7438126f0f26acc2bf4eda50d7ae3991f49922b494bc",
    "llm-dlc/loops/events-review-refactor-results.md": "c853a04b65bf29266c2ca2f142421bcac947fe05ebce45d51b287ffdaf66c9da"
  },
  "id": "inference-export-typed-rows",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "itl inference --json, which the catalog reads for every question about the local journal, serialises each step straight to its writer from a structure whose fields are declared in the sorted order the tree printed. Same bytes on 111 runs over generated journals, 656 commands on each of two recorded journals and 600 on the demo. 19 to 25% less time at 2,000 to 32,000 steps (268 to 210 ms at 8,000) and half the peak memory (473 to 235 MB at 32,000). One unit test pins the key order.",
  "title": "Write the itl inference export from typed rows, without a tree of JSON values"
}
```
