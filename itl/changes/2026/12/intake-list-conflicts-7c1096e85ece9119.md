# The intake list names drafts that block each other

Waiting drafts with the same text, the same file name in both folders or the same queue name are grouped in intake list, with what to do about it. Notices, previews and admission are unchanged.

- [brief_inbox.py](../../../../factory/briefs/brief_inbox.py)
- [brief_intake.py](../../../../factory/briefs/brief_intake.py)
- [test_brief_intake.py](../../../../llm-dlc/tools/test_brief_intake.py)

```json
{
  "evidence": {
    "factory/briefs/brief_inbox.py": "7973df5c73010414fa33aceb216d0d9009ae35c107736c8fa37d2ce2adcccb2c",
    "factory/briefs/brief_intake.py": "40fdd47c834fa7eeaa4b9618e3e24a8f6eec4cddd50d8d859af34bacb8769150",
    "llm-dlc/tools/test_brief_intake.py": "544b824f5d5b5af31f92e73259380e2c50679aaa5f09e9b7aac0b97ba68241b3"
  },
  "id": "intake-list-conflicts",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Waiting drafts with the same text, the same file name in both folders or the same queue name are grouped in intake list, with what to do about it. Notices, previews and admission are unchanged.",
  "title": "The intake list names drafts that block each other"
}
```
