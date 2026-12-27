# Regenerate a private test handoff from saved runs

Factory keeps observations separate by run and distinguishes an earlier failure, a missing attempt and a pass on other code. A reviewer can repeat the same request.

- [tests.py](../../../../factory/commands/tests.py)
- [handoff_evidence.py](../../../../lib/tools/handoff_evidence.py)
- [test_handoff_evidence.py](../../../../lib/tools/test_handoff_evidence.py)

```json
{
  "evidence": {
    "factory/commands/tests.py": "e3db1bd5a1fbe66a6413831229be665634615407a89a08aa13fbf4a6e52d7c84",
    "lib/tools/handoff_evidence.py": "74aedd5838e0342b820210e05bfa990ec88404f23394efff9247d82d31982ee6",
    "lib/tools/test_handoff_evidence.py": "7a1d76b9e9d0785ccf10d78bb9d1d54786a726ffddd8826374dfc4d312617509"
  },
  "id": "test-handoff",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Factory keeps observations separate by run and distinguishes an earlier failure, a missing attempt and a pass on other code. A reviewer can repeat the same request.",
  "title": "Regenerate a private test handoff from saved runs"
}
```
