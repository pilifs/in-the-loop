# Keep expired and paused work from regaining a lease

Repeated claims observe the last recorded time. Replay rejects leases begun while paused or already expired, and completions across a pause, while still allowing the worker to return the work for retry.

- [rules.rs](../../../../engine/work/src/rules.rs)
- [rules.rs](../../../../engine/work/tests/rules.rs)

```json
{
  "evidence": {
    "engine/work/src/rules.rs": "76229a7f1082249f461c2f30f3a79824073f49eb77448333a2101cc057895c51",
    "engine/work/tests/rules.rs": "201df06d4c19b474c8d2c141d9dfb2c84b1f4cd7e9f8b1f34754a128ccd8fa73"
  },
  "id": "work-lease-replay",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Repeated claims observe the last recorded time. Replay rejects leases begun while paused or already expired, and completions across a pause, while still allowing the worker to return the work for retry.",
  "title": "Keep expired and paused work from regaining a lease"
}
```
