# Keep client turn replays unambiguous and mask tool arguments

Replay a result only for a unique attempt. Use stand-ins for free-form tool arguments, check corrections on the full record independently and test login failures through the client exit path.

- [test_replay.py](../../../../lib/tools/test_replay.py)
- [test_agent_client.py](../../../../llm-dlc/tools/test_agent_client.py)
- [component.py](../../../../replays/turns/component.py)

```json
{
  "evidence": {
    "lib/tools/test_replay.py": "c068808cac20b16c53380907156a9e28f10d481214d5dd48d52405b3643d87dd",
    "llm-dlc/tools/test_agent_client.py": "4ce359c5b979f73b9a36cc67f9eb70c46749baf9f01dab34604d71f7bcf96352",
    "replays/turns/component.py": "61b5c998187ddaa848ba3ee1890747af9eb95ec437a2e2d868e9acec83e76e68"
  },
  "id": "replay-private-turns",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Replay a result only for a unique attempt. Use stand-ins for free-form tool arguments, check corrections on the full record independently and test login failures through the client exit path.",
  "title": "Keep client turn replays unambiguous and mask tool arguments"
}
```
