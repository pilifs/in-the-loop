# Keep reviewed names across interruptions and concurrent writes

A private naming record spans workspaces. Merge additions under a shared lock, refuse to overwrite unreadable records and replace the public file atomically after saving names. Recheck prior decisions when the private correspondence changes. Temporary fixtures exercise interrupted writes, concurrent writers and a decision published under its old ID.

- [sync.py](../../../../factory/older/sync.py)
- [decisions_store.py](../../../../llm-dlc/tools/decisions_store.py)
- [test_redact_by_default.py](../../../../llm-dlc/tools/test_redact_by_default.py)

```json
{
  "evidence": {
    "factory/older/sync.py": "92338c950aa31834cd7885f5ceb4ca909d06fc50453a51babc083570ebdce3de",
    "llm-dlc/tools/decisions_store.py": "431d473e6668499854c6deeb74417f9e673b4d3f71ef4b8f8ab28264368990e8",
    "llm-dlc/tools/test_redact_by_default.py": "da8d5dc54aa2054befed18dd609c748135629ba49910ea9fc409a0c410c005ed"
  },
  "id": "reviewed-name-record",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "A private naming record spans workspaces. Merge additions under a shared lock, refuse to overwrite unreadable records and replace the public file atomically after saving names. Recheck prior decisions when the private correspondence changes. Temporary fixtures exercise interrupted writes, concurrent writers and a decision published under its old ID.",
  "title": "Keep reviewed names across interruptions and concurrent writes"
}
```
