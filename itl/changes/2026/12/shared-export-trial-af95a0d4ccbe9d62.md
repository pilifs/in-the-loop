# Compare proof evidence across private and shared exports

Concurrent disposable jobs write different results at one path. The comparison checks their collected outputs and local originals against full exports, drops the shared base and restores both final trees from Git and private changes.

- [storage.md](../../../../jobs/storage.md)
- [export_cache.py](../../../../verification/storage/export_cache.py)
- [export_trial.py](../../../../verification/storage/export_trial.py)
- [shared_export_trial.py](../../../../verification/storage/shared_export_trial.py)
- [test_shared_export_trial.py](../../../../verification/storage/test_shared_export_trial.py)

```json
{
  "evidence": {
    "jobs/storage.md": "6807061959aa5c46486f6c371239f8297bcae296818c3689051770455ad31314",
    "verification/storage/export_cache.py": "c4ca7af1b22487cad3435e25b67da597c39ea6c5f072bdf8d283d32101c2b4bb",
    "verification/storage/export_trial.py": "946e2c780eec9ec7c04daccadaa250aa45143e7cd7c407556fdc258a4bc3e015",
    "verification/storage/shared_export_trial.py": "07c19d6dc9b06fcd1a22d08f03ab03f5cb624121e63e00d0da2e2afc374949be",
    "verification/storage/test_shared_export_trial.py": "b5b93b2a3174f6f082903788887da97420b121fdc97af20baa76bd7346619a90"
  },
  "id": "shared-export-trial",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Concurrent disposable jobs write different results at one path. The comparison checks their collected outputs and local originals against full exports, drops the shared base and restores both final trees from Git and private changes.",
  "title": "Compare proof evidence across private and shared exports"
}
```
