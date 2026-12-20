# Reconcile an interrupted local write on an unborn branch

An empty event append still opens the guarded writer and recovers the exact pending group. It now succeeds without resolving a Git commit or adding observations. A blocked reader shows the command to run in the original worktree.

- [events.rs](../../../../engine/cli/src/events.rs)
- [adoption.rs](../../../../engine/cli/tests/adoption.rs)
- [lib.rs](../../../../engine/local/src/lib.rs)
- [events.md](../../../../engine/python/events.md)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "engine/cli/src/events.rs": "caae433584bb46fd9f78b2ad5767511dcf7dfaa9ecb4b5847a1d30b2bb059fb4",
    "engine/cli/tests/adoption.rs": "ab76b06be379f81063048006889acf7f04fd0b84d73972560542a4934c88bb97",
    "engine/local/src/lib.rs": "4fcf06de506d19d7b46c17231cfc7a2eb03a468d9a7795440098a4489b95d489",
    "engine/python/events.md": "947ac69a722d01127b4d9317ded302e91cbd81dc750089e0eb9ed428580ed20a"
  },
  "id": "itl-empty-append-recovery",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "An empty event append still opens the guarded writer and recovers the exact pending group. It now succeeds without resolving a Git commit or adding observations. A blocked reader shows the command to run in the original worktree.",
  "title": "Reconcile an interrupted local write on an unborn branch"
}
```
