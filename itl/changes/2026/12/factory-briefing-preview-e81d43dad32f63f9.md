# Compare a verified operational briefing with the live Factory report

The store follows brief and run history alongside the current queue, run and job observations. An opt-in preview uses the existing formatter and live policy and health checks. A comparison reports text, JSON and warning differences at one clock.

- [now.py](../../../../factory/commands/now.py)
- [README.md](../../../../factory/operational/README.md)
- [activity.py](../../../../factory/operational/activity.py)
- [activity_events.py](../../../../factory/operational/activity_events.py)
- [briefing.py](../../../../factory/operational/briefing.py)
- [test_briefing.py](../../../../factory/operational/test_briefing.py)

```json
{
  "evidence": {
    "factory/commands/now.py": "0fd7033577e72926c5a359ae6a024ffea40d7e9a30a9fc7dc5da4c482bc1102d",
    "factory/operational/README.md": "80ba0f017f554861338de12c4473fa25f09e07786b5b7cd3ce5021153ad4cec0",
    "factory/operational/activity.py": "566f31c3d0b7f3b04c2340f32a68b139ea711f23c4381eb9c69068a701f08c25",
    "factory/operational/activity_events.py": "3cfdd38dc086285dbfae500d86e4f7052d6d9d1561a4baa6098186d0b5ebd268",
    "factory/operational/briefing.py": "cf3511a25aa2037cd2f06e6d862dcfeef2bcb78457347caf3dff62addad57aca",
    "factory/operational/test_briefing.py": "f620ffa2c576ab06abcac787e1d24bec9e4e923973f0eec880b574de97dbf5cf"
  },
  "id": "factory-briefing-preview",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The store follows brief and run history alongside the current queue, run and job observations. An opt-in preview uses the existing formatter and live policy and health checks. A comparison reports text, JSON and warning differences at one clock.",
  "title": "Compare a verified operational briefing with the live Factory report"
}
```
