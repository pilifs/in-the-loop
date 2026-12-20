# Keep optional recording from waiting indefinitely for an ITL reply

Python applications can limit each journal call. Factory observers give the recorder five seconds and preserve the underlying operation if a reply goes missing.

- [factory_launch.py](../../../../engine/python/factory_launch.py)
- [itl_events.py](../../../../engine/python/itl_events.py)
- [test_events.py](../../../../engine/python/test_events.py)
- [factory-events.md](../../../../llm-dlc/factory-events.md)
- [test_agent_client.py](../../../../llm-dlc/tools/test_agent_client.py)
- [test_project_plan.py](../../../../llm-dlc/tools/test_project_plan.py)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "engine/python/factory_launch.py": "1b825a6ebc9ca4b01d2fd595683b4d8b6020dd3a31bf092a965f12d7f7dc3108",
    "engine/python/itl_events.py": "2b0cf15021d6255717c34710c1f6cd8392d499627f52147760d8779257017bdd",
    "engine/python/test_events.py": "7a7322d3a21e8c02d85a91708fd7cc78d88f7209f9ee3508d9804fd3eeb23203",
    "llm-dlc/factory-events.md": "c1ba041a49b14619af326897b266f992ee4f47079358b82922b4a23cbf4c12be",
    "llm-dlc/tools/test_agent_client.py": "6bc7988a164da21fd382790af4e75bd77e02d4a606ca94ff3785aa16542b64db",
    "llm-dlc/tools/test_project_plan.py": "0cd1350a9d95567b6dc610fa0d901689826bab21f5691d236431a0a8cbf032b4"
  },
  "id": "events-observer-timeouts",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Python applications can limit each journal call. Factory observers give the recorder five seconds and preserve the underlying operation if a reply goes missing.",
  "title": "Keep optional recording from waiting indefinitely for an ITL reply"
}
```
