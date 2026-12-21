# Keep local factory work visible when its launcher used another checkout

The factory checks the launch revision before attributing work. Codex and agy can record a local selection, tools, plan checks and submissions when the wrapper belongs to another history. Other producers preserve authoritative local observations and report the attribution gap.

- [factory_launch.py](../../../../engine/python/factory_launch.py)
- [factory-events.md](../../../../llm-dlc/factory-events.md)
- [client_events.py](../../../../llm-dlc/tools/client_events.py)
- [test_factory_events.py](../../../../llm-dlc/tools/test_factory_events.py)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "engine/python/factory_launch.py": "5842688531ad623b946d05aca58c3a43390445c223a71d1baea1b19344bb815d",
    "llm-dlc/factory-events.md": "3bcef672ca52ad53e504427e52c35e955917f57510fd880d8f3d3fe349490515",
    "llm-dlc/tools/client_events.py": "4df852fd786384a64a0088e12acf68a56e4c1715a05525eb751745b37d1b0446",
    "llm-dlc/tools/test_factory_events.py": "03229291bbc6d0ef69e93c3ece6996e320cdafe89ff43393feb699a4ab989e7b"
  },
  "id": "events-preserve-local-observations",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The factory checks the launch revision before attributing work. Codex and agy can record a local selection, tools, plan checks and submissions when the wrapper belongs to another history. Other producers preserve authoritative local observations and report the attribution gap.",
  "title": "Keep local factory work visible when its launcher used another checkout"
}
```
