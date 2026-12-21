# Close the progress descriptor on every refresh failure

Give the raw descriptor one owner across stream setup and close. Remove only the temporary created by this refresh on an interrupted write or replacement, preserving the last published view.

- [test_factory_events.py](../../../../llm-dlc/tools/test_factory_events.py)
- [writer_events.py](../../../../llm-dlc/tools/writer_events.py)

```json
{
  "evidence": {
    "llm-dlc/tools/test_factory_events.py": "c41498757f5aaa443d5c64b379513194ff9ae18ca7fa1804fa70ba3e0db0fa7e",
    "llm-dlc/tools/writer_events.py": "8c80095f5170df3ce3b3924c96eae32d44e2b0651be864513a016846f68f9959"
  },
  "id": "progress-refresh-cleanup",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Give the raw descriptor one owner across stream setup and close. Remove only the temporary created by this refresh on an interrupted write or replacement, preserving the last published view.",
  "title": "Close the progress descriptor on every refresh failure"
}
```
