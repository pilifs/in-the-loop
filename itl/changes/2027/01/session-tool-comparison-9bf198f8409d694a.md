# Compare native session tools with ITL hook evidence offline

A reviewer can match named Claude tools and Codex command and patch effects to a saved ITL tool report by event ID. Each side keeps its own outcome and positions. The checks use invented records and leave live capture, storage and commit attribution unchanged.

- [itl_sessions.py](../../../../engine/python/itl_sessions.py)
- [session_tools.py](../../../../factory/clients/session_tools.py)
- [test_session_tools.py](../../../../factory/test_session_tools.py)
- [made-up-claude.json](../../../../replays/session-tools/made-up-claude.json)
- [made-up-codex.json](../../../../replays/session-tools/made-up-codex.json)
- [session-restructure.md](../../../../session-restructure.md)

```json
{
  "evidence": {
    "engine/python/itl_sessions.py": "b03fd80bde7f5e4cac895a25d29e042dc57a4bb08367f289d739b3e1c320fd43",
    "factory/clients/session_tools.py": "83e1c0c498567428d0a00c159459010acb3d1d37655f1e481d8c865bee2f8f18",
    "factory/test_session_tools.py": "00a6c36e04bec1d3bc94ddbf42d4d474ff27f210f42e12637bf247bf51372383",
    "replays/session-tools/made-up-claude.json": "3cb4b9273a96877d4b7a1b462d20111cbfa74d78e0350de0cae2a19456edbd4a",
    "replays/session-tools/made-up-codex.json": "1e56285d284b4dbe96353b8833b94b6f6d9a03ccb609c9b0e38075503f2b6ab8",
    "session-restructure.md": "237b8567b762e9eaaf34fb98598758fbdcc063c9924c831a73afedb26f069ea6"
  },
  "id": "session-tool-comparison",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "A reviewer can match named Claude tools and Codex command and patch effects to a saved ITL tool report by event ID. Each side keeps its own outcome and positions. The checks use invented records and leave live capture, storage and commit attribution unchanged.",
  "title": "Compare native session tools with ITL hook evidence offline"
}
```
