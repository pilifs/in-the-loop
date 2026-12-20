# Review of events-run cycle 14: three factory views stop at one unexpected row; the lines merge

Events-run cycle 14 (a93bee969987, 7140d130bfa6). E42, low, reproduced: turns, legs and jobs now share one join, so one row either projection does not expect stops all three with a message naming neither row nor stream. Read and found correct: the queue's ten lines stay opt-in, reuse names its requester, a view at a revision costs one verification (137 ms at the first group of 64,064 events). Its second commit and this run's reader refactor edit three engine files in the same minute: they merge without a source conflict and the merged engine passes its 260 tests.

- [events-review-refactor-results.md](../../../../llm-dlc/loops/events-review-refactor-results.md)

```json
{
  "evidence": {
    "llm-dlc/loops/events-review-refactor-results.md": "fd9b8a8084aa1391d0577539f52674930f91614bdade58c4b4444af044737d07"
  },
  "id": "events-review-cycle-14",
  "kind": "finding",
  "schema": "itl-change/v1",
  "scope": "Events-run cycle 14 (a93bee969987, 7140d130bfa6). E42, low, reproduced: turns, legs and jobs now share one join, so one row either projection does not expect stops all three with a message naming neither row nor stream. Read and found correct: the queue's ten lines stay opt-in, reuse names its requester, a view at a revision costs one verification (137 ms at the first group of 64,064 events). Its second commit and this run's reader refactor edit three engine files in the same minute: they merge without a source conflict and the merged engine passes its 260 tests.",
  "title": "Review of events-run cycle 14: three factory views stop at one unexpected row; the lines merge"
}
```
