# Share one body sync across independent journal groups

Ordered v1 groups retain their heads, decisions and effect IDs. A required witness gates all receipts. A real Archive pick exercises the difference between sharing a sync and merging logical groups.

- [grouped.rs](../../../../engine/src/journal/grouped.rs)
- [observations.rs](../../../../engine/standard/tests/observations.rs)

```json
{
  "evidence": {
    "engine/src/journal/grouped.rs": "ebdc4ebeb665c6d6dfdf161cf11c888f63afa350f688a65d78b1971350446cfc",
    "engine/standard/tests/observations.rs": "230b648e9959f2ec03043c15d5593105682f38ea6b580d83b7a7130d1be5a50f"
  },
  "id": "grouped-journal-commits",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Ordered v1 groups retain their heads, decisions and effect IDs. A required witness gates all receipts. A real Archive pick exercises the difference between sharing a sync and merging logical groups.",
  "title": "Share one body sync across independent journal groups"
}
```
