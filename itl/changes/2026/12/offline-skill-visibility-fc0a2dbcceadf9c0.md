# Check denied skills at the offline model boundary

The fixture checks bundled skill registrations against model requests, including compaction and follow-up calls. A pin test is selected on edits to each approved instruction file. Pi and OpenCode completed the read-only check on separate revisions before the new visibility checks.

- [offline_policy.py](../../../../factory/clients/offline_policy.py)
- [trial_transport.py](../../../../factory/clients/trial_transport.py)
- [harness_fixture.py](../../../../factory/harness_fixture.py)
- [test_offline_policy.py](../../../../llm-dlc/tools/test_offline_policy.py)
- [opencode-worker-d0cd4059846b.json](../../../../verification/experiments/harness-continuity/opencode-worker-d0cd4059846b.json)
- [opencode-worker-d1328ce63bea.json](../../../../verification/experiments/harness-continuity/opencode-worker-d1328ce63bea.json)
- [pi-worker-d1328ce63bea.json](../../../../verification/experiments/harness-continuity/pi-worker-d1328ce63bea.json)

```json
{
  "evidence": {
    "factory/clients/offline_policy.py": "6abab04955e92e520c8582c11f8a0801241a5521cb74e6dac3f455bd513aeee5",
    "factory/clients/trial_transport.py": "96978c93d7ad27b87a717063d30efae1a15992392d83e52ef7a81ae7ef08411b",
    "factory/harness_fixture.py": "37171dfa92c8dda3a9f97ca4d3f428da767e0631c7ba7b3cb9bae265347dd904",
    "llm-dlc/tools/test_offline_policy.py": "3899b0576f39cba8b6c266c0e9ed864f71aaa66114e2350d2064271cdda79d09",
    "verification/experiments/harness-continuity/opencode-worker-d0cd4059846b.json": "fee05de48079413a3d03d55f4dc752332de88a5bf73d65aa46a08ccdd2dc6b4c",
    "verification/experiments/harness-continuity/opencode-worker-d1328ce63bea.json": "1377560fba0ec133a71cb2ea37d9d5a8f2073024b3a908acb6c641b09ad4d83a",
    "verification/experiments/harness-continuity/pi-worker-d1328ce63bea.json": "1610882fae3226cad1c39895e336fe9ed1170122dcf03781cbd05cf7346762d5"
  },
  "id": "offline-skill-visibility",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The fixture checks bundled skill registrations against model requests, including compaction and follow-up calls. A pin test is selected on edits to each approved instruction file. Pi and OpenCode completed the read-only check on separate revisions before the new visibility checks.",
  "title": "Check denied skills at the offline model boundary"
}
```
