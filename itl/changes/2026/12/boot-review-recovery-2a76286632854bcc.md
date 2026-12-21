# Check the saved review decision before resuming publication

Verify the pending entry, selected amendment and effective changes against the exact queue record. Reject a valid shard from a different confirmation before any commit or launch can proceed.

- [intake_delivery.py](../../../../llm-dlc/tools/intake_delivery.py)
- [test_brief_intake.py](../../../../llm-dlc/tools/test_brief_intake.py)

```json
{
  "evidence": {
    "llm-dlc/tools/intake_delivery.py": "926cda0417f63d71f2a2e8fa0a5ae92a594b56a3831b6d1163951d42bcf93df9",
    "llm-dlc/tools/test_brief_intake.py": "d34d2452e44b3187f9c644d5d5ecb71167fed18eb097e701214c8a783ac4822a"
  },
  "id": "boot-review-recovery",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Verify the pending entry, selected amendment and effective changes against the exact queue record. Reject a valid shard from a different confirmation before any commit or launch can proceed.",
  "title": "Check the saved review decision before resuming publication"
}
```
