# Review of the events run's cycle 30: launch-checked appends hold, E59 found (readers can keep a writer out)

Cycle 30 of the events run (886a4dd5eda3, 35a96213316f, 1d6979e6e0dd) read and checked on an export and a release build. An append from itl run --events names its start revision and is refused in a journal that lacks it; the factory's observers then record without attribution. E59 (medium): readers now share the directory lock, and a writer needs an instant with none: with two back-to-back readers of a 30,000-event journal half the appends are refused after two seconds, with three, eleven of twelve, where cycle 28 made all.

- [events-review-refactor-results.md](../../../../llm-dlc/loops/events-review-refactor-results.md)

```json
{
  "evidence": {
    "llm-dlc/loops/events-review-refactor-results.md": "b7b2c9c1209357d9f9c68423be62b1aba81b964c62c7363879aa2d1c3bc097d1"
  },
  "id": "events-review-cycle-30",
  "kind": "finding",
  "schema": "itl-change/v1",
  "scope": "Cycle 30 of the events run (886a4dd5eda3, 35a96213316f, 1d6979e6e0dd) read and checked on an export and a release build. An append from itl run --events names its start revision and is refused in a journal that lacks it; the factory's observers then record without attribution. E59 (medium): readers now share the directory lock, and a writer needs an instant with none: with two back-to-back readers of a 30,000-event journal half the appends are refused after two seconds, with three, eleven of twelve, where cycle 28 made all.",
  "title": "Review of the events run's cycle 30: launch-checked appends hold, E59 found (readers can keep a writer out)"
}
```
