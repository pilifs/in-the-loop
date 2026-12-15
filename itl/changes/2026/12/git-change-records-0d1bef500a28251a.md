# Read significant changes with their original evidence in Git

Each record travels in the producing commit and pins its supporting files. The writer checks that earlier records survive merges and identifies competing revisions.

- [history.md](../../../../llm-dlc/history.md)
- [change_log.py](../../../../llm-dlc/tools/change_log.py)

```json
{
  "evidence": {
    "llm-dlc/history.md": "373c533dbcec4244ac596d00b1853d0005b2e13bb9aa61058c7903d41ac875d4",
    "llm-dlc/tools/change_log.py": "55b825c3c9252d6eec9fe19f8f34fac6777c5b5d440b2b96e46d8568d65c222f"
  },
  "id": "git-change-records",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Each record travels in the producing commit and pins its supporting files. The writer checks that earlier records survive merges and identifies competing revisions.",
  "title": "Read significant changes with their original evidence in Git"
}
```
