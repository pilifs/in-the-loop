# Drain buffered gzip input before closing a restore

When a destination fails while gzip drains its input buffer, the disabled archive reader reports the original failure and leaves no second error for the buffer finalizer. Successful gzip bytes are unchanged.

- [session_archive.py](../../../../factory/services/session_archive.py)
- [test_session_archive.py](../../../../factory/test_session_archive.py)
- [age-q257-results.md](../../../../llm-dlc/loops/age-q257-results.md)
- [Previous change](../../2026/12/session-archive-restore-8366b89e99462cd2.md)

```json
{
  "evidence": {
    "factory/services/session_archive.py": "2ec1d4afe2181b738f96a6e2011192d8e6a8a724eb751b79a06b38a9ab639596",
    "factory/test_session_archive.py": "fb115abe3666086213c5cac8028d2a17adedab5c9207cbcf907319d0acf0609e",
    "llm-dlc/loops/age-q257-results.md": "110bda553732e6b737c45d72f27c39b2c9a135401d22335d899831c696c727dd"
  },
  "id": "session-archive-restore",
  "kind": "correction",
  "previous": "itl/changes/2026/12/session-archive-restore-8366b89e99462cd2.md",
  "schema": "itl-change/v1",
  "scope": "When a destination fails while gzip drains its input buffer, the disabled archive reader reports the original failure and leaves no second error for the buffer finalizer. Successful gzip bytes are unchanged.",
  "title": "Drain buffered gzip input before closing a restore"
}
```
