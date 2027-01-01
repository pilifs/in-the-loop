# Hold a conversation while Codex compacts it

A compaction of Codex left no mark, so a turn could start beside it, and after a killed launcher nobody saw whether its server still worked. It is now marked like a turn. A turn, another compaction and reconcile refuse until the server has ended. Found by reading the code and shown with stand-ins.

- [README.md](../../../../factory/clients/README.md)
- [agent_client.py](../../../../factory/clients/agent_client.py)
- [harness_rehearsal.py](../../../../factory/clients/harness_rehearsal.py)
- [test_harness_execution.py](../../../../factory/test_harness_execution.py)
- [test_agent_client.py](../../../../llm-dlc/tools/test_agent_client.py)

```json
{
  "evidence": {
    "factory/clients/README.md": "e394298a89b8680fffb83a241ee733313677ae6017e7045efb3675fa1279ff48",
    "factory/clients/agent_client.py": "098972fc23bbf1cd6f995b3d1b3d0d74f72d5a5213b7924abb2724d585f4ba82",
    "factory/clients/harness_rehearsal.py": "c83a6ddb846cd7a1360932e36c05fb7a53ce8aaf7a7139292e9e34d7a23dce8a",
    "factory/test_harness_execution.py": "62a760a040dfa1c9ecdef0d3023aed03e0e99b213b742d34dee5edac0b7dd9cb",
    "llm-dlc/tools/test_agent_client.py": "9fb8a02ea85fd755d28472f57efce7f0d4078e581d0c64d2b39409b267e37b32"
  },
  "id": "unmarked-compaction",
  "kind": "regression",
  "schema": "itl-change/v1",
  "scope": "A compaction of Codex left no mark, so a turn could start beside it, and after a killed launcher nobody saw whether its server still worked. It is now marked like a turn. A turn, another compaction and reconcile refuse until the server has ended. Found by reading the code and shown with stand-ins.",
  "title": "Hold a conversation while Codex compacts it"
}
```
