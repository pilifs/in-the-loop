# Record application facts and opt into live reactions

Import observations in groups, join earlier steps and inspect outcomes in the local ITL journal. A program can subscribe a handler for new live observations without granting execution to replay.

- [events.rs](../../../../engine/cli/src/events.rs)
- [adoption.rs](../../../../engine/cli/tests/adoption.rs)
- [itl_events.py](../../../../engine/python/itl_events.py)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "engine/cli/src/events.rs": "96dbc7ddbf42eb1d2b06a563af1d769ee1a5f642de352fd79137670d4c9d34ef",
    "engine/cli/tests/adoption.rs": "879bb038c1af9b24c9b08d6fae8ac7f415645cfd8eb9ea3a2e81dff5af871e55",
    "engine/python/itl_events.py": "fc9568462c2f5825d5ea98b0192960c49de0cd5355c86133aacf28bed5f9c631"
  },
  "id": "application-events",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Import observations in groups, join earlier steps and inspect outcomes in the local ITL journal. A program can subscribe a handler for new live observations without granting execution to replay.",
  "title": "Record application facts and opt into live reactions"
}
```
