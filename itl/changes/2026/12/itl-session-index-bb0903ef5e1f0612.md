# Find resumed sessions and their linked commits from a saved history

The local session list keeps earlier labels and process issues visible. The CLI and Python index provide the journal head, ordered starts and distinct actively linked commit IDs.

- [sessions.rs](../../../../engine/cli/src/sessions.rs)
- [adoption.rs](../../../../engine/cli/tests/adoption.rs)
- [itl_events.py](../../../../engine/python/itl_events.py)
- [event_demo.py](../../../../llm-dlc/tools/event_demo.py)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "engine/cli/src/sessions.rs": "93d99cdc9ba4609b094dd3257e38704b267bf2afed84618b127ef924f494bb4e",
    "engine/cli/tests/adoption.rs": "17c275c9705c669ad3e03d3100e209116145b0b434477605fec8631829cfaee5",
    "engine/python/itl_events.py": "cd5b3da45e42eab9d6246b771fd4b14ed4446692693372393215cd2114903151",
    "llm-dlc/tools/event_demo.py": "f35fb821e2cf9f84ff86df343ede3c9e9fc613ac3ddeb3bf20f371b26060be82"
  },
  "id": "itl-session-index",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The local session list keeps earlier labels and process issues visible. The CLI and Python index provide the journal head, ordered starts and distinct actively linked commit IDs.",
  "title": "Find resumed sessions and their linked commits from a saved history"
}
```
