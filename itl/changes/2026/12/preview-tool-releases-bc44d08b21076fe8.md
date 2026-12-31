# Preview managed tool upgrades and rollback

Factory derives a readiness operation for a proposed stable release and checks an earlier pin against its saved operation without writing either one.

- [tools.py](../../../../factory/commands/tools.py)
- [test_source_lint.py](../../../../lib/tools/test_source_lint.py)
- [tool_updates.py](../../../../lib/tools/tool_updates.py)
- [toolchains.py](../../../../lib/tools/toolchains.py)
- [made-up-upgrades.json](../../../../replays/source-lint/made-up-upgrades.json)

```json
{
  "evidence": {
    "factory/commands/tools.py": "2bcf2d653944c3393cfdf5192ba350571834dfe9760671bdd698b5253a97f0fc",
    "lib/tools/test_source_lint.py": "0d5a6d9a646a65eafa93fc7c7c549b83ad48ecb03ae3ef78b7564fc4bcd2aef4",
    "lib/tools/tool_updates.py": "3651fc611a877f6ec188b2ad374ceed91eac9f37dda87013a91a17059a8b52f2",
    "lib/tools/toolchains.py": "7962f124cfe8f7c85bc1d03b643188dc2d444412d2c2bcbe61e0578924615922",
    "replays/source-lint/made-up-upgrades.json": "9e6c42d7d67460628cb9c3633b4c2ee1a7f15bb4aca950b1604ed8f823fdab85"
  },
  "id": "preview-tool-releases",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Factory derives a readiness operation for a proposed stable release and checks an earlier pin against its saved operation without writing either one.",
  "title": "Preview managed tool upgrades and rollback"
}
```
