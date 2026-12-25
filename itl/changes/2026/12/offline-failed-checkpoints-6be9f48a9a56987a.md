# Keep the verified end of failed offline attempts

Preserve the last verified tool result, reply, counters and redacted diagnostics on failure or cancellation. Keep delivery blocked without a successful receipt.

- [README.md](../../../../factory/clients/README.md)
- [trial_transport.py](../../../../factory/clients/trial_transport.py)
- [test_offline_transcript.py](../../../../llm-dlc/tools/test_offline_transcript.py)

```json
{
  "evidence": {
    "factory/clients/README.md": "426257e0bb052d59268b0c231259f4391dcb7fd5ca5c0124b299d2bc103b7ea4",
    "factory/clients/trial_transport.py": "646aab99a74745cfa5dc43497933461751ef3914fcf291e49cfbbea1322cba8e",
    "llm-dlc/tools/test_offline_transcript.py": "7c7a03565628c4ca41c2386a04bf183324a1ffd4577530013552caf015fb1856"
  },
  "id": "offline-failed-checkpoints",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Preserve the last verified tool result, reply, counters and redacted diagnostics on failure or cancellation. Keep delivery blocked without a successful receipt.",
  "title": "Keep the verified end of failed offline attempts"
}
```
