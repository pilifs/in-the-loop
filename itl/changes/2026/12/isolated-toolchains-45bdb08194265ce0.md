# Install pinned Ruff and Nextest side by side

Factory selects verified local executables per checkout without changing PATH or replacing another pin.

- [test_source_lint.py](../../../../lib/tools/test_source_lint.py)
- [toolchains.py](../../../../lib/tools/toolchains.py)
- [made-up-install.json](../../../../replays/source-lint/made-up-install.json)
- [toolchains.toml](../../../../toolchains.toml)

```json
{
  "evidence": {
    "lib/tools/test_source_lint.py": "364fd6eee5bd76881cdcdab0687d82b3081503b507d55c895973145a34d7a933",
    "lib/tools/toolchains.py": "8e6c938976b3b56e7680adb45fd313b584e912db0cf72396efed35542fa18def",
    "replays/source-lint/made-up-install.json": "59161ffed8a41465e9092d08ba4c67415c56322b5d012f6ecab456f142e829e1",
    "toolchains.toml": "63f0482082c5cfb42c6996868959940872474b1d42b59cb080ae8c9c4ccc3d69"
  },
  "id": "isolated-toolchains",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Factory selects verified local executables per checkout without changing PATH or replacing another pin.",
  "title": "Install pinned Ruff and Nextest side by side"
}
```
