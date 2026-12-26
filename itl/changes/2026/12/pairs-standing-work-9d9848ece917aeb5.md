# Schedule Pairs work from a signed list

The actions advisor can schedule frozen entries for the signed pairs, report a landed close or ask for progress. Unconfirmed deliveries and timed stops limit further automatic work.

- [dispatch_history.py](../../../../factory/services/dispatch_history.py)
- [dispatch_list.py](../../../../factory/services/dispatch_list.py)
- [dispatch_standing.py](../../../../factory/services/dispatch_standing.py)
- [test_dispatch_standing.py](../../../../factory/test_dispatch_standing.py)
- [pairs-dispatch-jet-7-results.md](../../../../llm-dlc/loops/pairs-dispatch-jet-7-results.md)
- [made-up-busy.json](../../../../replays/standing/made-up-busy.json)

```json
{
  "evidence": {
    "factory/services/dispatch_history.py": "de07dd8fcdff68d37c36169cbdcc3e9dfe5d0ec59c96c217bf9a9ccbddd4fc07",
    "factory/services/dispatch_list.py": "c5c0c0978d1bf4080df3a6b6c60cf42595ce15e011c1cffa1825b6a3b62fc058",
    "factory/services/dispatch_standing.py": "37fa6fa1a8891097814f5056367ade3ab52dc94dd4c114730c38196f25fe2186",
    "factory/test_dispatch_standing.py": "eb2a6da8db807e00576e7fb1bede19831e79f4817782a77f5e5810b25163aed1",
    "llm-dlc/loops/pairs-dispatch-jet-7-results.md": "25ff332e8889da4ed34cd750f291a6292eb5d8c701058002e03f2f090a70af66",
    "replays/standing/made-up-busy.json": "ee1a20d871c697e591988a863c0dea8233f3d00151f85c6029c5b6662e6ed6f4"
  },
  "id": "pairs-standing-work",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The actions advisor can schedule frozen entries for the signed pairs, report a landed close or ask for progress. Unconfirmed deliveries and timed stops limit further automatic work.",
  "title": "Schedule Pairs work from a signed list"
}
```
