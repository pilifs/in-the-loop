# Review of the events run's cycle 12: an imported Codex turn is whole, final and paid for by every later command

Cycle 12 of the events run, two commits to 2b4859732ddf, reviewed by revision. E39 (low, reproduced on a build of that tree): itl events import-codex records a turn as one group, so 2,048 tool calls or 32 MiB record nothing and a stream cut short cannot be replaced by the whole one; each imported call is two events, and after 64 turns of 500 calls itl run takes 0.72 s where it took 0.08 and itl show 0.51 s (E1, E8). Read and found correct: events lookup and Events.reaction. No file of the writer, the queue or an external service changed.

- [events-review-refactor-results.md](../../../../llm-dlc/loops/events-review-refactor-results.md)

```json
{
  "evidence": {
    "llm-dlc/loops/events-review-refactor-results.md": "7ab0e5af607be7a4796f457b3dfa4842c25a0250f66a4ac3d015b6f7b0c20634"
  },
  "id": "events-review-cycle-12",
  "kind": "finding",
  "schema": "itl-change/v1",
  "scope": "Cycle 12 of the events run, two commits to 2b4859732ddf, reviewed by revision. E39 (low, reproduced on a build of that tree): itl events import-codex records a turn as one group, so 2,048 tool calls or 32 MiB record nothing and a stream cut short cannot be replaced by the whole one; each imported call is two events, and after 64 turns of 500 calls itl run takes 0.72 s where it took 0.08 and itl show 0.51 s (E1, E8). Read and found correct: events lookup and Events.reaction. No file of the writer, the queue or an external service changed.",
  "title": "Review of the events run's cycle 12: an imported Codex turn is whole, final and paid for by every later command"
}
```
