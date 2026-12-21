# Choose the largest policy change under a hard reopening limit

A group of edits is indivisible. Charge overlapping consequences once, check every attainable improvement independently and retain any unresolved protections.

- [check_queries.py](../../../../engine/python/check_queries.py)
- [itl.py](../../../../engine/python/itl.py)
- [limits.rs](../../../../engine/src/dependencies/limits.rs)
- [consequences.rs](../../../../engine/tests/consequences.rs)

```json
{
  "brief": "getintheloop-causal-graph-north-star",
  "evidence": {
    "engine/python/check_queries.py": "b8016fdfbaec56ce45af6eaad5298c3e74589b5e6e9e23b7c2f7df21cb7e5d47",
    "engine/python/itl.py": "6afdc7509e79fbbb2ea67dc77adf6cbb1d659f485da64b2dd3f822248342c34a",
    "engine/src/dependencies/limits.rs": "c43d094eff2083ad3ec65cd23b6121a7241c7501431a7f9a365eec427df1acfb",
    "engine/tests/consequences.rs": "7f2356fdcbd94ab4b831194306fe7b55ed3e7de4320a100e0e1387b6435a2245"
  },
  "id": "limit-reopened-claims",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "A group of edits is indivisible. Charge overlapping consequences once, check every attainable improvement independently and retain any unresolved protections.",
  "title": "Choose the largest policy change under a hard reopening limit"
}
```
