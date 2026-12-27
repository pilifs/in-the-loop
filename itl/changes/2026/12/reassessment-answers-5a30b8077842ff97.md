# Keep recorded answers when reading a reassessment

Both snapshot and incremental reads preserve known answers recorded as side outcomes. Existing conclusions keep priority, including an explicit null. Stored changes need a full refresh.

- [oco-q81-results.md](../../../../llm-dlc/loops/oco-q81-results.md)
- [test_viewer_snapshot_evidence.py](../../../../llm-dlc/tools/test_viewer_snapshot_evidence.py)
- [readers.py](../../../../llm-dlc/tools/viewer_export/readers.py)

```json
{
  "evidence": {
    "llm-dlc/loops/oco-q81-results.md": "2104767c62dbc49f34b403e405586f2d6d8b4d4b4dbe8d06ff5aae294c74836a",
    "llm-dlc/tools/test_viewer_snapshot_evidence.py": "3b91451d3bea748762f2c52ccfc4442d1146d6cd8b246c7225c8986007d1a59b",
    "llm-dlc/tools/viewer_export/readers.py": "26f1135d3168ceeb53aa24ec248b9657e94bb70daea215a8d34557fe8237cab7"
  },
  "id": "reassessment-answers",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Both snapshot and incremental reads preserve known answers recorded as side outcomes. Existing conclusions keep priority, including an explicit null. Stored changes need a full refresh.",
  "title": "Keep recorded answers when reading a reassessment"
}
```
