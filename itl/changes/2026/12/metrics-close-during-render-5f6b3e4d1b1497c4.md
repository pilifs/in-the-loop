# Recheck log access before writing session pages

During a writer update a log can close while its metrics are being computed. Recheck the parent and contributors before writing either file. Keep existing pages for a closed parent and measure once more when a contributor closes. A second change leaves the pair untouched for a retry. Each session releases its decoded entries before the next is loaded.

- [costs.json](../../../../lib/tests/costs.json)
- [test_performance.py](../../../../llm-dlc/tools/test_performance.py)
- [trace_publisher.py](../../../../llm-dlc/tools/trace_publisher.py)

```json
{
  "evidence": {
    "lib/tests/costs.json": "d4ed1933da6ad8f5e7f322a4ff7888a700888f1a1caa5c3f6210001118d9f7f8",
    "llm-dlc/tools/test_performance.py": "55364c06e99285fd05b29a32d8e49d382c2b1c0366e9fe60739e9954f9949cef",
    "llm-dlc/tools/trace_publisher.py": "a0062c30f8001ac717691a471ba81d89411d36bb3bdd04083334f7d18cdfd4cb"
  },
  "id": "metrics-close-during-render",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "During a writer update a log can close while its metrics are being computed. Recheck the parent and contributors before writing either file. Keep existing pages for a closed parent and measure once more when a contributor closes. A second change leaves the pair untouched for a retry. Each session releases its decoded entries before the next is loaded.",
  "title": "Recheck log access before writing session pages"
}
```
