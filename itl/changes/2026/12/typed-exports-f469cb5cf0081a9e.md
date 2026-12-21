# Stream typed inference and workflow exports in canonical order

Serialize export rows directly instead of allocating full intermediate JSON trees. Preserve the saved workflow, trial and fresh request encodings, including absent values and field order.

- [impact.rs](../../../../engine/cli/src/impact.rs)
- [export.rs](../../../../engine/cli/src/impact/export.rs)
- [inference.rs](../../../../engine/cli/src/inference.rs)

```json
{
  "evidence": {
    "engine/cli/src/impact.rs": "4c68e30e7b0fca69728af07e77d9b52347b10b613c5afebbbdf623a523fb21cb",
    "engine/cli/src/impact/export.rs": "46a9d58a1b5348831378713a849e7f9f75b924338a22e2f341767eed4aefbf9e",
    "engine/cli/src/inference.rs": "180da5fc59a746c5c012add5c291a9b429df64d22aaa4a440aec969a433a1bf4"
  },
  "id": "typed-exports",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Serialize export rows directly instead of allocating full intermediate JSON trees. Preserve the saved workflow, trial and fresh request encodings, including absent values and field order.",
  "title": "Stream typed inference and workflow exports in canonical order"
}
```
