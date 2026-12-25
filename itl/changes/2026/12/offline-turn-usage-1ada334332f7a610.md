# Measure OpenCode and Pi usage from verified private checkpoints

Report the cost and usage of a turn and all work through a checkpoint, including compaction and abandoned Pi branches. Keep unknown prices separate from client reports.

- [README.md](../../../../factory/clients/README.md)
- [offline_usage.py](../../../../factory/clients/offline_usage.py)
- [test_offline_transcript.py](../../../../llm-dlc/tools/test_offline_transcript.py)

```json
{
  "evidence": {
    "factory/clients/README.md": "ad24c37753328f5a02f8ad7b5f258d563a7177e44b64fb70b07a2c5e111c24dd",
    "factory/clients/offline_usage.py": "40c57978bf65666f5d2e1eef78957e4afef4ea87636197138882a9004afdb880",
    "llm-dlc/tools/test_offline_transcript.py": "bc458472de97666c4c43e935dcaa315f4b264238fb953173a88045de80e60e68"
  },
  "id": "offline-turn-usage",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Report the cost and usage of a turn and all work through a checkpoint, including compaction and abandoned Pi branches. Keep unknown prices separate from client reports.",
  "title": "Measure OpenCode and Pi usage from verified private checkpoints"
}
```
