# Keep the daily backup of itl's journals outside the machine too

The newest good copy goes to the restricted private archive. factory now warns if none came back unchanged in two days, and a person can fetch one on a new machine.

- [backup.py](../../../../factory/services/backup.py)
- [test_backup.py](../../../../factory/test_backup.py)
- [artifacts.py](../../../../llm-dlc/tools/artifacts.py)
- [test_artifacts.py](../../../../llm-dlc/tools/test_artifacts.py)

```json
{
  "evidence": {
    "factory/services/backup.py": "5a039e4b794db3e6f51db2301cf888dc47e75451864d3b8ea779828e6957e687",
    "factory/test_backup.py": "8647da73683b726431a5e409a4704a4aa8058a73091a6872ed005a36c221d6cd",
    "llm-dlc/tools/artifacts.py": "0b512ce31fa4ae00b295e569e1d0a7e2de7eed72e51f945d71b7f765250def06",
    "llm-dlc/tools/test_artifacts.py": "4a7df707e47f8f21ef1b6ac09ffb1099f892f74fd89029e71e931280ee113c74"
  },
  "id": "itl-backup-archive",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The newest good copy goes to the restricted private archive. factory now warns if none came back unchanged in two days, and a person can fetch one on a new machine.",
  "title": "Keep the daily backup of itl's journals outside the machine too"
}
```
