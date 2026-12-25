# A file moved in a merge no longer comes back after a partial commit

In a merge in progress, commit --only never splits a move: both ends are held back when one can't stand on the line alone or only one is named. The commit of the whole merge also takes deletions that jj doesn't name. A commit outside a merge is unchanged.

- [writer_commit.py](../../../../factory/landing/writer_commit.py)
- [test_writer_merges.py](../../../../llm-dlc/tools/test_writer_merges.py)

```json
{
  "evidence": {
    "factory/landing/writer_commit.py": "e4e26571c2452fd1c6bb3a96e1c59fc2f128aabbf5de4c7f72bfbc355b7cde69",
    "llm-dlc/tools/test_writer_merges.py": "e519af766712315242efef2e0a62471596ecef2006e1f70c81952be4d58f8698"
  },
  "id": "moves-beside-a-merge",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "In a merge in progress, commit --only never splits a move: both ends are held back when one can't stand on the line alone or only one is named. The commit of the whole merge also takes deletions that jj doesn't name. A commit outside a merge is unchanged.",
  "title": "A file moved in a merge no longer comes back after a partial commit"
}
```
