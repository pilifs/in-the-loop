# Continue an offline turn after a failed shell command

A managed OpenCode or Pi inspection can fail and reach the next model step. A verified final reply settles the turn and permits resume. The two-cycle trial still requires a successful shell. The saved release checks document the earlier behavior.

- [opencode_messages.py](../../../../factory/clients/opencode_messages.py)
- [pi_client.py](../../../../factory/clients/pi_client.py)
- [harness_fixture.py](../../../../factory/harness_fixture.py)
- [test_offline_transcript.py](../../../../llm-dlc/tools/test_offline_transcript.py)
- [opencode-worker-1bbab8a0442f.json](../../../../verification/experiments/harness-continuity/opencode-worker-1bbab8a0442f.json)
- [pi-worker-1bbab8a0442f.json](../../../../verification/experiments/harness-continuity/pi-worker-1bbab8a0442f.json)

```json
{
  "evidence": {
    "factory/clients/opencode_messages.py": "15e738bb52bdc5bc02ab17e1ae05fa646531f6e4e68d3b763b90671cef5b6697",
    "factory/clients/pi_client.py": "a62c8e95ed3539104ae3dcd9382e5c8c668474da802971589b9c53cad31a5048",
    "factory/harness_fixture.py": "c3bf888e42e179ebe99563aee91250fe343f54e63209e7ae30ba38a8761b174d",
    "llm-dlc/tools/test_offline_transcript.py": "ab4ba57b8c96c7e86cf0b4eba07812259d765d1e83be8aded45443f6e9482178",
    "verification/experiments/harness-continuity/opencode-worker-1bbab8a0442f.json": "093cb81f623c62e5c84e98dffcee5a7d1ba6ad0a17d59d3222eed2d484c1295f",
    "verification/experiments/harness-continuity/pi-worker-1bbab8a0442f.json": "a220f0e05636d2c7606c6dfacfff7e033057d12dc61e97faed5c56c67b245553"
  },
  "id": "offline-command-recovery",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "A managed OpenCode or Pi inspection can fail and reach the next model step. A verified final reply settles the turn and permits resume. The two-cycle trial still requires a successful shell. The saved release checks document the earlier behavior.",
  "title": "Continue an offline turn after a failed shell command"
}
```
