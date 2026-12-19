# Catch stale change notes during commit preparation

Preparation checks the selected evidence against the frozen candidate before pinning it. Partial commits leave unselected edits in the producer workspace. Admission checks the history again.

- [test_change_log.py](../../../../llm-dlc/tools/test_change_log.py)
- [writer_commit.py](../../../../llm-dlc/tools/writer_commit.py)

```json
{
  "evidence": {
    "llm-dlc/tools/test_change_log.py": "1f2d621e4b6569c18141a01a706ff8f6947d5af0f0974d6f0bc9f57255d0ee88",
    "llm-dlc/tools/writer_commit.py": "04507ad8850df8bf888b45654845e965bad391ff6e6207f8ebdd7659ef53baf4"
  },
  "id": "verify-prepared-evidence",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Preparation checks the selected evidence against the frozen candidate before pinning it. Partial commits leave unselected edits in the producer workspace. Admission checks the history again.",
  "title": "Catch stale change notes during commit preparation"
}
```
