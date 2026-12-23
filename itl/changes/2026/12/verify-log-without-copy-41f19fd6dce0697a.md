# Verify corrected logs and backup bindings without an extra copy

When selecting a correction or checking a backup, verify every segment and the complete log digest without keeping all the bytes for a second copy. Assembly still returns the requested log.

- [capture_store.py](../../../../llm-dlc/tools/capture_store.py)
- [writer_recovery.py](../../../../llm-dlc/tools/writer_recovery.py)

```json
{
  "evidence": {
    "llm-dlc/tools/capture_store.py": "b0d141780a3e77118104fcac2e7361329d47d8b03f5cfde630d664fcc706bf5e",
    "llm-dlc/tools/writer_recovery.py": "ef2ec7ee97c815076c6d3f5986cfdc83fafe36c24a4f1fad4c486c3feaf43a98"
  },
  "id": "verify-log-without-copy",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "When selecting a correction or checking a backup, verify every segment and the complete log digest without keeping all the bytes for a second copy. Assembly still returns the requested log.",
  "title": "Verify corrected logs and backup bindings without an extra copy"
}
```
