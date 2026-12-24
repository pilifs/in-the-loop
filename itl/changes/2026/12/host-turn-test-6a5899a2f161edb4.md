# Check host independence without a thread deadline

A slow worker could outlive its temporary queue. The readiness test now holds a slot and uses nonblocking locks to check contention on that host and immediate access on another. The separate threaded spacing check stays in place.

- [test_readiness.py](../../../../jobs/test_readiness.py)

```json
{
  "evidence": {
    "jobs/test_readiness.py": "3b08d418bfeac0eac8b1abe1e250ca8083011408022d3dde14c3987722b94d49"
  },
  "id": "host-turn-test",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "A slow worker could outlive its temporary queue. The readiness test now holds a slot and uses nonblocking locks to check contention on that host and immediate access on another. The separate threaded spacing check stays in place.",
  "title": "Check host independence without a thread deadline"
}
```
