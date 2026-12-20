# A step behind a repository door no longer waits for a loop to look

jobs/door.py enter reaches the task's command in 33 ms where it took 49 (the HTTP server is loaded where a door serves). The resolver waits for a sandboxed command on a pidfd (sandbox.wait, sandbox.run), where Python's timed wait saw a 70 ms command end at 113 ms, and stops an open door's serving loop at once (door.stop). The tests' 18 stand-in servers look every 10 ms. Five test files take 96 s where they took 147; 191 test files, 3,142 tests pass.

- [door.py](../../../../jobs/door.py)
- [readiness.py](../../../../jobs/readiness.py)
- [sandbox.py](../../../../jobs/sandbox.py)
- [events-review-refactor-results.md](../../../../llm-dlc/loops/events-review-refactor-results.md)

```json
{
  "evidence": {
    "jobs/door.py": "448fb69d38d863508b75939ebe96ddb412a94b4efd4d97f1a3e734c45cec266e",
    "jobs/readiness.py": "1a8b9cb36a68db0f9b5bd51b72ce55d5ea212654e5850ae7b6ea6341bedba3e3",
    "jobs/sandbox.py": "441f62fc6c723e01744906c5ea1be33fc5ae0171b08d86febd5ab8671e8e7818",
    "llm-dlc/loops/events-review-refactor-results.md": "10465a699b7fc73c54dda23b2c9a5cbb41297dc92a0e202e0e7bd68b20e824c1"
  },
  "id": "readiness-steps-wait-for-nothing",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "jobs/door.py enter reaches the task's command in 33 ms where it took 49 (the HTTP server is loaded where a door serves). The resolver waits for a sandboxed command on a pidfd (sandbox.wait, sandbox.run), where Python's timed wait saw a 70 ms command end at 113 ms, and stops an open door's serving loop at once (door.stop). The tests' 18 stand-in servers look every 10 ms. Five test files take 96 s where they took 147; 191 test files, 3,142 tests pass.",
  "title": "A step behind a repository door no longer waits for a loop to look"
}
```
