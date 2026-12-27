# Keep a refused replay distinct from missing guard evidence

A quick change check now carries a replay refusal to its exact record and selector. It also retains a stale tree result when the end-tree comparison can no longer be confirmed. Unknown and planning-only statuses remain unavailable.

- [tests.py](../../../../factory/commands/tests.py)
- [README.md](../../../../lib/README.md)
- [test_escapes.py](../../../../lib/tools/test_escapes.py)

```json
{
  "evidence": {
    "factory/commands/tests.py": "600c3db4ab6029baddca5e43befaa129216ce9b45d2970ab560ed7f6186eac02",
    "lib/README.md": "3f84a7668c0ac5c5e2a39fa15120cefcab3bea0efe4417e85137e968be17ced0",
    "lib/tools/test_escapes.py": "1378b065b4dfaba28de206a225932f0e571f3a5cef3fe798d1d1f95f342507d4"
  },
  "id": "guard-reasons",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "A quick change check now carries a replay refusal to its exact record and selector. It also retains a stale tree result when the end-tree comparison can no longer be confirmed. Unknown and planning-only statuses remain unavailable.",
  "title": "Keep a refused replay distinct from missing guard evidence"
}
```
