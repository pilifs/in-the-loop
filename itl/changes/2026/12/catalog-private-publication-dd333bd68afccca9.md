# Keep private projections and replacement bindings intact on failed writes

The worktree reader syncs staged bytes before replacing a private file and syncs its directory after publication. An interrupted write preserves the previous binding.

- [itl_workspace.py](../../../../engine/python/itl_workspace.py)

```json
{
  "evidence": {
    "engine/python/itl_workspace.py": "f557547608d6838ff828f6eccc54844cdd00010fda2f503d257017a5fc32f986"
  },
  "id": "catalog-private-publication",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The worktree reader syncs staged bytes before replacing a private file and syncs its directory after publication. An interrupted write preserves the previous binding.",
  "title": "Keep private projections and replacement bindings intact on failed writes"
}
```
