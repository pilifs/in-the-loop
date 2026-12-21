# Read workspace names and folders together

Use one jj query for workspace locations in run_common and sync. Fall back to individual root lookups on older versions. Keep working-copy snapshots off.

- [operating-notes.md](../../../../llm-dlc/operating-notes.md)
- [run_common.py](../../../../llm-dlc/tools/run_common.py)
- [sync.py](../../../../llm-dlc/tools/sync.py)
- [test_performance.py](../../../../llm-dlc/tools/test_performance.py)
- [test_run_common.py](../../../../llm-dlc/tools/test_run_common.py)

```json
{
  "evidence": {
    "llm-dlc/operating-notes.md": "d2646846e84ff9975e44967a3548f2bc7359fe1df6033d74c1f81d25df9bfa2c",
    "llm-dlc/tools/run_common.py": "bc9efdffaf4236063b11772fdf5dabab233c09ac9120668460e2b63a2e480567",
    "llm-dlc/tools/sync.py": "3c6fdfdf03d49b8703e70d0ad929d125d02da54558cc07545c37940c1b8d3725",
    "llm-dlc/tools/test_performance.py": "eb276c9dc28dce315fce1e2ab0642f2917311c7ab5a62b649e2c690fb9713995",
    "llm-dlc/tools/test_run_common.py": "31a18ab98c277d3f26944001910d141c72e6ed3dd5aca51f5479415451d00c8f"
  },
  "id": "workspace-folders",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Use one jj query for workspace locations in run_common and sync. Fall back to individual root lookups on older versions. Keep working-copy snapshots off.",
  "title": "Read workspace names and folders together"
}
```
