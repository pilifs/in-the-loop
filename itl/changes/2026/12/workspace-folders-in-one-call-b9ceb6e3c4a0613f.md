# A workspace's folder is found in one jj call, not one for each workspace

run_common.workspaces, which the queue, a run's tools, the landing and the writer's run commands call at 25 sites, and sync.workspace_roots listed the workspaces and then asked jj for each one's folder: 37 processes and 544 ms in this repository of 36 workspaces. Both now make one call with a template that names the folder, 31 and 37 ms, and fall back to the earlier form for a jj that refuses it. Same answers on this repository and on a scratch one in five states.

- [events-review-refactor-results.md](../../../../llm-dlc/loops/events-review-refactor-results.md)
- [operating-notes.md](../../../../llm-dlc/operating-notes.md)
- [run_common.py](../../../../llm-dlc/tools/run_common.py)
- [sync.py](../../../../llm-dlc/tools/sync.py)
- [test_performance.py](../../../../llm-dlc/tools/test_performance.py)
- [test_run_common.py](../../../../llm-dlc/tools/test_run_common.py)

```json
{
  "evidence": {
    "llm-dlc/loops/events-review-refactor-results.md": "6a43f8108254f5bd1ed63986dacc1696a45eb96de163cbf0c919a151e8f60a9d",
    "llm-dlc/operating-notes.md": "71f20c4294d8ca21ec83768532f2468b41b7bcd9457263402ff1d41376c253e0",
    "llm-dlc/tools/run_common.py": "3fd0ba50f6015500020ccd0b951dd0b07a9ecffa320ebb74b1cf581daf78f4e0",
    "llm-dlc/tools/sync.py": "03120a12fbe497792d880d5526f6e6c5d1974f9954e6d4e523c445a828d4675b",
    "llm-dlc/tools/test_performance.py": "6b166b8f6f5e0fa0883958cb00cde06919db40629ae46e4ebe24fbad6a69b7ba",
    "llm-dlc/tools/test_run_common.py": "941a89a5f9f108187fd890d6ac89636241fba60a4f5e5dd5e1f880b34208650c"
  },
  "id": "workspace-folders-in-one-call",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "run_common.workspaces, which the queue, a run's tools, the landing and the writer's run commands call at 25 sites, and sync.workspace_roots listed the workspaces and then asked jj for each one's folder: 37 processes and 544 ms in this repository of 36 workspaces. Both now make one call with a template that names the folder, 31 and 37 ms, and fall back to the earlier form for a jj that refuses it. Same answers on this repository and on a scratch one in five states.",
  "title": "A workspace's folder is found in one jj call, not one for each workspace"
}
```
