# Keep the writer receipt when a workspace check fails

A successful commit could appear to fail when the subsequent workspace query failed. Preserve its revision and submission, flag an unknown remainder and show pending refreshes. Read admission integrity from the writer evidence and keep resolution details when a landing stops. Fixtures cover a stale view, missing and malformed receipts, and a conflict workspace.

- [changes.py](../../../../factory/commands/changes.py)
- [test_commands.py](../../../../factory/test_commands.py)
- [test_older_tools.py](../../../../factory/test_older_tools.py)

```json
{
  "evidence": {
    "factory/commands/changes.py": "fa8a6a751989ca6a51ef3e491643bca03fc3c5f02c25d0a58e72b29e608516a0",
    "factory/test_commands.py": "2503cb30e5ec74a8d8750532e9a99fb3dedf7ebb851000c39631344eafdd3957",
    "factory/test_older_tools.py": "15e02ef8f458a1e729da73338557e8bb73945ce3130388d4ccb12079b5a18bc2"
  },
  "id": "factory-writer-answer",
  "kind": "regression",
  "schema": "itl-change/v1",
  "scope": "A successful commit could appear to fail when the subsequent workspace query failed. Preserve its revision and submission, flag an unknown remainder and show pending refreshes. Read admission integrity from the writer evidence and keep resolution details when a landing stops. Fixtures cover a stale view, missing and malformed receipts, and a conflict workspace.",
  "title": "Keep the writer receipt when a workspace check fails"
}
```
