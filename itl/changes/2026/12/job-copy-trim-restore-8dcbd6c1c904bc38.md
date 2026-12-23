# Protect a finished job’s work while trimming and restoring Git copies

Cleanup checks the allocation and leases before removing files, detects changes since planning and installs only verified Git bytes at missing planned paths. Conflicts leave a record for retry.

- [job_copies_until_itl.py](../../../../jobs/job_copies_until_itl.py)
- [storage.md](../../../../jobs/storage.md)
- [test_job_copies_until_itl.py](../../../../jobs/test_job_copies_until_itl.py)

```json
{
  "evidence": {
    "jobs/job_copies_until_itl.py": "caf8b6be676182bfd2cdf441819fdd2c44d1740adb3bf298372760bd52257c2d",
    "jobs/storage.md": "c19c58e75ce78e978f304a20a699b5577a640e9d58ed70ee60754bd3e3ab218f",
    "jobs/test_job_copies_until_itl.py": "dad8f083614252c66b7ea7ac50d1840d23187aa48c3cd1fbfad20e975d7589c4"
  },
  "id": "job-copy-trim-restore",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Cleanup checks the allocation and leases before removing files, detects changes since planning and installs only verified Git bytes at missing planned paths. Conflicts leave a record for retry.",
  "title": "Protect a finished job’s work while trimming and restoring Git copies"
}
```
