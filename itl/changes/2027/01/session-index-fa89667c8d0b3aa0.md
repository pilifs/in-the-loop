# Keep thread ownership and response usage in the session index

An invented fork retains the positions of copied records while attributing only its own work. The index stores per-response usage separately from cumulative samples and rejects detached children.

- [itl_session_index.py](../../../../core/engine/python/itl_session_index.py)
- [session-index.md](../../../../core/engine/python/session-index.md)
- [session_index_growth.py](../../../../core/engine/python/session_index_growth.py)
- [test_index_threads.py](../../../../core/engine/python/test_index_threads.py)
- [Previous change](../../2027/01/session-index-03097adbdf7d56c5.md)

```json
{
  "evidence": {
    "core/engine/python/itl_session_index.py": "e70eb1887d180a6e499cbcc8bfff4f3ae74776709c1c1d0fed2ba04efb63a874",
    "core/engine/python/session-index.md": "2ef8011bdd2558eaab267747cdbac485799fb1d1a823da8ce0bd5d2afc11f5d3",
    "core/engine/python/session_index_growth.py": "2fed352f4772b202e29a51975b8194f94a4aefc30e6539c16839d746cddcfd5e",
    "core/engine/python/test_index_threads.py": "f2d56845c307496d7a5d1da19aabecc845926e3bd214cbe8d02cb51b6f8a68d3"
  },
  "id": "session-index",
  "kind": "capability",
  "previous": "itl/changes/2027/01/session-index-03097adbdf7d56c5.md",
  "schema": "itl-change/v1",
  "scope": "An invented fork retains the positions of copied records while attributing only its own work. The index stores per-response usage separately from cumulative samples and rejects detached children.",
  "title": "Keep thread ownership and response usage in the session index"
}
```
