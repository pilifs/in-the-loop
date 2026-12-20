# Allow concurrent readers of a single ITL history

Live reports, offline reports and snapshot sources share the directory lock. Each reader verifies its own revision. Writers still require exclusive access through recovery and append.

- [README.md](../../../../engine/local/README.md)
- [lib.rs](../../../../engine/local/src/lib.rs)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "engine/local/README.md": "3f3e35980ad2827db5d661a7bdc060a3dd3de1e141be2a26efefa25955a17a28",
    "engine/local/src/lib.rs": "8b9d8d8ba8a9006b645ebae1b5f342c92671232d4359a729d8dbc58183e4936b"
  },
  "id": "events-concurrent-history-reads",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Live reports, offline reports and snapshot sources share the directory lock. Each reader verifies its own revision. Writers still require exclusive access through recovery and append.",
  "title": "Allow concurrent readers of a single ITL history"
}
```
