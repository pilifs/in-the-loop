# Review of the events run's cycle 36: E34 fixed, a paged read is one process and one verification, no new finding

Cycle 36 of the events run (35c89c250bcd) read and checked on an export and a release build. A paged read of 4,000 groups takes 0.05 s in one process where it took 2.29 s in 125, with the same pages; 66 traversals give the same pages under the earlier client and binary, this client on the earlier binary, and this client and binary. A slow reader refuses no append, an early close leaves no process, and a missing file leaves whole pages before the refusal.

- [events-review-refactor-results.md](../../../../llm-dlc/loops/events-review-refactor-results.md)

```json
{
  "evidence": {
    "llm-dlc/loops/events-review-refactor-results.md": "03e0f0ecec33bcae952be4d54225f962b89a3113f69c6a9e3fd31fbfb6694bdc"
  },
  "id": "events-review-cycle-36",
  "kind": "finding",
  "schema": "itl-change/v1",
  "scope": "Cycle 36 of the events run (35c89c250bcd) read and checked on an export and a release build. A paged read of 4,000 groups takes 0.05 s in one process where it took 2.29 s in 125, with the same pages; 66 traversals give the same pages under the earlier client and binary, this client on the earlier binary, and this client and binary. A slow reader refuses no append, an early close leaves no process, and a missing file leaves whole pages before the refusal.",
  "title": "Review of the events run's cycle 36: E34 fixed, a paged read is one process and one verification, no new finding"
}
```
