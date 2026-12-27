# Verify copied work journals independently of their old checkouts

Factory checks each extracted work journal with the offline Core verifier under its repository ID. A moved or missing checkout is diagnostic. Missing metadata, damage or an unconfirmed result keeps the copy on the problem path and preserves prior backups. Separate ledger, bundle, continuity and private handover checks still apply.

- [backup.py](../../../../factory/services/backup.py)
- [test_backup.py](../../../../factory/test_backup.py)
- [test_backup_work.py](../../../../factory/test_backup_work.py)
- [operating-notes.md](../../../../llm-dlc/operating-notes.md)
- [Previous change](../../2026/12/itl-journal-backup-5ddad65dc4a9f300.md)

```json
{
  "evidence": {
    "factory/services/backup.py": "f68f1c529bd21f77fbc02544bdcc7635d160960b39498f47402b71524bd4129b",
    "factory/test_backup.py": "549c32b7ccff1ebc8e150ed470da5b23c371006c0485e39278a35d7ea5ba22d2",
    "factory/test_backup_work.py": "52495e981a075c9f292b5f8be5dd5033312da6f51aa907086e3ddf6add664d4e",
    "llm-dlc/operating-notes.md": "d484bf44e1081462b57eb485c146078fec26ebd8d59d5b898a600bcbcca5563b"
  },
  "id": "itl-journal-backup",
  "kind": "correction",
  "previous": "itl/changes/2026/12/itl-journal-backup-5ddad65dc4a9f300.md",
  "schema": "itl-change/v1",
  "scope": "Factory checks each extracted work journal with the offline Core verifier under its repository ID. A moved or missing checkout is diagnostic. Missing metadata, damage or an unconfirmed result keeps the copy on the problem path and preserves prior backups. Separate ledger, bundle, continuity and private handover checks still apply.",
  "title": "Verify copied work journals independently of their old checkouts"
}
```
