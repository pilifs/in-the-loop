# Preserve active factory output during log rotation

A newer command could remove an older running command’s log before the caller read the result. Concurrent checks could also lose a file between listing it and checking its age. The caller keeps a shared lock and reads the open file. Cleanup skips busy or vanished entries. A disposable fixture kept a running command readable and reclaimed its log after completion.

- [areas.py](../../../../factory/areas.py)
- [test_older_tools.py](../../../../factory/test_older_tools.py)

```json
{
  "evidence": {
    "factory/areas.py": "759914256e48e3fa033d78a6261bfe73fa69b164aa73cd3d90d8469dca8d85b2",
    "factory/test_older_tools.py": "f2d0ad21c8c3f4497ad9d81a70078b5915b42876359f76f3bb629202c3f0463f"
  },
  "id": "factory-active-output",
  "kind": "regression",
  "schema": "itl-change/v1",
  "scope": "A newer command could remove an older running command’s log before the caller read the result. Concurrent checks could also lose a file between listing it and checking its age. The caller keeps a shared lock and reads the open file. Cleanup skips busy or vanished entries. A disposable fixture kept a running command readable and reclaimed its log after completion.",
  "title": "Preserve active factory output during log rotation"
}
```
