# Import verified offline worker checkpoints as ITL turns

Include historical OpenCode and Pi runs with their prompt boundaries, tool pairs, compactions, failures and usage in metadata-only import.

- [checkpoints.rs](../../../../engine/cli/src/events/checkpoints.rs)
- [README.md](../../../../factory/clients/README.md)
- [test_offline_transcript.py](../../../../llm-dlc/tools/test_offline_transcript.py)

```json
{
  "evidence": {
    "engine/cli/src/events/checkpoints.rs": "a824f1f15fd12342b56bce3df5ae4d7f5ac14fcefcf2a7bbead3a1f5c4a50940",
    "factory/clients/README.md": "ed580183ae857bd7482b7da4cf01a004c95010f74bcbeaed7010acc02c03de4c",
    "llm-dlc/tools/test_offline_transcript.py": "08bea282f94e8b1c5dfe100064858df698c6bb508e4ddda3c5de08d5325273f0"
  },
  "id": "offline-worker-import",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Include historical OpenCode and Pi runs with their prompt boundaries, tool pairs, compactions, failures and usage in metadata-only import.",
  "title": "Import verified offline worker checkpoints as ITL turns"
}
```
