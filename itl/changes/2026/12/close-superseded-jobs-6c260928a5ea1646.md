# Close a job once a later one has done its work

Decided by the user on 23 December. A job that never ran is closed when a later job that asked again for its work has passed. The new state is called superseded. No runner starts such a job unless a person names it, and nothing is asked any more about what it needed. 148 of the 165 open jobs were closed this way. The view of all jobs now takes about 3 seconds instead of 7 to 11, and every other row is unchanged.

- [README.md](../../../../jobs/README.md)
- [scheduling.py](../../../../jobs/scheduling.py)

```json
{
  "evidence": {
    "jobs/README.md": "26d842e669c99d986de75b49c58c1a2cc7f5eba3e9e7d2fcdc9adaf23333b984",
    "jobs/scheduling.py": "c5e545953d66b4b60cd30eb6c7f27692821578b3458ac4c8ac4af46dddddd2e0"
  },
  "id": "close-superseded-jobs",
  "kind": "decision",
  "schema": "itl-change/v1",
  "scope": "Decided by the user on 23 December. A job that never ran is closed when a later job that asked again for its work has passed. The new state is called superseded. No runner starts such a job unless a person names it, and nothing is asked any more about what it needed. 148 of the 165 open jobs were closed this way. The view of all jobs now takes about 3 seconds instead of 7 to 11, and every other row is unchanged.",
  "title": "Close a job once a later one has done its work"
}
```
