# Keep policy experiments out of project publication

Collecting a policy branch no longer schedules a project reassessment. Publisher replay reads the original files at the pinned revision even when current review paths have changed.

- [publisher_history.py](../../../../llm-dlc/tools/loop_review/publisher_history.py)
- [test_publisher_history.py](../../../../llm-dlc/tools/test_publisher_history.py)
- [test_writer_review.py](../../../../llm-dlc/tools/test_writer_review.py)
- [writer_projections.py](../../../../llm-dlc/tools/writer_projections.py)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "llm-dlc/tools/loop_review/publisher_history.py": "c4941cbbcbbfb76def06f74ed7cdfaf9cb582baadc5dcd31872970b85f35dcb0",
    "llm-dlc/tools/test_publisher_history.py": "4f1aa1d1de08182fcb31d7d6511d96b459ca4493639855b773c9a4bce7c21375",
    "llm-dlc/tools/test_writer_review.py": "c80ebff2cba220fb1f2637a4a88cf71e3997b602ec3448a9ae45955827f36321",
    "llm-dlc/tools/writer_projections.py": "86235ba92e214a0874c95ee30d840fa02896917d7203fa113c46289cd57e7a38"
  },
  "id": "policy-branch-publication",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Collecting a policy branch no longer schedules a project reassessment. Publisher replay reads the original files at the pinned revision even when current review paths have changed.",
  "title": "Keep policy experiments out of project publication"
}
```
