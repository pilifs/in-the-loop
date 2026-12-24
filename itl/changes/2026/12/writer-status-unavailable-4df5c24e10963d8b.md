# Keep the work summary available if Git cannot read the assignments

Without a dark run status, the summary asks Git whether the writer handed work over. A read failure used to discard the whole answer. Report that uncertainty and still show the jobs, queue and runs. The test injects an unavailable control record and checks the other results.

- [dark.py](../../../../factory/commands/dark.py)
- [test_commands.py](../../../../factory/test_commands.py)

```json
{
  "evidence": {
    "factory/commands/dark.py": "3ad1628bb474519444736b76287f11cda2f5d6fc7208cedfb8f5ede392aa583a",
    "factory/test_commands.py": "bc4a73dc2b380f88d48ed26979b42bc11634802b338e9a2a4405ffe337960c6f"
  },
  "id": "writer-status-unavailable",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Without a dark run status, the summary asks Git whether the writer handed work over. A read failure used to discard the whole answer. Report that uncertainty and still show the jobs, queue and runs. The test injects an unavailable control record and checks the other results.",
  "title": "Keep the work summary available if Git cannot read the assignments"
}
```
