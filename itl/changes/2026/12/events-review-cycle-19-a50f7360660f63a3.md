# Review of events-run cycle 19: the stdout relay passes every byte and stops at the client's exit

Events-run cycle 19 (e01fc5d70458, f7124870873f): itl run --tools relays a client's stdout and records the turn in the group of the process outcome. E50, low, reproduced: once the client has exited the relay forwards only queued bytes, so a descendant holding stdout loses its next write and a whole turn is recorded as unavailable. Bytes pass intact at eight sizes; signals, a leaving reader and the limits behave as documented. Merged with this run's line the engine passes 268 tests and the events commands take 30 to 49% less on 64,064 events.

- [events-review-refactor-results.md](../../../../llm-dlc/loops/events-review-refactor-results.md)

```json
{
  "evidence": {
    "llm-dlc/loops/events-review-refactor-results.md": "b72620fafdb643a8f71e879defb48e7e2d5e2b47fe5ca717928ea168f826ddaf"
  },
  "id": "events-review-cycle-19",
  "kind": "finding",
  "schema": "itl-change/v1",
  "scope": "Events-run cycle 19 (e01fc5d70458, f7124870873f): itl run --tools relays a client's stdout and records the turn in the group of the process outcome. E50, low, reproduced: once the client has exited the relay forwards only queued bytes, so a descendant holding stdout loses its next write and a whole turn is recorded as unavailable. Bytes pass intact at eight sizes; signals, a leaving reader and the limits behave as documented. Merged with this run's line the engine passes 268 tests and the events commands take 30 to 49% less on 64,064 events.",
  "title": "Review of events-run cycle 19: the stdout relay passes every byte and stops at the client's exit"
}
```
