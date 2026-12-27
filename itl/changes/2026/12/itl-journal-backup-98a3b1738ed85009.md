# Report a replaced checkout even when its inode is reused

Use the recorded Git directory creation time when comparing locations, down to nanoseconds. Report uncertainty if that comparison is unavailable. Location metadata stays separate from offline verification of the copied journal.

- [backup.py](../../../../factory/services/backup.py)
- [test_backup.py](../../../../factory/test_backup.py)
- [operating-notes.md](../../../../llm-dlc/operating-notes.md)
- [Previous change](../../2026/12/itl-journal-backup-ba6d0828aa556bb3.md)

```json
{
  "evidence": {
    "factory/services/backup.py": "3d0bf8ef5bc5218487078b34484e86fd8a88b52870f13a1850e002ce622df105",
    "factory/test_backup.py": "38dc981d29fd1efa6a215641b312d8b5e9cc2244207c1268cf4ad578f1742b8a",
    "llm-dlc/operating-notes.md": "ed30b5db429025974c11ee0281ffd6b4e28c430d6007b3108bed0a68bd0dbfb2"
  },
  "id": "itl-journal-backup",
  "kind": "correction",
  "previous": "itl/changes/2026/12/itl-journal-backup-ba6d0828aa556bb3.md",
  "schema": "itl-change/v1",
  "scope": "Use the recorded Git directory creation time when comparing locations, down to nanoseconds. Report uncertainty if that comparison is unavailable. Location metadata stays separate from offline verification of the copied journal.",
  "title": "Report a replaced checkout even when its inode is reused"
}
```
