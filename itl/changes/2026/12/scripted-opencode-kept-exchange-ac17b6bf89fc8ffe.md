# Retain the latest exchange in scripted OpenCode compaction

With two small exchanges the scripted client summarizes only the earlier work. It saves the newest user message ID and restores that exchange with the summary when the session reopens. The in-process lifecycle checks the model request and transcript replay across two compactions.

- [harness_standin.py](../../../../factory/clients/harness_standin.py)
- [test_offline_transcript.py](../../../../llm-dlc/tools/test_offline_transcript.py)
- [opencode-worker-0a5bbc5bbe9b.json](../../../../verification/experiments/harness-continuity/opencode-worker-0a5bbc5bbe9b.json)
- [pi-worker-0a5bbc5bbe9b.json](../../../../verification/experiments/harness-continuity/pi-worker-0a5bbc5bbe9b.json)

```json
{
  "evidence": {
    "factory/clients/harness_standin.py": "a1088e6283b51b8cfc9b3e330d61522ae056aa78f04368a71238ba7ef5b618ba",
    "llm-dlc/tools/test_offline_transcript.py": "f5f0ff2c8fbe1d4b9e11c142c7199516d042bb7770b206c08bb03ee49f7fadbd",
    "verification/experiments/harness-continuity/opencode-worker-0a5bbc5bbe9b.json": "af0fa57dcb8a365617ec89662ec35dc410762729ed82edcbea1f1d15d197efd8",
    "verification/experiments/harness-continuity/pi-worker-0a5bbc5bbe9b.json": "9d2b3f9d071e9799a7e8e3fd074fc7a5fb969cbec3bd246a75283824c032f2e7"
  },
  "id": "scripted-opencode-kept-exchange",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "With two small exchanges the scripted client summarizes only the earlier work. It saves the newest user message ID and restores that exchange with the summary when the session reopens. The in-process lifecycle checks the model request and transcript replay across two compactions.",
  "title": "Retain the latest exchange in scripted OpenCode compaction"
}
```
