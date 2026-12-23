# Check declaration folders and names before importing work kinds

Both commands for checking and updating kinds refuse linked parent directories and conflicting kind names. A conflict at the maximum version asks for an unused version without overflowing.

- [kinds.rs](../../../../engine/cli/src/work/kinds.rs)
- [check_work.py](../../../../engine/python/check_work.py)

```json
{
  "evidence": {
    "engine/cli/src/work/kinds.rs": "a07217ab0c54e883b9c88750327a0b3fc592b3ba0c65c1565b9cfef8414291ec",
    "engine/python/check_work.py": "a1f693b9d499dd44b9165eda48bf627fa2d40640d1414f7b93bf80cac209019a"
  },
  "id": "shared-work-declaration-files",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Both commands for checking and updating kinds refuse linked parent directories and conflicting kind names. A conflict at the maximum version asks for an unused version without overflowing.",
  "title": "Check declaration folders and names before importing work kinds"
}
```
