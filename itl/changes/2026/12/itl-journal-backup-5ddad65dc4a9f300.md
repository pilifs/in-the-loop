# Keep journal writes that may outlast their end markers

When a whole event group could follow the last visible end, the daily backup saves the growing files in full under the journal lock. The archive is marked for recovery and earlier good backups stay in place. Zeros reserved for later writes do not trigger this check.

- [backup.py](../../../../factory/services/backup.py)
- [test_backup.py](../../../../factory/test_backup.py)
- [operating-notes.md](../../../../llm-dlc/operating-notes.md)
- [Previous change](../../2026/12/itl-journal-backup-83941cd4c5d06291.md)

```json
{
  "evidence": {
    "factory/services/backup.py": "fce886c5815d928e1cb06a11a8f7555cfc5ffacd81dddd39ddc85e0a5d773f25",
    "factory/test_backup.py": "2e251a025abe39550b54fe9d65bdd60673b72c18e22f46c3ec3a69ea42ed561b",
    "llm-dlc/operating-notes.md": "33eab9a83e7bfee64e88b012390920f974740ad7878d8e6216161d6c80a777d6"
  },
  "id": "itl-journal-backup",
  "kind": "correction",
  "previous": "itl/changes/2026/12/itl-journal-backup-83941cd4c5d06291.md",
  "schema": "itl-change/v1",
  "scope": "When a whole event group could follow the last visible end, the daily backup saves the growing files in full under the journal lock. The archive is marked for recovery and earlier good backups stay in place. Zeros reserved for later writes do not trigger this check.",
  "title": "Keep journal writes that may outlast their end markers"
}
```
