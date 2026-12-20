# Serialize loop command publication and consumption

Hold a stable lock through append and close, and take queued lines under the same lock. This prevents a producer from flushing a stop into a file another process has already removed.

- [conductor.py](../../../../llm-dlc/tools/conductor.py)
- [test_conductor.py](../../../../llm-dlc/tools/test_conductor.py)

```json
{
  "evidence": {
    "llm-dlc/tools/conductor.py": "3ff09dcf59b4d82f8ca5cd8dfb15e3755a944e4870b8d06b1902412b979d201b",
    "llm-dlc/tools/test_conductor.py": "2306d5da911c03b727c85555c791f3b399fa77de2ecc6b186fd65e0b02558075"
  },
  "id": "command-handoff",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Hold a stable lock through append and close, and take queued lines under the same lock. This prevents a producer from flushing a stop into a file another process has already removed.",
  "title": "Serialize loop command publication and consumption"
}
```
