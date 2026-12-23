# Stop recording a replay when Git cannot list a revision

A failed tree listing could make a review appear to need a missing file or hide a script change. The reader caches absences only after Git succeeds. A retry can still discover the file.

- [files.py](../../../../factory/rules/files.py)
- [test_writer_review.py](../../../../llm-dlc/tools/test_writer_review.py)

```json
{
  "evidence": {
    "factory/rules/files.py": "ffff1ba39876e1a85c82332f678b0496cf4d9e1177e2051f58b06e2ef249069b",
    "llm-dlc/tools/test_writer_review.py": "732b677df938f94544e803cda6391cf6ff736588f3480f657e2fa43b32a60b23"
  },
  "id": "recorded-tree-error",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "A failed tree listing could make a review appear to need a missing file or hide a script change. The reader caches absences only after Git succeeds. A retry can still discover the file.",
  "title": "Stop recording a replay when Git cannot list a revision"
}
```
