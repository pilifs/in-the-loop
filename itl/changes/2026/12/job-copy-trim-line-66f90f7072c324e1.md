# Trim job folders whose commit is on the writer's line and in a verified backup

While pushes are on hold, a finished job's folder can lose its repository copy once the private archive has verified a daily backup that holds the commit. The estimate names the folders that rely on the local line.

- [job_copies_until_itl.py](../../../../jobs/job_copies_until_itl.py)
- [storage.md](../../../../jobs/storage.md)
- [test_job_copies_until_itl.py](../../../../jobs/test_job_copies_until_itl.py)

```json
{
  "evidence": {
    "jobs/job_copies_until_itl.py": "ea878f2ecd2b1e3269a1bf0872bf99ac094f147dc6d5832a705aaed41078da1e",
    "jobs/storage.md": "737accd415b7639a397968f80df91430f8fc3ab240e66b9b7d3516da01eb2815",
    "jobs/test_job_copies_until_itl.py": "0496bd90bf6f3f55a1ba7bbd5b5fd5e10a393f514a95412c0249ca5ace01bb2e"
  },
  "id": "job-copy-trim-line",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "While pushes are on hold, a finished job's folder can lose its repository copy once the private archive has verified a daily backup that holds the commit. The estimate names the folders that rely on the local line.",
  "title": "Trim job folders whose commit is on the writer's line and in a verified backup"
}
```
