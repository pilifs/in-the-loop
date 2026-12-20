# Review of the events run's cycle 10: a resumed projection verifies the journal for every page

Cycle 10 of the events run, six commits to 22294cc4030d, reviewed by revision. E34 (medium, reproduced on a build of that tree): events changes verifies the whole journal for each page of 32 groups, so at 4,000 one-event groups a report with --at HEAD takes 2.5 s where the same report at the head takes 0.12 s. E35 (low, reproduced): writer progress re-hashes every recorded scan on every read. E36 is low. The writer's command file gained a flag in its history branch only; no file of the live queue, an external service or the publication settings changed.

- [events-review-refactor-results.md](../../../../llm-dlc/loops/events-review-refactor-results.md)

```json
{
  "evidence": {
    "llm-dlc/loops/events-review-refactor-results.md": "c222dbbb5b4201c5103b04d829e7d185ad61af84362b40977b0c84be9f025c6f"
  },
  "id": "events-review-cycle-10",
  "kind": "finding",
  "schema": "itl-change/v1",
  "scope": "Cycle 10 of the events run, six commits to 22294cc4030d, reviewed by revision. E34 (medium, reproduced on a build of that tree): events changes verifies the whole journal for each page of 32 groups, so at 4,000 one-event groups a report with --at HEAD takes 2.5 s where the same report at the head takes 0.12 s. E35 (low, reproduced): writer progress re-hashes every recorded scan on every read. E36 is low. The writer's command file gained a flag in its history branch only; no file of the live queue, an external service or the publication settings changed.",
  "title": "Review of the events run's cycle 10: a resumed projection verifies the journal for every page"
}
```
