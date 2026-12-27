# Check the declared follower inputs in store status

At a reported writer tip, status now flags local, briefing and Pairs code drift that would prevent a supervised start. Writer-only checkouts still ignore optional files.

- [query.py](../../../../factory/operational/query.py)
- [revision.py](../../../../factory/operational/revision.py)
- [test_store.py](../../../../factory/operational/test_store.py)

```json
{
  "evidence": {
    "factory/operational/query.py": "f151bea90e6ff6390571fb9dd42e5aa88267c95b11575149893aefbd91efa33a",
    "factory/operational/revision.py": "5716e74f257b22c6f85367d9e9e48052a80b9b8218e46faa720a89345ae80943",
    "factory/operational/test_store.py": "f18c4732891a0b6808f13ab903ee903519880c01010f405dd84f21858d7d1e42"
  },
  "id": "follower-start",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "At a reported writer tip, status now flags local, briefing and Pairs code drift that would prevent a supervised start. Writer-only checkouts still ignore optional files.",
  "title": "Check the declared follower inputs in store status"
}
```
