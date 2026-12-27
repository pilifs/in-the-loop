# Keep a marked setup waiting through an unreadable job queue

A continuation or queue landing checks the current setup marker before and after reading its batch. An unavailable reply or a changed wait calls for a fresh observation. A known human wait, a settled batch and the existing explicit override keep their previous behavior.

- [brief_queue.py](../../../../factory/briefs/brief_queue.py)
- [queue_keeping.py](../../../../factory/briefs/queue_keeping.py)
- [single_run.py](../../../../factory/briefs/single_run.py)
- [test_setup_continuation.py](../../../../llm-dlc/tools/test_setup_continuation.py)

```json
{
  "evidence": {
    "factory/briefs/brief_queue.py": "5c1e3a7fa68a58b142bbb0ae122e8bcad5bca9ee67016658df350f8eeaba602d",
    "factory/briefs/queue_keeping.py": "6bf8915982f8c316cdbcd452bc13a1d80fc52e15e6328c2f5daf5ceeaee99f3b",
    "factory/briefs/single_run.py": "d6345a908a4b0fdebf5d2a1976dbf26bf8e5bff89c0b2c0c0851dfaaf65a4e31",
    "llm-dlc/tools/test_setup_continuation.py": "0289fb9c97f5d5fa8a690cbbb9a58fc1017e564d59c47185ce555c71c6156ee6"
  },
  "id": "setup-continuation",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "A continuation or queue landing checks the current setup marker before and after reading its batch. An unavailable reply or a changed wait calls for a fresh observation. A known human wait, a settled batch and the existing explicit override keep their previous behavior.",
  "title": "Keep a marked setup waiting through an unreadable job queue"
}
```
