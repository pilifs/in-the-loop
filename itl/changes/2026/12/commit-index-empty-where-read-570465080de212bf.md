# The commit index asks jj whether a change is empty only where that is read

llm-dlc/tools/sync.py: commit_index took 8.1 s for 8,720 changes, 7.9 of them for the empty flag, which link_commits reads only for a change with no description. The template asks it there alone: 0.5 s. Three rows of 8,720 differ (described, immutable, empty). Every sync, push and promotion builds the index. The test on the checkout's history checks the flag against jj.

- [events-review-refactor-results.md](../../../../llm-dlc/loops/events-review-refactor-results.md)
- [sync.py](../../../../llm-dlc/tools/sync.py)
- [test_performance.py](../../../../llm-dlc/tools/test_performance.py)

```json
{
  "evidence": {
    "llm-dlc/loops/events-review-refactor-results.md": "9bcb9534054c417f1a40310b53070646b6d41d6f827e05b8dfdff81bc0d2a971",
    "llm-dlc/tools/sync.py": "a1937f188b35ca71922a855dbbd0c60599631d766dfbc21c9764bd35dbab7f26",
    "llm-dlc/tools/test_performance.py": "80e28bc63f83b0917e0c8f933074260b29d7ff4979d89d30151582c4171f29ef"
  },
  "id": "commit-index-empty-where-read",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "llm-dlc/tools/sync.py: commit_index took 8.1 s for 8,720 changes, 7.9 of them for the empty flag, which link_commits reads only for a change with no description. The template asks it there alone: 0.5 s. Three rows of 8,720 differ (described, immutable, empty). Every sync, push and promotion builds the index. The test on the checkout's history checks the flag against jj.",
  "title": "The commit index asks jj whether a change is empty only where that is read"
}
```
