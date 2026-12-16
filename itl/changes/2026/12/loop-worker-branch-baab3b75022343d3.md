# Run a selected change to a worker request on its own test branch

The author can verify one draft against a reproduced review and submit it through the ordinary queue. The branch has a separate job identity and keeps the historical command and source without applying its output files.

- [branch.md](../../../../llm-dlc/tools/loop_review/branch.md)
- [branch.py](../../../../llm-dlc/tools/loop_review/branch.py)
- [test-sampling.json](../../../../llm-dlc/tools/loop_review/examples/test-sampling.json)
- [20261215-222714-loop-test-3987b37db0c948beb66b.json](../../../../verification/jobs/2026/12/15/20261215-222714-loop-test-3987b37db0c948beb66b.json)

```json
{
  "brief": "getintheloop-north-star",
  "evidence": {
    "llm-dlc/tools/loop_review/branch.md": "b550357af06f627a779e7e34a5f8c9973c79c13d46c212e0ce58dd90007b4bb9",
    "llm-dlc/tools/loop_review/branch.py": "817cf1db2b9244515e7308adf2baf83392685c607b9081cc74cc2778f3d5a456",
    "llm-dlc/tools/loop_review/examples/test-sampling.json": "6e2e3f86e85b40540ebd15405096c1f7b68289200b11042a15e2d2da96724724",
    "verification/jobs/2026/12/15/20261215-222714-loop-test-3987b37db0c948beb66b.json": "e61c7ebae950f3b19c127179be5326a9be784a3f08fca4890d3535a43953a2c3"
  },
  "id": "loop-worker-branch",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The author can verify one draft against a reproduced review and submit it through the ordinary queue. The branch has a separate job identity and keeps the historical command and source without applying its output files.",
  "title": "Run a selected change to a worker request on its own test branch"
}
```
