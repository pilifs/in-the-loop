# Record project observations in an isolated private shadow journal

A Linux lab checks project-only capture, verifies interrupted batches against a private proposal and rebuilds disposable SQLite views. Faults and two linked worktrees exercise the custody boundary. Production hooks, journals and authority are unchanged.

- [recorder.rs](../../../../engine/local/src/inbox/recorder.rs)
- [recovery.rs](../../../../engine/local/src/inbox/recovery.rs)
- [projection.py](../../../../engine/tools/inbox_lab/projection.py)
- [test_sync.py](../../../../engine/tools/inbox_lab/test_sync.py)
- [test_worktrees.py](../../../../engine/tools/inbox_lab/test_worktrees.py)

```json
{
  "evidence": {
    "engine/local/src/inbox/recorder.rs": "407bb618842c3f9ec1ef3ffa6b35f44fb6a67849bf8394efbd92fb38ba5717b4",
    "engine/local/src/inbox/recovery.rs": "836e9480823645f1f9e6b677f54a65f1bfa20b5dc57cc81b6877a7acf2ac41f7",
    "engine/tools/inbox_lab/projection.py": "688ef32ef9d5727a0ae78c4b5e0c633c22e9509c36c4116325268c2c363d163b",
    "engine/tools/inbox_lab/test_sync.py": "683f56b106deab3a9b66b402671bdb9e93e0ed883973bc106e6beeb7b2683d38",
    "engine/tools/inbox_lab/test_worktrees.py": "c7824cab8b41eb6b94596e99ee401f85a01886f8a7653bb05384502bc21be4cc"
  },
  "id": "shadow-observation-storage",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "A Linux lab checks project-only capture, verifies interrupted batches against a private proposal and rebuilds disposable SQLite views. Faults and two linked worktrees exercise the custody boundary. Production hooks, journals and authority are unchanged.",
  "title": "Record project observations in an isolated private shadow journal"
}
```
