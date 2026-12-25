# Explain hold blockers before a checkpoint

A local comparison identifies affected holds by number, counts paths and related job records through merges and points to the earlier candidate for a full check. Only a person can inspect the private details.

- [redaction.py](../../../../factory/commands/redaction.py)
- [test_redaction.py](../../../../factory/test_redaction.py)
- [held_results.py](../../../../llm-dlc/tools/held_results.py)
- [hold_impact.py](../../../../llm-dlc/tools/hold_impact.py)

```json
{
  "evidence": {
    "factory/commands/redaction.py": "b8917c43adc3dc2a570edb362cdd2941b3a8eaa17464350cb34edbe792909129",
    "factory/test_redaction.py": "3482a830f538d90453980fe7608f08537b6c568094364d2c567a7e4af060aecc",
    "llm-dlc/tools/held_results.py": "439d2acc677b09864320ed58379309a4d70d83709dc3c50991b239e0fe84ab5a",
    "llm-dlc/tools/hold_impact.py": "f2965b460b8626ff6923c28335d50f2b9d797a276997490fb42f46ce176f432b"
  },
  "id": "hold-impact",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "A local comparison identifies affected holds by number, counts paths and related job records through merges and points to the earlier candidate for a full check. Only a person can inspect the private details.",
  "title": "Explain hold blockers before a checkpoint"
}
```
