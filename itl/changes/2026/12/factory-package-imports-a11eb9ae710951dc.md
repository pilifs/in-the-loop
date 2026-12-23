# Check package imports even when a launcher shares the name

The module table kept one path per name, so viewer_export.py displaced the package initializer and its imports. Visit each source file when collecting links. A temporary package and launcher now reveal violations from both files. The checker matched 1,573 links found by an independent syntax-tree walk on the current 354 files.

- [borders.py](../../../../factory/borders.py)
- [test_borders.py](../../../../factory/test_borders.py)

```json
{
  "evidence": {
    "factory/borders.py": "e8b4fad784c676fe5708bc5c11baf3216b2ceb1748b495854fa5aba30a032b0c",
    "factory/test_borders.py": "377757e76ac2210f5df3bcebc6236c1f47c99a5689f05eab00b2af19d612894b"
  },
  "id": "factory-package-imports",
  "kind": "regression",
  "schema": "itl-change/v1",
  "scope": "The module table kept one path per name, so viewer_export.py displaced the package initializer and its imports. Visit each source file when collecting links. A temporary package and launcher now reveal violations from both files. The checker matched 1,573 links found by an independent syntax-tree walk on the current 354 files.",
  "title": "Check package imports even when a launcher shares the name"
}
```
