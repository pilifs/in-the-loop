# Check job recovery across runner and keeper restarts

A temporary claim, staged output and collected receipt exercise recovery decisions and their effects. Two existing gaps remain open when a process number is reused or another workspace becomes unreadable.

- [test_dark_jobs.py](../../../../factory/test_dark_jobs.py)
- [test_view.py](../../../../jobs/test_view.py)
- [job-recovery-set-4-results.md](../../../../llm-dlc/loops/job-recovery-set-4-results.md)
- [job-recovery.json](../../../../llm-dlc/regressions/strategies/job-recovery.json)
- [made-up-interrupted-collection.json](../../../../replays/keeper/made-up-interrupted-collection.json)
- [test_pipeline.py](../../../../verification/test_pipeline.py)

```json
{
  "evidence": {
    "factory/test_dark_jobs.py": "6e4274750ba438430f96a9c54ec8b765aa7485d99685a79aaeb92d5ed0bfb185",
    "jobs/test_view.py": "c2199c130dd7a4c27c776c8a230b255e7a69cb08dedd6ae4d2d4aa96296cdadc",
    "llm-dlc/loops/job-recovery-set-4-results.md": "c1fb56f2db54e12dce949f61130b0f669d70cb2d760754711920968e3b8f7033",
    "llm-dlc/regressions/strategies/job-recovery.json": "c050b0916b56f3f9a460285b70cb52138534d6b1668ec4f3804951e42f4b328a",
    "replays/keeper/made-up-interrupted-collection.json": "7eae799ccfc9ed9dc7fdc24fbdaed9fd6740675700fea0f55e4fe390692b960c",
    "verification/test_pipeline.py": "842fb52f30d499b5dd7b7724babce095e3c799cbf4c9db6eb4b74a8634059325"
  },
  "id": "recover-interrupted-jobs",
  "kind": "regression",
  "schema": "itl-change/v1",
  "scope": "A temporary claim, staged output and collected receipt exercise recovery decisions and their effects. Two existing gaps remain open when a process number is reused or another workspace becomes unreadable.",
  "title": "Check job recovery across runner and keeper restarts"
}
```
