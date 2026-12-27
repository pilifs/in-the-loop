# Keep alternate archive listings and read checks in their own cache

An alternate archive starts with a private cache. A fresh listing alone cannot authorize a read of a previously used archive. The reader needs its own evidence for each item.

- [specification.md](../../../../llm-dlc/specification.md)
- [artifacts.py](../../../../llm-dlc/tools/artifacts.py)
- [test_archive_cache.py](../../../../llm-dlc/tools/test_archive_cache.py)

```json
{
  "evidence": {
    "llm-dlc/specification.md": "555dc639da16763d132900a942d202d8a691ec350ca7df77556ea0334629870a",
    "llm-dlc/tools/artifacts.py": "0d22d6f2b115d3512399dff2f50c59c9968eafc4f9661533ec8b8d1a89fcaebe",
    "llm-dlc/tools/test_archive_cache.py": "e89e874d7f43f927a069e064d5dbac5a473a32a59e00cd27ab35c3913b849f0f"
  },
  "id": "archive-list-cache",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "An alternate archive starts with a private cache. A fresh listing alone cannot authorize a read of a previously used archive. The reader needs its own evidence for each item.",
  "title": "Keep alternate archive listings and read checks in their own cache"
}
```
