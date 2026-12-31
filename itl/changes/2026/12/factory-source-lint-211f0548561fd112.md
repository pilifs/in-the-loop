# Check development tools and lint Python, Rust and TOML from Factory

The root toolchain manifest declares shared dependencies by task. Factory checks local versions, installs Ruff from a pinned prepared wheel and distinguishes source diagnostics from missing tool coverage. Existing commit gates remain unchanged.

- [lint.md](../../../../factory/lint.md)
- [source_lint.py](../../../../lib/tools/source_lint.py)
- [test_source_lint.py](../../../../lib/tools/test_source_lint.py)
- [toolchains.py](../../../../lib/tools/toolchains.py)
- [ruff.toml](../../../../ruff.toml)
- [toolchains.toml](../../../../toolchains.toml)

```json
{
  "evidence": {
    "factory/lint.md": "6e80a05b7df62cf41beee2998b41460ed0527c057a56d313ee45bd7e36972a56",
    "lib/tools/source_lint.py": "fae3da0b9d897b1234ff3347bf43b34e8fa4cec6e1a725183e9eda41ef922528",
    "lib/tools/test_source_lint.py": "002294511cee98bc6fb3dc56fc06f5bf83add54b5a99924e452fa20b067c5771",
    "lib/tools/toolchains.py": "d354c02c9be9314ab3d6184dd00e14a106973a6a051a870562f57debb0c9c007",
    "ruff.toml": "eee78ca224bfb77725c49a8194396eb1560538e040007ac02dcc676ae36b13f7",
    "toolchains.toml": "b76b7977fbd21a5e68940af7b3020c2342b653251e4069754972033a348a33a7"
  },
  "id": "factory-source-lint",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The root toolchain manifest declares shared dependencies by task. Factory checks local versions, installs Ruff from a pinned prepared wheel and distinguishes source diagnostics from missing tool coverage. Existing commit gates remain unchanged.",
  "title": "Check development tools and lint Python, Rust and TOML from Factory"
}
```
