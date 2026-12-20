# Review of the events run's cycle 38: E35 fixed, a part of E36 fixed, no new finding

Cycle 38 of the events run (f3e7c4b5f673, 0611a7073d17) read and checked on an export. The writer's progress reader checks each delivery page once a read: 82 ms where it took 412 over 32 scans of 12,000 deliveries. It gives the same answer as cycle 37's on 703 reads of 161 kept journals and 634 made-up queries, and of 1,518 histories changed by hand it refuses 432 more and reads none that was refused. The viewer rules it shares moved to their own module, with no change to what the exporter does.

- [events-review-refactor-results.md](../../../../llm-dlc/loops/events-review-refactor-results.md)

```json
{
  "evidence": {
    "llm-dlc/loops/events-review-refactor-results.md": "4925b127212c5f3e2c42e4cdd6fcf5dd3f567ce3bb75a2e94cf2349130c7bf56"
  },
  "id": "events-review-cycle-38",
  "kind": "finding",
  "schema": "itl-change/v1",
  "scope": "Cycle 38 of the events run (f3e7c4b5f673, 0611a7073d17) read and checked on an export. The writer's progress reader checks each delivery page once a read: 82 ms where it took 412 over 32 scans of 12,000 deliveries. It gives the same answer as cycle 37's on 703 reads of 161 kept journals and 634 made-up queries, and of 1,518 histories changed by hand it refuses 432 more and reads none that was refused. The viewer rules it shares moved to their own module, with no change to what the exporter does.",
  "title": "Review of the events run's cycle 38: E35 fixed, a part of E36 fixed, no new finding"
}
```
