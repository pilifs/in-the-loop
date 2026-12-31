# Distinguish command labels from Python names in lint reports

Only string labels on Factory command parameters are exempt from undefined-name and forward-annotation diagnostics. Use the required Python grammar for two pipeline tools. The standalone Clippy inventory reports deny-level lints as findings so they leave later targets reachable.

- [lint.md](../../../../factory/lint.md)
- [source_lint.py](../../../../lib/tools/source_lint.py)
- [test_source_lint.py](../../../../lib/tools/test_source_lint.py)
- [made-up-labels.json](../../../../replays/source-lint/made-up-labels.json)
- [ruff.toml](../../../../ruff.toml)
- [Previous change](../../2026/12/factory-source-lint-211f0548561fd112.md)

```json
{
  "evidence": {
    "factory/lint.md": "89eac5add428c1a5c14cbe056019cf3e100cae5efb4377cf8b874a677502da76",
    "lib/tools/source_lint.py": "a2fdb2a8e33228169cd6debe05c2691345f5e5011dea381a4da2762b969a83d8",
    "lib/tools/test_source_lint.py": "a1131277d040f29b592cfc669594c1579259f73d9a624c1cc6e9af488433772d",
    "replays/source-lint/made-up-labels.json": "3b8a02dace2d2f7cf7763c310f989cb991d67ba5b773494a95aaaf9e2841df78",
    "ruff.toml": "09eaaba1d86049e0c861feffbc8a34f055b7c976d2d681aeb190a848e9070c9d"
  },
  "id": "factory-source-lint",
  "kind": "correction",
  "previous": "itl/changes/2026/12/factory-source-lint-211f0548561fd112.md",
  "schema": "itl-change/v1",
  "scope": "Only string labels on Factory command parameters are exempt from undefined-name and forward-annotation diagnostics. Use the required Python grammar for two pipeline tools. The standalone Clippy inventory reports deny-level lints as findings so they leave later targets reachable.",
  "title": "Distinguish command labels from Python names in lint reports"
}
```
