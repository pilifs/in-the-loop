# Name files by paths that open from where itl runs

From a subfolder of a worktree, itl ask and itl questions check printed the definition's path relative to the root, which does not open there; the listing already printed paths relative to where the command runs, and the README says text does. One function now serves every text line that names a file of the worktree. From the root every command prints the same bytes; from a subfolder the heading gains the relative prefix and the path opens. JSON is unchanged.

- [itl_catalog_render.py](../../../../engine/python/itl_catalog_render.py)
- [test_catalog.py](../../../../engine/python/test_catalog.py)
- [events-review-refactor-results.md](../../../../llm-dlc/loops/events-review-refactor-results.md)

```json
{
  "evidence": {
    "engine/python/itl_catalog_render.py": "48ae49d7a9c4871551aa624ba9361af2874cb8705822becbbae8a744a61734e2",
    "engine/python/test_catalog.py": "dab31e464fd947e29f2080ddf994da5c91bcd87a663a5ba174be4899a59c3f28",
    "llm-dlc/loops/events-review-refactor-results.md": "6357604c3d5236e4cfaea629173e6f41e960d1eb478be2660dc0eb3a7ef986e7"
  },
  "id": "catalog-paths-from-subfolder",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "From a subfolder of a worktree, itl ask and itl questions check printed the definition's path relative to the root, which does not open there; the listing already printed paths relative to where the command runs, and the README says text does. One function now serves every text line that names a file of the worktree. From the root every command prints the same bytes; from a subfolder the heading gains the relative prefix and the path opens. JSON is unchanged.",
  "title": "Name files by paths that open from where itl runs"
}
```
