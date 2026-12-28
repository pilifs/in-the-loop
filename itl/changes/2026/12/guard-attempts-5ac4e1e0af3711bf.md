# Read each saved attempt once when checking several guards

The automatic report, explicit guard lookup and record comparison now share attempt bytes within one assessment. Twelve synthetic guards required two reads. The reader still checks each reference independently.

- [guard_evidence.py](../../../../lib/tools/guard_evidence.py)
- [test_guard_evidence.py](../../../../lib/tools/test_guard_evidence.py)
- [guard-attempts-results.md](../../../../llm-dlc/loops/guard-attempts-results.md)

```json
{
  "evidence": {
    "lib/tools/guard_evidence.py": "0c8086c9a93b79f55776b982f2227c2e006ffdf7b9a79d074346c0980799b7fe",
    "lib/tools/test_guard_evidence.py": "38093f94b93e7eb28bcebc515053188a0992b436a3451efd7ebdda0e441c4b58",
    "llm-dlc/loops/guard-attempts-results.md": "2c486ee380b0e274c429b75c563c2f4597fc6887a52271275f97bb025c5d1ce2"
  },
  "id": "guard-attempts",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The automatic report, explicit guard lookup and record comparison now share attempt bytes within one assessment. Twelve synthetic guards required two reads. The reader still checks each reference independently.",
  "title": "Read each saved attempt once when checking several guards"
}
```
