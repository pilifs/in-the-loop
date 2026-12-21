# Show catalog file paths relative to the caller

Render worktree paths from the directory that invoked the CLI while preserving Git-root-relative references in saved answers and JSON.

- [itl_catalog_render.py](../../../../engine/python/itl_catalog_render.py)
- [test_catalog.py](../../../../engine/python/test_catalog.py)

```json
{
  "evidence": {
    "engine/python/itl_catalog_render.py": "48ae49d7a9c4871551aa624ba9361af2874cb8705822becbbae8a744a61734e2",
    "engine/python/test_catalog.py": "4ca71804b08ea6e9079d68f9d20ac86850e56dc4f135bb6f23dfde02534a4868"
  },
  "id": "caller-paths",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Render worktree paths from the directory that invoked the CLI while preserving Git-root-relative references in saved answers and JSON.",
  "title": "Show catalog file paths relative to the caller"
}
```
