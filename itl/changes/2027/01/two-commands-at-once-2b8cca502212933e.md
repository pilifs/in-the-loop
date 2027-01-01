# Let one of two simultaneous commands take a conversation

A turn and a compaction, or two of either, that started in the same moment could both start a client on one conversation. Looking at a session and taking it is now one step under a lock. The second command starts nothing and says so. Found by reading the code and shown with stand-ins.

- [README.md](../../../../factory/clients/README.md)
- [agent_client.py](../../../../factory/clients/agent_client.py)
- [harness_rehearsal.py](../../../../factory/clients/harness_rehearsal.py)
- [test_harness_execution.py](../../../../factory/test_harness_execution.py)
- [test_agent_client.py](../../../../llm-dlc/tools/test_agent_client.py)

```json
{
  "evidence": {
    "factory/clients/README.md": "298d7e1e7e8884c7781da5ea449f712a3601ed86a4eefcad2691c25f04e9dc1e",
    "factory/clients/agent_client.py": "1f5c8c1e3e0e09059ff1f9d4be25cf8a6f36e382fcf41ff07ec7edd02e5221f1",
    "factory/clients/harness_rehearsal.py": "1accb3c7f9886e6807ac1f5e350b5013eaadc032300873a39a32350c0988f9bf",
    "factory/test_harness_execution.py": "1d4743b1db5930fe42cf51629271ee9eec2ffe51eee68cb51ee8288f27a057eb",
    "llm-dlc/tools/test_agent_client.py": "db5ce493afbe1f52e07a61e485f351786b718f763ff5ef73ab5b01e1e8c2345f"
  },
  "id": "two-commands-at-once",
  "kind": "regression",
  "schema": "itl-change/v1",
  "scope": "A turn and a compaction, or two of either, that started in the same moment could both start a client on one conversation. Looking at a session and taking it is now one step under a lock. The second command starts nothing and says so. Found by reading the code and shown with stand-ins.",
  "title": "Let one of two simultaneous commands take a conversation"
}
```
