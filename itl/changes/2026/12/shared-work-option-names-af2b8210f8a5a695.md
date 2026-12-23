# Keep option-like names literal in shared work lookups

The Python client passed an item prefix as an option. A prefix of --no-data returned unrelated items. It now uses the end of options on every page. The CLI also distinguishes a help request from a literal --help in a lookup or its cursor.

- [work.rs](../../../../engine/cli/src/work.rs)
- [check_work.py](../../../../engine/python/check_work.py)
- [itl_work.py](../../../../engine/python/itl_work.py)
- [README.md](../../../../engine/work/README.md)

```json
{
  "evidence": {
    "engine/cli/src/work.rs": "460dbcef63628726289e2e4c1b052e6f7f57d130697aae7726a287448e5bdf6c",
    "engine/python/check_work.py": "352ff3b5584d8e2f9dbb454d52ded8b9579e49ec197651feda73d502ea7dea8a",
    "engine/python/itl_work.py": "c61810cc2d26a61f8a0e9bd28539694d98869f5c7d34d3178784a06bc9914219",
    "engine/work/README.md": "5ad3241b225eed7c855f576226d6e9cbe8b6d979875fab6c157243717712220d"
  },
  "id": "shared-work-option-names",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "The Python client passed an item prefix as an option. A prefix of --no-data returned unrelated items. It now uses the end of options on every page. The CLI also distinguishes a help request from a literal --help in a lookup or its cursor.",
  "title": "Keep option-like names literal in shared work lookups"
}
```
