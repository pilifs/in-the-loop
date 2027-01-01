# Keep resumed session evidence consistent and publish whole packages

Both JSONL readers reject older decoder state, numeric overflow and invalid resume boundaries. Claude retains gap order across splits. The CLI stages all Python modules before a no-overwrite rename, so an interrupted export leaves the import name available for retry.

- [main.rs](../../../../core/engine/cli/src/main.rs)
- [adoption.rs](../../../../core/engine/cli/tests/adoption.rs)
- [lib.rs](../../../../core/engine/local/src/lib.rs)
- [snapshot.rs](../../../../core/engine/local/src/snapshot.rs)
- [itl_claude.py](../../../../core/engine/python/itl_claude.py)
- [itl_codex.py](../../../../core/engine/python/itl_codex.py)
- [itl_jsonl.py](../../../../core/engine/python/itl_jsonl.py)
- [test_sessions.py](../../../../core/engine/python/test_sessions.py)
- [Previous change](../../2027/01/session-core-readers-f2cbb7e57c6770f2.md)

```json
{
  "evidence": {
    "core/engine/cli/src/main.rs": "4c1b818df74eb48b93d41f32106a9ba1e758d6c2fc823bbbd968babba67ed7fe",
    "core/engine/cli/tests/adoption.rs": "fba57511482730047754c7cffeacd3405a2c1ee64a4b091c0cd3c32d984d047f",
    "core/engine/local/src/lib.rs": "ee833b8b87a1cb420d2664e1ec96940e90a158e1509975c551444c27b4bc6cf3",
    "core/engine/local/src/snapshot.rs": "1b2f74f43c750d9d0ad1397f655a970a306d73c16d0c77cb38cd6e98d83d8e27",
    "core/engine/python/itl_claude.py": "da02f367e39ac0e36e3dee95ea1fc9d48a99e7b5626b2b526db0c41dd55ea76b",
    "core/engine/python/itl_codex.py": "ef664a82fe6592a9ad24d9aaf2b90b25d194827140d80079674789222e7f03b6",
    "core/engine/python/itl_jsonl.py": "81558b1e58feaebd5a1a992de0a63eb80acc0ff1ab47965b2c361e5d2afafc76",
    "core/engine/python/test_sessions.py": "22143901bc2337b476e8fa1e53933cf4011b4979ae70d2a41b9c6fe235435e5b"
  },
  "id": "session-core-readers",
  "kind": "capability",
  "previous": "itl/changes/2027/01/session-core-readers-f2cbb7e57c6770f2.md",
  "schema": "itl-change/v1",
  "scope": "Both JSONL readers reject older decoder state, numeric overflow and invalid resume boundaries. Claude retains gap order across splits. The CLI stages all Python modules before a no-overwrite rename, so an interrupted export leaves the import name available for retry.",
  "title": "Keep resumed session evidence consistent and publish whole packages"
}
```
