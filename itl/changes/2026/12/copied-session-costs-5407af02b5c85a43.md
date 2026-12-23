# Keep inherited costs out of earlier runs

After copying sessions was retired, reading a run that began as a copy could charge its entire opening balance to its first turn. In the old log fixture this raised the reported total from 20.29 to 514.33 dollars. The log reader and the watcher now use the same check. A missing opening balance leaves that first turn unknown.

- [session_costs.py](../../../../llm-dlc/tools/session_costs.py)
- [single_run.py](../../../../llm-dlc/tools/single_run.py)
- [test_session_costs.py](../../../../llm-dlc/tools/test_session_costs.py)

```json
{
  "evidence": {
    "llm-dlc/tools/session_costs.py": "91d79609199c0a2160e60f5da626dcd3e5be5f9e8a299d7867728ff5d18b8304",
    "llm-dlc/tools/single_run.py": "005d45b4cbc8d29d9841c012075a679224f4ba9e4aacd36529f06f268bbea26b",
    "llm-dlc/tools/test_session_costs.py": "6bc0cc1e8b674c76f673314201967e142a68462d6fd56ec9237c48944f8576af"
  },
  "id": "copied-session-costs",
  "kind": "regression",
  "schema": "itl-change/v1",
  "scope": "After copying sessions was retired, reading a run that began as a copy could charge its entire opening balance to its first turn. In the old log fixture this raised the reported total from 20.29 to 514.33 dollars. The log reader and the watcher now use the same check. A missing opening balance leaves that first turn unknown.",
  "title": "Keep inherited costs out of earlier runs"
}
```
