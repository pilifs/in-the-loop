# Synchronize development tool groups from prepared inputs

Factory previews and applies each pin once, checks local readiness and leaves external installers explicit.

- [tools.py](../../../../factory/commands/tools.py)
- [test_source_lint.py](../../../../lib/tools/test_source_lint.py)
- [toolchains.py](../../../../lib/tools/toolchains.py)
- [made-up-sync.json](../../../../replays/source-lint/made-up-sync.json)
- [toolchains.toml](../../../../toolchains.toml)

```json
{
  "evidence": {
    "factory/commands/tools.py": "3de21733a58bbc3ff14b4450776be55a0284b93902bda7ecce2e61e86cbae039",
    "lib/tools/test_source_lint.py": "2b7d07956285ba3a55ffb0a017f88dbbfcfb3643fffb96b449402abcab3687a2",
    "lib/tools/toolchains.py": "9399be0cb25c1efe9cadcc34edc963f117ad924a1e1f718d08dfe586e93769ef",
    "replays/source-lint/made-up-sync.json": "6dcf7a6608485ad69e7c5016875eb660f51c3e25f942c0a657070d49735ee171",
    "toolchains.toml": "2afe029134594fc2f1d7c7102633a019576d8b0aea4800511e3cd937ea28e769"
  },
  "id": "tool-group-sync",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Factory previews and applies each pin once, checks local readiness and leaves external installers explicit.",
  "title": "Synchronize development tool groups from prepared inputs"
}
```
