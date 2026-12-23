# Keep queue journals and optional observations in their place

Each checkout buffers only its own command rows during a save. A fresh owner check determines which jobs can proceed. Wake and keeper decisions survive missing optional records, and a hold does not inspect unrelated members.

- [brief_queue.py](../../../../factory/briefs/brief_queue.py)
- [queue_keeping.py](../../../../factory/briefs/queue_keeping.py)
- [queue_state.py](../../../../factory/briefs/queue_state.py)
- [writer_polls.py](../../../../factory/briefs/writer_polls.py)
- [test_brief_queue.py](../../../../llm-dlc/tools/test_brief_queue.py)
- [test_queue_keeping.py](../../../../llm-dlc/tools/test_queue_keeping.py)
- [test_writer_runs.py](../../../../llm-dlc/tools/test_writer_runs.py)

```json
{
  "evidence": {
    "factory/briefs/brief_queue.py": "d29dcf047a807da83b4c412fe4ecf604682cdbe6d747c602500e48cb61dccd1c",
    "factory/briefs/queue_keeping.py": "6af835a14bb6598b749779ccb82f02764b199a378fd7f6cbf7c09c4afa75a870",
    "factory/briefs/queue_state.py": "97c23d538788d6b18fa2a80e1771f3c9b81374fc4277a924b25b4c959b84f49a",
    "factory/briefs/writer_polls.py": "806dfa7fc020b0387a6af248474657c2c2caa11ba20a6713ec3cf31003c00022",
    "llm-dlc/tools/test_brief_queue.py": "5ec7e18f07aacbe0150ddc0919eb5b294daa90d0b66927d0d5899cde54c69a0e",
    "llm-dlc/tools/test_queue_keeping.py": "94497fde5ab0840c8708ea1205586b5057d19d443b23e32ad16261257cb4dea2",
    "llm-dlc/tools/test_writer_runs.py": "c05e369436f84557532f033a020ab0d13e5ac80ea6e6b4aff34081ccada5d396"
  },
  "id": "queue-record-isolation",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Each checkout buffers only its own command rows during a save. A fresh owner check determines which jobs can proceed. Wake and keeper decisions survive missing optional records, and a hold does not inspect unrelated members.",
  "title": "Keep queue journals and optional observations in their place"
}
```
