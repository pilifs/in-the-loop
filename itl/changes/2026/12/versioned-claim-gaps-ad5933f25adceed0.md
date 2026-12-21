# Keep later gap schemas out of legacy claim retries

Use only version one of a pending or unavailable attempt to recognize an old claim citation. A later schema can neither replace that candidate nor authorize a new citation.

- [claim_events.py](../../../../llm-dlc/tools/claim_events.py)
- [test_factory_events.py](../../../../llm-dlc/tools/test_factory_events.py)

```json
{
  "evidence": {
    "llm-dlc/tools/claim_events.py": "a9b4596f029d398142d2e238a0e179ec4f6aaf871d3ec4c9ea04368dad50e2d6",
    "llm-dlc/tools/test_factory_events.py": "38d53ac8965c2b87ffcc35adebe8d115a49ab3a5a8b8c7f85c27956e52c12fcf"
  },
  "id": "versioned-claim-gaps",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Use only version one of a pending or unavailable attempt to recognize an old claim citation. A later schema can neither replace that candidate nor authorize a new citation.",
  "title": "Keep later gap schemas out of legacy claim retries"
}
```
