# Bring Python lint to zero findings and keep saved evidence out of scope

Ruff checks bug rules and leftovers on maintained Python. Folders of saved evidence are excluded in ruff.toml, and Factory applies the same list to broad scopes while a named file is still read. Exceptions for files whose bytes a record or cache key names are listed there. The archive's pending ages now read UTC seal times as UTC.

- [lint.md](../../../../factory/lint.md)
- [source_lint.py](../../../../lib/tools/source_lint.py)
- [test_source_lint.py](../../../../lib/tools/test_source_lint.py)
- [test_transfers.py](../../../../llm-dlc/tools/test_transfers.py)
- [transfers.py](../../../../llm-dlc/tools/transfers.py)
- [ruff.toml](../../../../ruff.toml)
- [Previous change](../../2026/12/factory-source-lint-1ffc02d53e404179.md)

```json
{
  "evidence": {
    "factory/lint.md": "750f97650a27dabace80763761adc98a2cf08f39898f6dda0c214902b64eafc7",
    "lib/tools/source_lint.py": "32d56c4f3f3be65500f2ce5c8a63ec848a4e1aa21a0b690e139391e8197171c0",
    "lib/tools/test_source_lint.py": "17cb29adf40866e8a5a748c9159f5d3f55ccb488eb9bdbf9a84712402a40a5c7",
    "llm-dlc/tools/test_transfers.py": "5ce77e148680cf9252a6fcd043dc8dbf6ff3c6e8be71c1ed6bdd9871c126cb9d",
    "llm-dlc/tools/transfers.py": "3ef8bae0cf4eda0d86a07c898a84d76f923c617f7b68b992beb77f48e7260c9d",
    "ruff.toml": "ba44edfecd4970a2da38862bd650c25951be5ebef4b82c47c1bc16fcbf782250"
  },
  "id": "factory-source-lint",
  "kind": "capability",
  "previous": "itl/changes/2026/12/factory-source-lint-1ffc02d53e404179.md",
  "schema": "itl-change/v1",
  "scope": "Ruff checks bug rules and leftovers on maintained Python. Folders of saved evidence are excluded in ruff.toml, and Factory applies the same list to broad scopes while a named file is still read. Exceptions for files whose bytes a record or cache key names are listed there. The archive's pending ages now read UTC seal times as UTC.",
  "title": "Bring Python lint to zero findings and keep saved evidence out of scope"
}
```
