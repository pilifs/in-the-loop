# Account for interrupted local recovery trials

A worker stop cleans up its trial. A report counts leftovers from a hard kill, and a later authorized pass removes idle trials. A bundle restore also preserves the permissions of directories it recreates.

- [job_copies_until_itl.py](../../../../jobs/job_copies_until_itl.py)
- [repository_bundle.py](../../../../jobs/repository_bundle.py)
- [repository_cleanup.py](../../../../jobs/repository_cleanup.py)
- [storage.md](../../../../jobs/storage.md)
- [test_repository_cleanup.py](../../../../jobs/test_repository_cleanup.py)
- [Previous change](../../2026/12/job-copy-trim-restore-f6f36ab1371bb890.md)

```json
{
  "evidence": {
    "jobs/job_copies_until_itl.py": "814735c5bf702b5311fb186c983f71a3f28cc96cd76021d2ee6bdee0c9ee0f14",
    "jobs/repository_bundle.py": "e7e4b773fa590e5234fbd2a985d932b2708641aee3b6e291d1dce8983489e4d5",
    "jobs/repository_cleanup.py": "d8d6eb9d8fb476b3e5e5067694c3fe4321fe3f89397df0c349552f294f814a92",
    "jobs/storage.md": "88be89cfdfb999d6951b1f159a3a6d26364a1b7e529dbd438eac3411a8fb88c9",
    "jobs/test_repository_cleanup.py": "674a40b6c5cc7b30c541faa7515d84e9335344cae1f3a6b1c01940289770b362"
  },
  "id": "job-copy-trim-restore",
  "kind": "correction",
  "previous": "itl/changes/2026/12/job-copy-trim-restore-f6f36ab1371bb890.md",
  "schema": "itl-change/v1",
  "scope": "A worker stop cleans up its trial. A report counts leftovers from a hard kill, and a later authorized pass removes idle trials. A bundle restore also preserves the permissions of directories it recreates.",
  "title": "Account for interrupted local recovery trials"
}
```
