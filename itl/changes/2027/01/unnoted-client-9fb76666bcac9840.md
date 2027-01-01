# Hold a session whose client was started and never noted

If the launcher of Codex or Antigravity was killed between the start of its client and the note of that client's process, the next turn or reconcile could start a second client beside the first. The mark of an open turn now says that a client is being started, and such a session is held. Only a restart of the machine, or a person who looked and says so, settles it. Claude Code's turns and compactions are not covered.

- [README.md](../../../../factory/clients/README.md)
- [agent_client.py](../../../../factory/clients/agent_client.py)
- [harness_rehearsal.py](../../../../factory/clients/harness_rehearsal.py)
- [test_harness_execution.py](../../../../factory/test_harness_execution.py)
- [test_turn_ledger.py](../../../../factory/test_turn_ledger.py)
- [test_agent_client.py](../../../../llm-dlc/tools/test_agent_client.py)

```json
{
  "evidence": {
    "factory/clients/README.md": "bc7d57715563bdb448b944ba2f43245f6679ce00a3910bc89097f1631a75f38b",
    "factory/clients/agent_client.py": "ccdc31ee19c4884edf4f7383e41c0b794b28d0c3ee3540630c4154a9b3359819",
    "factory/clients/harness_rehearsal.py": "b0bfcdac9d39520fee1291730a464b66b29aedeed3083d5d2af49e1e438967e3",
    "factory/test_harness_execution.py": "d76cfc53620d1bd805fbd099f7761998530d457db5265de16237c8d895ed69f6",
    "factory/test_turn_ledger.py": "df07c275f9351696156343f4c72b4f9dbf091917458641c5f1260198ffd440f8",
    "llm-dlc/tools/test_agent_client.py": "e62e7c59bade3cb8e821f967a5e0d3c72cfafec808e454187734b17f4cd46858"
  },
  "id": "unnoted-client",
  "kind": "regression",
  "schema": "itl-change/v1",
  "scope": "If the launcher of Codex or Antigravity was killed between the start of its client and the note of that client's process, the next turn or reconcile could start a second client beside the first. The mark of an open turn now says that a client is being started, and such a session is held. Only a restart of the machine, or a person who looked and says so, settles it. Claude Code's turns and compactions are not covered.",
  "title": "Hold a session whose client was started and never noted"
}
```
