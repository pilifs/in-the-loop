# Read and resume supplied Claude and Codex histories without hooks

ITL exports a standalone Python package for bounded root histories. It checks the prior prefix and exposes gaps before extending the view. The live Claude comparison now verifies a split read against the original sealed cut.

- [main.rs](../../../../core/engine/cli/src/main.rs)
- [adoption.rs](../../../../core/engine/cli/tests/adoption.rs)
- [itl_claude.py](../../../../core/engine/python/itl_claude.py)
- [itl_codex.py](../../../../core/engine/python/itl_codex.py)
- [itl_jsonl.py](../../../../core/engine/python/itl_jsonl.py)
- [itl_session_types.py](../../../../core/engine/python/itl_session_types.py)
- [itl_sessions.py](../../../../core/engine/python/itl_sessions.py)
- [test_sessions.py](../../../../core/engine/python/test_sessions.py)
- [session_comparison.py](../../../../factory/services/session_comparison.py)
- [test_session_comparison.py](../../../../factory/test_session_comparison.py)
- [made-up-resume.json](../../../../replays/session-tools/made-up-resume.json)

```json
{
  "evidence": {
    "core/engine/cli/src/main.rs": "222c155113595f587778da00f65f347b5b33167cc578be116ff9a05e886d510d",
    "core/engine/cli/tests/adoption.rs": "79448c3f9e1ac8bb4669093b47dcead70f3058c37ea3d197527d488cdc1efbf0",
    "core/engine/python/itl_claude.py": "7206ac7a71d72c32b478a023cf27a5abfa9710fb72fdc012379fca227dc2915c",
    "core/engine/python/itl_codex.py": "dbdf6058e19988a3bed03bbc858177b57526f5af18a8a991f3dff7a9aad5646f",
    "core/engine/python/itl_jsonl.py": "40629a86acb0f6631ab2448cd156249f009961fa7e7e046805d53a5c20ab6d58",
    "core/engine/python/itl_session_types.py": "9ab348f08e94cbedb38017fe8f288b7e8c03dd43746fda1abed34499f71e365c",
    "core/engine/python/itl_sessions.py": "a3d71cb4f705e6c879cc65844c48b51c13b98e3a65f3f830e0cac306e6586e9d",
    "core/engine/python/test_sessions.py": "aa9b9a80196ff869459504c839c60296d950af90cf1762d355514e3f11e6d72d",
    "factory/services/session_comparison.py": "4b3b2f9a149a100740e533b5b89558c4ac0401077a2aedf424bffa5bb3246391",
    "factory/test_session_comparison.py": "6ace83fa39f765b09669fa1d16e960fbc18ac328e35e7aa672c50fd566a9abe9",
    "replays/session-tools/made-up-resume.json": "1c37391bb9c54c6bc5aba9002256b1a58f355e7405da57e12c90d4d19f6eab3e"
  },
  "id": "session-core-readers",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "ITL exports a standalone Python package for bounded root histories. It checks the prior prefix and exposes gaps before extending the view. The live Claude comparison now verifies a split read against the original sealed cut.",
  "title": "Read and resume supplied Claude and Codex histories without hooks"
}
```
