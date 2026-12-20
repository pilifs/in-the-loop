# Review of the events run's cycle 32: E58 and E59 fixed; E60 (timeout kills an append) and E61 (writers refuse readers) found

Cycle 32 of the events run (e25857a16fdb, 9f76b8d7e165, 3b081fc0a62c) read and checked on an export and a release build. E58 fixed: no traceback in 30,762 damaged-row runs (66 before). E59 fixed: appends behind reader loops all made. E60 (low): the observers' 5 s limit kills a slow append; 7 of 70 kills left an unfinished append every reader refuses until the next append. E61 (low): two programs appending back to back refuse every reader (0 of 30, 0 of 12), where cycles 28 and 30 made all.

- [events-review-refactor-results.md](../../../../llm-dlc/loops/events-review-refactor-results.md)

```json
{
  "evidence": {
    "llm-dlc/loops/events-review-refactor-results.md": "0a0fa374c9835172485ffa1148e40acde369bd8293070cf842aa619751e0a0b4"
  },
  "id": "events-review-cycle-32",
  "kind": "finding",
  "schema": "itl-change/v1",
  "scope": "Cycle 32 of the events run (e25857a16fdb, 9f76b8d7e165, 3b081fc0a62c) read and checked on an export and a release build. E58 fixed: no traceback in 30,762 damaged-row runs (66 before). E59 fixed: appends behind reader loops all made. E60 (low): the observers' 5 s limit kills a slow append; 7 of 70 kills left an unfinished append every reader refuses until the next append. E61 (low): two programs appending back to back refuse every reader (0 of 30, 0 of 12), where cycles 28 and 30 made all.",
  "title": "Review of the events run's cycle 32: E58 and E59 fixed; E60 (timeout kills an append) and E61 (writers refuse readers) found"
}
```
