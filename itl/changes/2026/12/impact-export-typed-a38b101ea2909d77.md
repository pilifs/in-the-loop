# Write a saved workflow, trial or fresh attempt without building a tree of values

itl impact --export, which the Python client reads for every local workflow, and its --since forms now go to the writer a step at a time from types that declare their names in the order the tree printed them. Same bytes: one in-process test of all three forms against the tree, and 1,637 runs compared with the binary before. At 8,000 to 32,000 steps the command takes 16 to 29% less time and 16 to 34% less memory.

- [impact.rs](../../../../engine/cli/src/impact.rs)
- [export.rs](../../../../engine/cli/src/impact/export.rs)
- [events-review-refactor-results.md](../../../../llm-dlc/loops/events-review-refactor-results.md)

```json
{
  "evidence": {
    "engine/cli/src/impact.rs": "4c68e30e7b0fca69728af07e77d9b52347b10b613c5afebbbdf623a523fb21cb",
    "engine/cli/src/impact/export.rs": "46a9d58a1b5348831378713a849e7f9f75b924338a22e2f341767eed4aefbf9e",
    "llm-dlc/loops/events-review-refactor-results.md": "5832622d878cecb83c2c5823ffb681ad8dd17b12eba8f29b783820834a02b2b3"
  },
  "id": "impact-export-typed",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "itl impact --export, which the Python client reads for every local workflow, and its --since forms now go to the writer a step at a time from types that declare their names in the order the tree printed them. Same bytes: one in-process test of all three forms against the tree, and 1,637 runs compared with the binary before. At 8,000 to 32,000 steps the command takes 16 to 29% less time and 16 to 34% less memory.",
  "title": "Write a saved workflow, trial or fresh attempt without building a tree of values"
}
```
