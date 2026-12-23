# Count a failed agy command as failed

The recorder of queued agy turns takes a command's status from what agy says above the output. To agy every command that ran is done, so 260 failed commands in 66 recorded turns had been stored as completed. A command that agy stopped now counts as cancelled, and one without such a sentence has no status. The reader in itl knows the same sentences, so a failed command with a long output no longer reads as unknown there. Records written before this stay as they are.

- [agy.rs](../../../../engine/cli/src/events/agy.rs)
- [client_events.py](../../../../llm-dlc/tools/client_events.py)
- [56b1b9eb29.json](../../../../replays/turns/56b1b9eb29.json)
- [component.py](../../../../replays/turns/component.py)
- [fb34fcd030.json](../../../../replays/turns/fb34fcd030.json)

```json
{
  "evidence": {
    "engine/cli/src/events/agy.rs": "8938c6a770b8d4d3622480e4baf3785a2265e959a7d48b6624c83013bc2063e5",
    "llm-dlc/tools/client_events.py": "0402651555c4c46e2bb0e77152ab30acc1a78b01f6e067fbffa1afa20b1fd919",
    "replays/turns/56b1b9eb29.json": "03c3cb7d834c711d530a79fe62ed9297a268fa42781abaa8819bd3b90b73847a",
    "replays/turns/component.py": "4f81833f8305da024e1fb55e4a65061c51a6f6d724a84ea78bb396fcd92d3405",
    "replays/turns/fb34fcd030.json": "90fa2c084ef98d239e2238cc2c5f80a835fddcd25406ddaa7f3e197c136e09f4"
  },
  "id": "agy-command-status",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "The recorder of queued agy turns takes a command's status from what agy says above the output. To agy every command that ran is done, so 260 failed commands in 66 recorded turns had been stored as completed. A command that agy stopped now counts as cancelled, and one without such a sentence has no status. The reader in itl knows the same sentences, so a failed command with a long output no longer reads as unknown there. Records written before this stay as they are.",
  "title": "Count a failed agy command as failed"
}
```
