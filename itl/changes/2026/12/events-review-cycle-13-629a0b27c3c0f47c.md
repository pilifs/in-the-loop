# Review of events-run cycle 13: a journal that cannot be written stops the loop's turn

Events-run cycle 13 (ba945700bd15, 863654a6af25). E40, medium, reproduced: with ITL_EVENT_LEGS set the loop starts each Codex turn through itl run --events, which launches nothing when it cannot record; with the journal's lock held 5 s the turn's command exits 2 after 2.01 s without running the client, and the loop then stops the run for a person. E41, low: the text of itl events keeps the decoded history for the listing (45 MB where it held 36 at 64,064 events). Both hooks are opt-in; the controller's own is isolated from failure, the loop's is not.

- [events-review-refactor-results.md](../../../../llm-dlc/loops/events-review-refactor-results.md)

```json
{
  "evidence": {
    "llm-dlc/loops/events-review-refactor-results.md": "70cf807d4bbad686482c6be3cade20287abbcae6dfbb02d0c2490e1628b6f9d4"
  },
  "id": "events-review-cycle-13",
  "kind": "finding",
  "schema": "itl-change/v1",
  "scope": "Events-run cycle 13 (ba945700bd15, 863654a6af25). E40, medium, reproduced: with ITL_EVENT_LEGS set the loop starts each Codex turn through itl run --events, which launches nothing when it cannot record; with the journal's lock held 5 s the turn's command exits 2 after 2.01 s without running the client, and the loop then stops the run for a person. E41, low: the text of itl events keeps the decoded history for the listing (45 MB where it held 36 at 64,064 events). Both hooks are opt-in; the controller's own is isolated from failure, the loop's is not.",
  "title": "Review of events-run cycle 13: a journal that cannot be written stops the loop's turn"
}
```
