# Keep private history local during automatic proof cleanup

Automatic cleanup can use an already verified daily writer backup and refuses protected mode when private history is present or uncertain. Restoration reads the original commit after a line replacement.

- [job_copies_until_itl.py](../../../../jobs/job_copies_until_itl.py)
- [repository_cleanup.py](../../../../jobs/repository_cleanup.py)
- [repository_source.py](../../../../jobs/repository_source.py)
- [storage.md](../../../../jobs/storage.md)
- [test_repository_cleanup.py](../../../../jobs/test_repository_cleanup.py)
- [Previous change](../../2026/12/job-copy-trim-restore-90cc2f7991210ea7.md)

```json
{
  "evidence": {
    "jobs/job_copies_until_itl.py": "62fdcb36107924f0551e1c2106afa89ec4d8546efc02ee168c019a18f4982b52",
    "jobs/repository_cleanup.py": "802904fc502804c2dfc0e64c912d9561c055998c77ab4eaf7e00e16b7b56acce",
    "jobs/repository_source.py": "009f4ceb8776053f61d3126de2b2e36bb24f205c117e54d453c73c1ee712df8b",
    "jobs/storage.md": "bea73cae816779a8f30b7488ed85af313ce35e748d33687622974fbe6707d1c5",
    "jobs/test_repository_cleanup.py": "d3b85665b1f6cf33a92d04ac623022ccec6055ea2dab0dd9311b7759c0891d1b"
  },
  "id": "job-copy-trim-restore",
  "kind": "correction",
  "previous": "itl/changes/2026/12/job-copy-trim-restore-90cc2f7991210ea7.md",
  "schema": "itl-change/v1",
  "scope": "Automatic cleanup can use an already verified daily writer backup and refuses protected mode when private history is present or uncertain. Restoration reads the original commit after a line replacement.",
  "title": "Keep private history local during automatic proof cleanup"
}
```
