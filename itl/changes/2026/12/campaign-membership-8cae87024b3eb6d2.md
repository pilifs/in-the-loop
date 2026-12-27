# Preserve prior reservations across campaign regrouping

The isolated journal now checks each original pair, distinguishes an occupied commission from a concurrent claim and can record a pause, hold or abandonment during a dispatch stop. Restarting the sender alone restores no work.

- [pairing.py](../../../../factory/base/pairing.py)
- [campaigns.md](../../../../factory/campaigns.md)
- [campaigns.py](../../../../factory/rules/campaigns.py)
- [campaign-events.toml](../../../../factory/services/campaign-events.toml)
- [campaign_fixture.py](../../../../factory/services/campaign_fixture.py)
- [campaigns.py](../../../../factory/services/campaigns.py)
- [pairs.py](../../../../factory/services/pairs.py)
- [test_campaigns.py](../../../../factory/test_campaigns.py)
- [campaign-membership-results.md](../../../../llm-dlc/loops/campaign-membership-results.md)
- [Previous change](../../2026/12/campaign-membership-5f53b72b05e1484f.md)

```json
{
  "evidence": {
    "factory/base/pairing.py": "5c8ca24cb772d46fe0f8e187a2acf332f7e7dccd840bf581f78c3728e7267077",
    "factory/campaigns.md": "a06c5d9ef4f10065ffea694fb1ba8fd73beba6571a108804043cd09fc5c0d497",
    "factory/rules/campaigns.py": "52f86ca4ecd59ffb9b0590b3b8031a440d70854ef1084e23071971be34faeae7",
    "factory/services/campaign-events.toml": "9960cd04443adefe326df39a2ab1124b0263efe7ed2dea6927c5b9efd2b325ed",
    "factory/services/campaign_fixture.py": "1e549a21ae7a88a2cd3ea0af53699794091cc8a9e92e7b875a5ec19dba58538b",
    "factory/services/campaigns.py": "3d0d2854650e1e4dd48f3cd761fab30a78413bec3b0499cb8a7b7992a78c652d",
    "factory/services/pairs.py": "ee717025c1df0587c55d7a1eb6cfbb2c81979792c08fa9d6872282d8348d90fa",
    "factory/test_campaigns.py": "313705cccc1d717b35f702f5351421898516be41295cf055b3965077b0a45b48",
    "llm-dlc/loops/campaign-membership-results.md": "94aaf82511e49a5581bd82d9aaadb2bd5e52c6b3cfb516e765cfef2736a19db8"
  },
  "id": "campaign-membership",
  "kind": "capability",
  "previous": "itl/changes/2026/12/campaign-membership-5f53b72b05e1484f.md",
  "schema": "itl-change/v1",
  "scope": "The isolated journal now checks each original pair, distinguishes an occupied commission from a concurrent claim and can record a pause, hold or abandonment during a dispatch stop. Restarting the sender alone restores no work.",
  "title": "Preserve prior reservations across campaign regrouping"
}
```
