# The commit index test asks jj six times, not twice a session

llm-dlc/tools/test_performance.py: test_the_span_covers_what_jj_counts_as_made compares the sync's commit index with jj for every session of the checkout. It started jj 2,598 times for 1,299 sessions (250 s of the file's 298). It now asks once for all trailers and once for each 300 spans; the sets compared are the same for every session. The file takes 48 s. No product file changed.

- [events-review-refactor-results.md](../../../../llm-dlc/loops/events-review-refactor-results.md)
- [test_performance.py](../../../../llm-dlc/tools/test_performance.py)

```json
{
  "evidence": {
    "llm-dlc/loops/events-review-refactor-results.md": "b33864c0ab2526d2b6d8cb8793d144cd7ffc7c660afa2e047da8c0efa5812288",
    "llm-dlc/tools/test_performance.py": "59f10d2bb57967121221f6f291d93bcdd4387e9ab4c4ddb0f4817a55c98da335"
  },
  "id": "span-test-asks-jj-once",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "llm-dlc/tools/test_performance.py: test_the_span_covers_what_jj_counts_as_made compares the sync's commit index with jj for every session of the checkout. It started jj 2,598 times for 1,299 sessions (250 s of the file's 298). It now asks once for all trailers and once for each 300 spans; the sets compared are the same for every session. The file takes 48 s. No product file changed.",
  "title": "The commit index test asks jj six times, not twice a session"
}
```
