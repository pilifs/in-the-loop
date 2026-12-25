# Allow one checked maintenance handover per admitted code version

Continuous maintenance can opt in to successive code changes. Failed checks and previous restarts travel with the process so the same version cannot start a restart loop.

- [writer.py](../../../../factory/older/sync_commands/writer.py)
- [writer_service.py](../../../../factory/services/writer_service.py)
- [test_writer_maintenance.py](../../../../llm-dlc/tools/test_writer_maintenance.py)

```json
{
  "evidence": {
    "factory/older/sync_commands/writer.py": "dcc4c07597365f86c96b9aa3567c64309b538a690dcdfd67e673b069d4364453",
    "factory/services/writer_service.py": "0e617a671b6684a4f7494f1a105fc3c8c39298710caa9caa84c256b8b2f77c58",
    "llm-dlc/tools/test_writer_maintenance.py": "df3c5512cf2facb90ea9003383963a453724e575a00b4ddb7635dc4970371b47"
  },
  "id": "maintenance-version-handover",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Continuous maintenance can opt in to successive code changes. Failed checks and previous restarts travel with the process so the same version cannot start a restart loop.",
  "title": "Allow one checked maintenance handover per admitted code version"
}
```
