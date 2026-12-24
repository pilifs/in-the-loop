# Rehearse a worker restart across an in-flight commit

OpenCode and Pi protocol stand-ins share one isolated provider and disposable job. The shell checks a private checkpoint before committing. After the first process exits, saved evidence resolves the pending attempt without a new prompt. The second process carries the compaction summary into the next prompt. Separate jobs request the pinned releases.

- [harness_standin.py](../../../../factory/clients/harness_standin.py)
- [trial_transport.py](../../../../factory/clients/trial_transport.py)
- [harness_fixture.py](../../../../factory/harness_fixture.py)
- [harness_trial.py](../../../../factory/harness_trial.py)
- [test_harness_trial.py](../../../../llm-dlc/tools/test_harness_trial.py)
- [manifest.json](../../../../verification/experiments/harness-continuity/manifest.json)
- [opencode-standin.json](../../../../verification/experiments/harness-continuity/opencode-standin.json)
- [pi-standin.json](../../../../verification/experiments/harness-continuity/pi-standin.json)

```json
{
  "evidence": {
    "factory/clients/harness_standin.py": "78e7dda7034b9d422b2e781059158224eec0bb905487c81fdeb8f65090198e3b",
    "factory/clients/trial_transport.py": "e9856bd7e16b567a27f0f62aa833d7f8bdb7f220d3a1b3ce0123d67c05821720",
    "factory/harness_fixture.py": "f0a2f49f4b4c019e47beb343029ebc11d044558c0570bf617d5abc8842ea15b5",
    "factory/harness_trial.py": "c7a3b8b9b6fa796af79f1b6566140d36132df2f6b04f6440f76083fba4088b9d",
    "llm-dlc/tools/test_harness_trial.py": "51384b05c29930c4cb13089d8cc671baaa78c51d927636875bb806604a93076b",
    "verification/experiments/harness-continuity/manifest.json": "6f67b9085f8dced2524f47c47478a5dd98a3773390698874c27aa1d466e703dc",
    "verification/experiments/harness-continuity/opencode-standin.json": "3e88c5b60f0c88f6d1261c52bc18e85b73e54988db7514c0ef6ce4332b408a71",
    "verification/experiments/harness-continuity/pi-standin.json": "2858f8f7cec7d61a850a823391cb6a14e2061659d70eef172e77dfeb766b8bdc"
  },
  "id": "client-continuity-trials",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "OpenCode and Pi protocol stand-ins share one isolated provider and disposable job. The shell checks a private checkpoint before committing. After the first process exits, saved evidence resolves the pending attempt without a new prompt. The second process carries the compaction summary into the next prompt. Separate jobs request the pinned releases.",
  "title": "Rehearse a worker restart across an in-flight commit"
}
```
