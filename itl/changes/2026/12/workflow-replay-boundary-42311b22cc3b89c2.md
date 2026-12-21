# Find the first differing workflow command or recovery poll

The workflow driver and sampled policy sweeps use the ordered evidence comparison. The first poll following an acknowledged launch differs from both historical broken recoveries. Every cut and retry now has an independent expectation, including the unresolved launch. The existing goldens are unchanged.

- [ARCHITECTURE.md](../../../../ARCHITECTURE.md)
- [loop.py](../../../../llm-dlc/tools/loop.py)
- [budget_forks.py](../../../../llm-dlc/tools/loop_review/budget_forks.py)
- [corpus.py](../../../../llm-dlc/tools/loop_review/corpus.py)
- [README.md](../../../../verification/replay/README.md)
- [interrupted_start.py](../../../../verification/replay/interrupted_start.py)
- [replay_workflows.py](../../../../verification/replay/replay_workflows.py)
- [test_workflow_replay.py](../../../../verification/test_workflow_replay.py)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "ARCHITECTURE.md": "7e03625e099d80e7dd63b0d9a7d850d9fc40a7a9d16368c72628a0c39d54c7f5",
    "llm-dlc/tools/loop.py": "5addd201c43fcf30c67237dfd70f5f8046b24877df15f929faa06c05ceccb9fb",
    "llm-dlc/tools/loop_review/budget_forks.py": "c46bbc5f07eb77a580bc73ad79832e163c7a2e08be3f64da5d9575f4195d7ff8",
    "llm-dlc/tools/loop_review/corpus.py": "b923e344b6fb162862cfbe4fc4776746f8be1e6985677b6277d43f65fb921568",
    "verification/replay/README.md": "460d9dc58b065f5edcff6bd7d6fc184a6d4f005cbeadf46f928798850abaef0f",
    "verification/replay/interrupted_start.py": "e65f61374ea8b07c160b1146c1cc0e08fea6f76afa7e1c3944a107df8ba863ae",
    "verification/replay/replay_workflows.py": "9077a66f20f96a0dede404e80e843530c12c09946d6580a05f220abb06a22302",
    "verification/test_workflow_replay.py": "702c2ce6f5ad0fd637f6dbe2da2a6078a964d7eef82b06c6eae6c8cffc1e8d3b"
  },
  "id": "workflow-replay-boundary",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The workflow driver and sampled policy sweeps use the ordered evidence comparison. The first poll following an acknowledged launch differs from both historical broken recoveries. Every cut and retry now has an independent expectation, including the unresolved launch. The existing goldens are unchanged.",
  "title": "Find the first differing workflow command or recovery poll"
}
```
