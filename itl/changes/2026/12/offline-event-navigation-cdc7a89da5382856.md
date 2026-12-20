# Keep session navigation on the selected snapshot

Printed commands reopen the same snapshot. Slow terminals and pipes release the journal lock before the first byte of a report.

- [events.rs](../../../../engine/cli/src/events.rs)
- [report.rs](../../../../engine/cli/src/report.rs)
- [adoption.rs](../../../../engine/cli/tests/adoption.rs)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "engine/cli/src/events.rs": "ab0c95770bbfafa152b6e245872de0cc9a6462eb2c5a40a756dd2bea0852ab34",
    "engine/cli/src/report.rs": "f0ae12d7078388760f8aa676239e5efab5920baa21361a4e3f37c51cba578a50",
    "engine/cli/tests/adoption.rs": "6feee98585273db53fd87b8497ecaf21dbc51bd6ad52a3c633bf2e39943c9e3b"
  },
  "id": "offline-event-navigation",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Printed commands reopen the same snapshot. Slow terminals and pipes release the journal lock before the first byte of a report.",
  "title": "Keep session navigation on the selected snapshot"
}
```
