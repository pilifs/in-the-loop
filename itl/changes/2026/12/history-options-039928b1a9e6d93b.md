# Reject ignored history reader options in live commands

Reject an explicit --itl without --history for discovery status and rounds show. Keep existing reader selection for historical commands, standalone factory operations and local test-cost history.

- [ARCHITECTURE.md](../../../../ARCHITECTURE.md)
- [test_cost_observations.py](../../../../lib/tools/test_cost_observations.py)
- [factory-events.md](../../../../llm-dlc/factory-events.md)
- [merge_discovery.py](../../../../llm-dlc/tools/merge_discovery.py)
- [rounds.py](../../../../llm-dlc/tools/rounds.py)
- [test_factory_events.py](../../../../llm-dlc/tools/test_factory_events.py)

```json
{
  "evidence": {
    "ARCHITECTURE.md": "04201a0a12702bc19df7e8c7d89e09083c06897db532b9eb2769560d93e4d4a7",
    "lib/tools/test_cost_observations.py": "decd757be007b05d40c20822e4eec1291a453bac3ed1a410f08d991120caa931",
    "llm-dlc/factory-events.md": "6be1861f781c823ecac211090083edfb22bfb003f90c7a6ba992c2e18262b25d",
    "llm-dlc/tools/merge_discovery.py": "e6d70a852fa0867b141415367c2e630e6c3fcced738f1da3ce24dac60bf2d004",
    "llm-dlc/tools/rounds.py": "adf5c386f4883b3bef5c604ca8321697cac37b7be6a8b370df23af35e24a626c",
    "llm-dlc/tools/test_factory_events.py": "d1ba074b89736bf9ed556b30c7e9431667f44174295c00b38613e50a7c9904dc"
  },
  "id": "history-options",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Reject an explicit --itl without --history for discovery status and rounds show. Keep existing reader selection for historical commands, standalone factory operations and local test-cost history.",
  "title": "Reject ignored history reader options in live commands"
}
```
