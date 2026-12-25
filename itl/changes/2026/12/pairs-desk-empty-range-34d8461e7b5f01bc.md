# Keep a no-change handoff separate from an earlier landing

When a worker reports the same base and revision, the desk keeps review open without attributing another round’s receipt or asking either owner for cleanup.

- [pairs.py](../../../../factory/rules/pairs.py)
- [made-up-same-base.json](../../../../replays/pairs/made-up-same-base.json)

```json
{
  "evidence": {
    "factory/rules/pairs.py": "34504016afc51ca3f71d9e8fb0ecb259e307bdf3d7fce04a30125c19a8d61054",
    "replays/pairs/made-up-same-base.json": "bedc27d9f80ca2786ed7549140e1e8cd64fd5972ab6ab9f877d17a8dac9fa517"
  },
  "id": "pairs-desk-empty-range",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "When a worker reports the same base and revision, the desk keeps review open without attributing another round’s receipt or asking either owner for cleanup.",
  "title": "Keep a no-change handoff separate from an earlier landing"
}
```
