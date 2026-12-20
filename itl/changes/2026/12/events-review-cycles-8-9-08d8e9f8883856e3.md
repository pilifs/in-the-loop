# Review of the events run's cycles 8 and 9: a live batch appends once for each reaction

Cycles 8 and 9 of the events run, eight commits to fd4091db165f, reviewed by revision. E31 (medium, reproduced on a build of that tree): emit_many records each reaction's outcome with a journal append of its own and commits requests up to 256 ahead, so 1,024 events with one subscription take 54 s in 1,029 processes, and a journal held for two seconds leaves requests whose handlers never started. E32 and E33 are low. E4 is taken and E5 half taken. No file of the operational writer, the live queue, an external service or the publication settings changed.

- [events-review-refactor-results.md](../../../../llm-dlc/loops/events-review-refactor-results.md)

```json
{
  "evidence": {
    "llm-dlc/loops/events-review-refactor-results.md": "8bef2eba8b3fb6c04bf7d581f3abe9fe02521831372fbf9eebebe06b3463ab4c"
  },
  "id": "events-review-cycles-8-9",
  "kind": "finding",
  "schema": "itl-change/v1",
  "scope": "Cycles 8 and 9 of the events run, eight commits to fd4091db165f, reviewed by revision. E31 (medium, reproduced on a build of that tree): emit_many records each reaction's outcome with a journal append of its own and commits requests up to 256 ahead, so 1,024 events with one subscription take 54 s in 1,029 processes, and a journal held for two seconds leaves requests whose handlers never started. E32 and E33 are low. E4 is taken and E5 half taken. No file of the operational writer, the live queue, an external service or the publication settings changed.",
  "title": "Review of the events run's cycles 8 and 9: a live batch appends once for each reaction"
}
```
