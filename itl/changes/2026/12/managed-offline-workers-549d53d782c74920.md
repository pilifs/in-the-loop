# Exercise OpenCode and Pi through the factory client adapter

With the fixture provider and a read-only copy of the checkout instructions, both pinned clients started a conversation, compacted it and resumed it across processes. The adapter records a private checkpoint, checks prompt delivery and blocks uncertain retries. Live work and queue roles remain disabled.

- [agent_client.py](../../../../factory/clients/agent_client.py)
- [managed_worker.py](../../../../factory/clients/managed_worker.py)
- [trial_transport.py](../../../../factory/clients/trial_transport.py)
- [harness_trial.py](../../../../factory/harness_trial.py)
- [client_events.py](../../../../llm-dlc/tools/client_events.py)
- [test_managed_worker.py](../../../../llm-dlc/tools/test_managed_worker.py)
- [opencode-worker.json](../../../../verification/experiments/harness-continuity/opencode-worker.json)
- [pi-worker.json](../../../../verification/experiments/harness-continuity/pi-worker.json)

```json
{
  "evidence": {
    "factory/clients/agent_client.py": "132db0baa741054274c9753803a54308aff4926465ea745c00f8bc7fd0bd206a",
    "factory/clients/managed_worker.py": "f94a95b97f123b6b239617ac9ceac597d0c74f5f84422cd1fd280cc5682db2e4",
    "factory/clients/trial_transport.py": "9b8b01b5e95909f2df0ad1baa5350ab8e8319a91ae035c05f6961e1473f544ba",
    "factory/harness_trial.py": "41c65a7d88a6a5cf7a2c3dd5129cf28843379c04411ef54bdcba2eb17972c600",
    "llm-dlc/tools/client_events.py": "4635ed1aebb93102c964280ba65f21ebd7afc4de72532a26e9ad5ca47ae2c9aa",
    "llm-dlc/tools/test_managed_worker.py": "d62fb4cd36d87580669fb54ca855a7367c3778c0039a4d88f9a01dc1ca1586de",
    "verification/experiments/harness-continuity/opencode-worker.json": "0c94bd7d63084cf86a23f2617d32530e43926ff93779026d1000f358a7570f09",
    "verification/experiments/harness-continuity/pi-worker.json": "184a7e12fc792ea12bcce0734b8563884d93951b340f8cae44e8995c4d04c719"
  },
  "id": "managed-offline-workers",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "With the fixture provider and a read-only copy of the checkout instructions, both pinned clients started a conversation, compacted it and resumed it across processes. The adapter records a private checkpoint, checks prompt delivery and blocks uncertain retries. Live work and queue roles remain disabled.",
  "title": "Exercise OpenCode and Pi through the factory client adapter"
}
```
