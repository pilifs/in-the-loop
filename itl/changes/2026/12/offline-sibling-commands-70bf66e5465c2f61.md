# Keep each tool result when an offline message requests several commands

OpenCode can extend an active message. Pi can send additional starts during a snapshot and ends out of order. The adapter binds each inspection separately, preserves failures and cancellations and counts the model step once.

- [opencode_messages.py](../../../../factory/clients/opencode_messages.py)
- [pi_client.py](../../../../factory/clients/pi_client.py)
- [trial_transport.py](../../../../factory/clients/trial_transport.py)
- [opencode_transcript.py](../../../../llm-dlc/tools/opencode_transcript.py)
- [test_offline_transcript.py](../../../../llm-dlc/tools/test_offline_transcript.py)

```json
{
  "evidence": {
    "factory/clients/opencode_messages.py": "6100fd7a8af6805c7c5e9e1b4714884ee5e4aa80074bc571e64d3e1b88825833",
    "factory/clients/pi_client.py": "db3c1ec705576c9f9286ac09d592a63d793cdbe558b842c6bdd24126cead32ab",
    "factory/clients/trial_transport.py": "f7c7ccc93bcefcc3d724c65d22d9c27e8fce7dd4fc1b52786a26d1e8410fcf7b",
    "llm-dlc/tools/opencode_transcript.py": "9e498fbdb0bb57688c6cbba02683cc3e8cb6f82c951df654ca217a1a87263c03",
    "llm-dlc/tools/test_offline_transcript.py": "611e8f058947f7d37dfa88c0579062d252797563e820a0269016f63e4cb36fc7"
  },
  "id": "offline-sibling-commands",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "OpenCode can extend an active message. Pi can send additional starts during a snapshot and ends out of order. The adapter binds each inspection separately, preserves failures and cancellations and counts the model step once.",
  "title": "Keep each tool result when an offline message requests several commands"
}
```
