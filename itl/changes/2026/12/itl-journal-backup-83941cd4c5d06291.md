# Use a surviving daily backup to detect lost journals

After the primary archive directory is lost, compare the next copy with the newest good archive on a remaining disk. Missing histories keep the new archive marked as a problem and preserve earlier copies.

- [backup.py](../../../../factory/services/backup.py)
- [test_backup.py](../../../../factory/test_backup.py)
- [operating-notes.md](../../../../llm-dlc/operating-notes.md)
- [Previous change](../../2026/12/itl-journal-backup-60c00de49c5e238b.md)

```json
{
  "evidence": {
    "factory/services/backup.py": "0ada3342eb6f6269abdd73b6fc828f545665547ba768f4094d915d4044150fde",
    "factory/test_backup.py": "1e849c5308becb9677d477ff009cc80b9fe7472c9dd93ed4349add5b05eeb7d5",
    "llm-dlc/operating-notes.md": "7c2f9c690a4f57cf075eaaa284e81fc34507063c5a8a03322a65d64b6d85ce60"
  },
  "id": "itl-journal-backup",
  "kind": "correction",
  "previous": "itl/changes/2026/12/itl-journal-backup-60c00de49c5e238b.md",
  "schema": "itl-change/v1",
  "scope": "After the primary archive directory is lost, compare the next copy with the newest good archive on a remaining disk. Missing histories keep the new archive marked as a problem and preserve earlier copies.",
  "title": "Use a surviving daily backup to detect lost journals"
}
```
