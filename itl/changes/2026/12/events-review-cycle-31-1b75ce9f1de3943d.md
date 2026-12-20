# Review of the events run's cycle 31: E57 fixed, itl why --changed checked by hand, no new finding

Cycle 31 of the events run (12a96fe70c86, 640f6385e288) read and checked on an export and a release build. A client turn that has its result is no longer changed by a later binding or a second result, and import-capture reads past a stray row (E57 fixed); under cycle 30 a second result took the turn over and a capture was linked to it. itl why REV --changed writes nothing, refuses beyond 4,096 files or 32 MiB, and compares 4,000 files in 0.3 to 0.6 s. Two remarks: one budget for all merge parents; a group lists every path.

- [events-review-refactor-results.md](../../../../llm-dlc/loops/events-review-refactor-results.md)

```json
{
  "evidence": {
    "llm-dlc/loops/events-review-refactor-results.md": "c786374d844b5e7d98f26ccd157c405a16e0d4314e30269a42c2a1430cebed17"
  },
  "id": "events-review-cycle-31",
  "kind": "finding",
  "schema": "itl-change/v1",
  "scope": "Cycle 31 of the events run (12a96fe70c86, 640f6385e288) read and checked on an export and a release build. A client turn that has its result is no longer changed by a later binding or a second result, and import-capture reads past a stray row (E57 fixed); under cycle 30 a second result took the turn over and a capture was linked to it. itl why REV --changed writes nothing, refuses beyond 4,096 files or 32 MiB, and compares 4,000 files in 0.3 to 0.6 s. Two remarks: one budget for all merge parents; a group lists every path.",
  "title": "Review of the events run's cycle 31: E57 fixed, itl why --changed checked by hand, no new finding"
}
```
