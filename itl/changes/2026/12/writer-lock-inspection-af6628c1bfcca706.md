# Bound lock inspection during writer recovery

Recovery rejects malformed lock identities before cleanup. It can inspect a possible Git lock without following a symlink, blocking on a pipe or reading a large file. Maintenance skips lock names that cannot identify an attempt.

- [commit_writer.py](../../../../llm-dlc/tools/commit_writer.py)
- [landing_record.py](../../../../llm-dlc/tools/landing_record.py)
- [test_writer_recovery.py](../../../../llm-dlc/tools/test_writer_recovery.py)

```json
{
  "evidence": {
    "llm-dlc/tools/commit_writer.py": "b4448be07bd29c7ed86bc7759e9b030ffbe98c518ae4f6fb9f116f00e3a7c90f",
    "llm-dlc/tools/landing_record.py": "d623a105ac77790aaceeb3d28836f039199ed39b062a2c0f0ad143ac4cc27593",
    "llm-dlc/tools/test_writer_recovery.py": "072fa85ceb4256ea0e067374de185a355bf92ab891a99fb5fde6126ef51bf05e"
  },
  "id": "writer-lock-inspection",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Recovery rejects malformed lock identities before cleanup. It can inspect a possible Git lock without following a symlink, blocking on a pipe or reading a large file. Maintenance skips lock names that cannot identify an attempt.",
  "title": "Bound lock inspection during writer recovery"
}
```
