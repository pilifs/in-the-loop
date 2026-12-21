# Check observed fresh starts against the proposed inputs

Compare conversation, result and file dependencies before offering later output bytes. Check a complete isolation plan on the original claim inventory and withhold credit for changed declarations or missing evidence.

- [fresh.rs](../../../../engine/cli/src/impact/fresh.rs)
- [adoption.rs](../../../../engine/cli/tests/adoption.rs)
- [check_queries.py](../../../../engine/python/check_queries.py)
- [itl.py](../../../../engine/python/itl.py)
- [fresh.rs](../../../../engine/standard/src/workflow/fresh.rs)

```json
{
  "brief": "getintheloop-causal-graph-north-star",
  "evidence": {
    "engine/cli/src/impact/fresh.rs": "ecf12f349c976aa813719576269689f09243593e889e4bf0d87d7713d68c5773",
    "engine/cli/tests/adoption.rs": "01c36610ccab740c805ec844fbf51b48477c14ae1ceb948001595e200702a57c",
    "engine/python/check_queries.py": "983618b2f35cf5618fc434d2a0c25e7fbf01bcd362f0fa5dc1c4d16fa5b63f64",
    "engine/python/itl.py": "0abb205b7166df2d1007c963374a8f59b3ee15d20fba696673109d2aa8495017",
    "engine/standard/src/workflow/fresh.rs": "144c091c62a6d2d2000c3c2780bd3d454f0209c3e97d6aa964ce473ebc8c35da"
  },
  "id": "check-fresh-starts",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Compare conversation, result and file dependencies before offering later output bytes. Check a complete isolation plan on the original claim inventory and withhold credit for changed declarations or missing evidence.",
  "title": "Check observed fresh starts against the proposed inputs"
}
```
