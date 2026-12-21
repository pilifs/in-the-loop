# Reuse one checkpoint test repository per process

Build a clean base once and copy the checkout and bare remote into each test. Retarget both origin URLs before use. Guard cleanup of templates and writable copies by process so a fork cannot remove its parent’s files. Keep normal durability and run promotion bootstrap for every applicable test.

- [test_checkpoint.py](../../../../llm-dlc/tools/test_checkpoint.py)

```json
{
  "evidence": {
    "llm-dlc/tools/test_checkpoint.py": "eacf1866256a02615c0a81202fcdf619cb1df44a8e21a499ee6c8a8162109fcb"
  },
  "id": "copy-checkpoint-fixture",
  "kind": "regression",
  "schema": "itl-change/v1",
  "scope": "Build a clean base once and copy the checkout and bare remote into each test. Retarget both origin URLs before use. Guard cleanup of templates and writable copies by process so a fork cannot remove its parent’s files. Keep normal durability and run promotion bootstrap for every applicable test.",
  "title": "Reuse one checkpoint test repository per process"
}
```
