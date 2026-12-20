# Reopen saved events after removing the original checkout

The Python client uses an explicit snapshot for offline reads even when the configured checkout has gone. Live operations still require the original worktree and executable lookup retains its original base.

- [adoption.rs](../../../../engine/cli/tests/adoption.rs)
- [events.md](../../../../engine/python/events.md)
- [itl_events.py](../../../../engine/python/itl_events.py)
- [test_events.py](../../../../engine/python/test_events.py)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "engine/cli/tests/adoption.rs": "18a7373b775d40afd131484cd9520bdfbcac70b5d660c91e65ea3e0b9422e733",
    "engine/python/events.md": "be0318d9adb3168789aff1c55347c910ad828ee2b70fa14d313663bb040424b5",
    "engine/python/itl_events.py": "64d4c50e3c8613ac3b9d45b197c72c471c096ffa7b626a11c129bc7dc93632b1",
    "engine/python/test_events.py": "c24eca39e802a6b88d02a536df9259bd03542e7efb0f855e56af1f21f5941fb7"
  },
  "id": "event-snapshot-worktree",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "The Python client uses an explicit snapshot for offline reads even when the configured checkout has gone. Live operations still require the original worktree and executable lookup retains its original base.",
  "title": "Reopen saved events after removing the original checkout"
}
```
