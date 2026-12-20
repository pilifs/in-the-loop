# Review the events run's cycle 5

Three more findings on the three commits d336c911571d to d10c53a2b6c8. One is medium and reproduced on a build of that tree: every reader takes the journal's exclusive lock for a whole verification, so forty readers started together on 20,444 events refuse 28 of themselves and one recording in six. One file of the operational writer, capture_store.py, gained a parameter that changes nothing it does.

- [events-review-refactor-results.md](../../../../llm-dlc/loops/events-review-refactor-results.md)

```json
{
  "evidence": {
    "llm-dlc/loops/events-review-refactor-results.md": "f2e1b5dbd1beb2c6923b0410c5e2786f7e8789dbec8649b7d2c316b53b61e86a"
  },
  "id": "events-review-cycle-5",
  "kind": "finding",
  "schema": "itl-change/v1",
  "scope": "Three more findings on the three commits d336c911571d to d10c53a2b6c8. One is medium and reproduced on a build of that tree: every reader takes the journal's exclusive lock for a whole verification, so forty readers started together on 20,444 events refuse 28 of themselves and one recording in six. One file of the operational writer, capture_store.py, gained a parameter that changes nothing it does.",
  "title": "Review the events run's cycle 5"
}
```
