# Restore Git files without leaving temporary links after a hard stop

A stopped restore can leave the last file linked from its staging directory. The proof drive now gives each recovered file an unnamed inode until its bytes match Git, so an interruption leaves either no destination or the complete file.

- [job_copies_until_itl.py](../../../../jobs/job_copies_until_itl.py)
- [storage.md](../../../../jobs/storage.md)
- [test_job_copies_until_itl.py](../../../../jobs/test_job_copies_until_itl.py)
- [Previous change](../../2026/12/job-copy-trim-restore-8dcbd6c1c904bc38.md)

```json
{
  "evidence": {
    "jobs/job_copies_until_itl.py": "76c995dadc75aaaae0011cadec8262841c4cd3d97abb0e8bdf98261d981355c2",
    "jobs/storage.md": "ae532e51d3bb43d7b34a2f6b6ae41b84e086c5e05d44f6841746a5e20b524d90",
    "jobs/test_job_copies_until_itl.py": "a668f89f013d8b2c03b4aee587609f82dd964ce9e0c377bdd9864214ca7802d8"
  },
  "id": "job-copy-trim-restore",
  "kind": "correction",
  "previous": "itl/changes/2026/12/job-copy-trim-restore-8dcbd6c1c904bc38.md",
  "schema": "itl-change/v1",
  "scope": "A stopped restore can leave the last file linked from its staging directory. The proof drive now gives each recovered file an unnamed inode until its bytes match Git, so an interruption leaves either no destination or the complete file.",
  "title": "Restore Git files without leaving temporary links after a hard stop"
}
```
