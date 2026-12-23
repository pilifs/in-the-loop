# Keep earlier log boundaries independent during a policy change

A longer indexed log can verify a shared prefix. Older loose snapshots carry their own boundaries, which still need checking. Read each list once and release it immediately. Reject malformed record counts before a cached chain can give them a match.

- [capture_store.py](../../../../llm-dlc/tools/capture_store.py)
- [test_capture_store.py](../../../../llm-dlc/tools/test_capture_store.py)

```json
{
  "evidence": {
    "llm-dlc/tools/capture_store.py": "a9bca0e2d49cb5bb3a7feda4fa22e6e8175856eb9b185ae74c75a814970923aa",
    "llm-dlc/tools/test_capture_store.py": "a362ba9e587127c8d553feff47a905a9eb77e57da12dbab5f19a0bb9032e242a"
  },
  "id": "session-prefix-evidence",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "A longer indexed log can verify a shared prefix. Older loose snapshots carry their own boundaries, which still need checking. Read each list once and release it immediately. Reject malformed record counts before a cached chain can give them a match.",
  "title": "Keep earlier log boundaries independent during a policy change"
}
```
