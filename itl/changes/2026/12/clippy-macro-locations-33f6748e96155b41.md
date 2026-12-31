# Report Clippy warnings at the repository macro invocation

Resolve external primary spans before deduplication so different callers of one macro retain their own files and coordinates. Preserve a local primary or an external diagnostic without a local caller.

- [lint.md](../../../../factory/lint.md)
- [source_lint.py](../../../../lib/tools/source_lint.py)
- [made-up-macros.json](../../../../replays/source-lint/made-up-macros.json)

```json
{
  "evidence": {
    "factory/lint.md": "41b521a27347deed4317f72634bdcd5b799ddbc324d71d0d8402758f0639d894",
    "lib/tools/source_lint.py": "f74b1aeec55f1cda7d15cd13ea802dd12b05d8fc710bad8597d2c99307c1b956",
    "replays/source-lint/made-up-macros.json": "23b65834af16aa96f616cc45dabdd68182648671291671a9dc595eb3295e8eba"
  },
  "id": "clippy-macro-locations",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Resolve external primary spans before deduplication so different callers of one macro retain their own files and coordinates. Preserve a local primary or an external diagnostic without a local caller.",
  "title": "Report Clippy warnings at the repository macro invocation"
}
```
