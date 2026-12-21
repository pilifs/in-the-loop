# Check shared work before trimming a journal or reusing a backup

A refused reopen leaves the file intact. Missing row log lines are rebuilt and cleanup touches only generated filenames. A backup must match the requested head and include the snapshots needed to restore it.

- [work.rs](../../../../engine/local/src/work.rs)
- [copies.rs](../../../../engine/local/src/work/copies.rs)
- [tests.rs](../../../../engine/local/src/work/tests.rs)
- [segments.rs](../../../../engine/src/journal/segments.rs)
- [event_engine.rs](../../../../engine/tests/event_engine.rs)

```json
{
  "evidence": {
    "engine/local/src/work.rs": "4c558ad166690a5d9dc8f21519d0ee0aa061c5113391158fe16edbf8d2adbb75",
    "engine/local/src/work/copies.rs": "ab048fe6523bac757856746bf155be9bf79b655ab96eb3c5238d0ff09c7f66ad",
    "engine/local/src/work/tests.rs": "aaae27525a211ba4776cd71621966f4b4ba67bd5b56d47da515d046e2033840c",
    "engine/src/journal/segments.rs": "c76d1e32bc8157971e4eddbf0bc8f567576612228f1bd27826b388c9a614db3c",
    "engine/tests/event_engine.rs": "6c42240fdc2f57d85a3dd12605ddee8311f00d561724e4e7322dd4399c1b833c"
  },
  "id": "shared-work-recovery",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "A refused reopen leaves the file intact. Missing row log lines are rebuilt and cleanup touches only generated filenames. A backup must match the requested head and include the snapshots needed to restore it.",
  "title": "Check shared work before trimming a journal or reusing a backup"
}
```
