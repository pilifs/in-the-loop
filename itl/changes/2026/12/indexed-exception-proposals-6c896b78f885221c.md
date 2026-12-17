# Verify every decision behind a returned exception proposal

A reviewer can predict the entire numbered decision root from a signed selection. The owner verifies both parent signatures and replays the whole proposal. The script and command can check a separately pinned file. Tests distinguish different edits with the same totals and preserve earlier count-only proposals.

- [review_benchmark.py](../../../../engine/review_benchmark.py)
- [loop.py](../../../../llm-dlc/tools/loop.py)
- [edits.py](../../../../llm-dlc/tools/loop_review/edits.py)
- [selection.py](../../../../llm-dlc/tools/loop_review/selection.py)
- [test_loop_selection.py](../../../../llm-dlc/tools/test_loop_selection.py)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "engine/review_benchmark.py": "959b8085cf12ff6c9acc4243e4d6c9cdb4547adf2f9f4a7dacb6c6a4d77eccfd",
    "llm-dlc/tools/loop.py": "fc056be0d305c534e4e787771da9d810dab299d8c5fc5fa76a8949631fd131bb",
    "llm-dlc/tools/loop_review/edits.py": "21f436d2c28492fbc16f15cb6c9a9e0912be1c7d51140fd52927f751f622c601",
    "llm-dlc/tools/loop_review/selection.py": "c96530f3ea18fbf0a36aadb92533e5aac1e748fd1c06d3b1826321c158391630",
    "llm-dlc/tools/test_loop_selection.py": "ee5feb818a0ae872cdbbc7f5425f0214c6f6571b5a7608f9e95c459ffb4abfa5"
  },
  "id": "indexed-exception-proposals",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "A reviewer can predict the entire numbered decision root from a signed selection. The owner verifies both parent signatures and replays the whole proposal. The script and command can check a separately pinned file. Tests distinguish different edits with the same totals and preserve earlier count-only proposals.",
  "title": "Verify every decision behind a returned exception proposal"
}
```
