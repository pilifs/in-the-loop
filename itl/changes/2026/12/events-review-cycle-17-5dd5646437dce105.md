# Review of events-run cycle 17: a follow-up handler costs two journal appends for each parent

Events-run cycle 17 (f3c6aea50a4c, fbc436ec6067): reaction history and chained handlers. E46, medium, reproduced: a follow-up's request is appended alone after its parent completes, so a batch of 64 events is 66 appends with one handler, 194 with one follow-up and 322 with a chain of two (8, 24 and 41 s behind 20,000 events). E47, low, reproduced: itl show points from three of a session's reactions to an unbounded worktree-wide listing. Follow-ups stay opt-in; no hook added.

- [events-review-refactor-results.md](../../../../llm-dlc/loops/events-review-refactor-results.md)

```json
{
  "evidence": {
    "llm-dlc/loops/events-review-refactor-results.md": "354fb37d17b4f37efe3f171d14847d4634250afaa8ac9eecced827774fd4a83d"
  },
  "id": "events-review-cycle-17",
  "kind": "finding",
  "schema": "itl-change/v1",
  "scope": "Events-run cycle 17 (f3c6aea50a4c, fbc436ec6067): reaction history and chained handlers. E46, medium, reproduced: a follow-up's request is appended alone after its parent completes, so a batch of 64 events is 66 appends with one handler, 194 with one follow-up and 322 with a chain of two (8, 24 and 41 s behind 20,000 events). E47, low, reproduced: itl show points from three of a session's reactions to an unbounded worktree-wide listing. Follow-ups stay opt-in; no hook added.",
  "title": "Review of events-run cycle 17: a follow-up handler costs two journal appends for each parent"
}
```
