# Show the recovery directory before workspace files are copied

The audit asks the person to choose a directory and the copy command refuses the old bare placeholder. It prints the resolved path before writing and reports verified copies at the deletion prompt. Declining keeps the originals and copies.

- [prune_workspaces.py](../../../../factory/landing/prune_workspaces.py)
- [test_prune_workspaces.py](../../../../llm-dlc/tools/test_prune_workspaces.py)

```json
{
  "evidence": {
    "factory/landing/prune_workspaces.py": "f148e659bda1706f1c79ff6aef69173f9cedc9afb5c4693a37c1f43c04261335",
    "llm-dlc/tools/test_prune_workspaces.py": "cd3b0db34a523b060f8d88e4d7558e12fcf732eff3654e25f19d936b7fc8fb1e"
  },
  "id": "workspace-recovery-destination",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "The audit asks the person to choose a directory and the copy command refuses the old bare placeholder. It prints the resolved path before writing and reports verified copies at the deletion prompt. Declining keeps the originals and copies.",
  "title": "Show the recovery directory before workspace files are copied"
}
```
