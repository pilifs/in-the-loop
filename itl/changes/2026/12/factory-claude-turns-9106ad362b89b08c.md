# Keep Claude turns when a background task resumes the session

At process exit ITL now records each turn and its own tool pairs under one invocation. A continuation requires a matching task notification and session. Manual compaction can report rate limits before initialization. One confirmed factory attempt keeps all results and job links.

- [claude.rs](../../../../engine/cli/src/events/claude.rs)
- [stream.rs](../../../../engine/cli/src/events/stream.rs)
- [turns.rs](../../../../engine/cli/src/events/turns.rs)
- [adoption.rs](../../../../engine/cli/tests/adoption.rs)
- [client_events.py](../../../../llm-dlc/tools/client_events.py)
- [test_factory_events.py](../../../../llm-dlc/tools/test_factory_events.py)
- [Previous change](../../2026/12/factory-claude-turns-41f64301092aa66f.md)

```json
{
  "evidence": {
    "engine/cli/src/events/claude.rs": "024f9533d0faec2c9ecb9f255a4d1860071ab73cb01039106b3cd226682fc33c",
    "engine/cli/src/events/stream.rs": "18ddd66fdd8324582ad9ed1c32b990d4d5c59db4fc0b5aaeecc2a5fe52a3efbd",
    "engine/cli/src/events/turns.rs": "0aedb50dce478926e493c614886aadeaebe79b76ee1e3b2852ae4e4ac6d36333",
    "engine/cli/tests/adoption.rs": "5473360e6b90249c5dccde9854206eb9135e3efbf9c96946ecf50af0437cca04",
    "llm-dlc/tools/client_events.py": "4c834ddef0a6a8851f8e2e80dfb4799128ffa71921cf0a2089742d821f73eb6b",
    "llm-dlc/tools/test_factory_events.py": "3ff0626ef239db5b639e3941e4cff4cf0e9d8f91f03cb2d4c925788365006103"
  },
  "id": "factory-claude-turns",
  "kind": "correction",
  "previous": "itl/changes/2026/12/factory-claude-turns-41f64301092aa66f.md",
  "schema": "itl-change/v1",
  "scope": "At process exit ITL now records each turn and its own tool pairs under one invocation. A continuation requires a matching task notification and session. Manual compaction can report rate limits before initialization. One confirmed factory attempt keeps all results and job links.",
  "title": "Keep Claude turns when a background task resumes the session"
}
```
