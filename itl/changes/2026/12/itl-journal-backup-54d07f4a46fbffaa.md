# Back up itl's journals every day

One private file a day holds all of itl's journals, the old writer's ledger and its Git refs. It goes to both disks, and itl reads every copy back before older ones are deleted.

- [backup.py](../../../../factory/services/backup.py)
- [test_backup.py](../../../../factory/test_backup.py)
- [operating-notes.md](../../../../llm-dlc/operating-notes.md)

```json
{
  "evidence": {
    "factory/services/backup.py": "2caacd8cd48b8316c5082235274819b84b0b59761e174ffd7bb2be230500b7a3",
    "factory/test_backup.py": "8dd756474219634737cec3828dc6a67c8b4745e9f8830c720d355b416795cef5",
    "llm-dlc/operating-notes.md": "c5080be2961fbb30df8f81850e54eb6548f986720e7d6206641181d5c1460b76"
  },
  "id": "itl-journal-backup",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "One private file a day holds all of itl's journals, the old writer's ledger and its Git refs. It goes to both disks, and itl reads every copy back before older ones are deleted.",
  "title": "Back up itl's journals every day"
}
```
