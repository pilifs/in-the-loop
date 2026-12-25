# Require the canonical writer for run landings

An unconfigured checkout now refuses a run landing before changing the checkout. The writer continues to handle admission, merge preparation and receipts. The queue and replay retain the timing and ancestry helpers they use.

- [landing.py](../../../../factory/landing/landing.py)
- [test_landing.py](../../../../llm-dlc/tools/test_landing.py)
- [test_landing_timing.py](../../../../llm-dlc/tools/test_landing_timing.py)

```json
{
  "evidence": {
    "factory/landing/landing.py": "84594511b82d551333bac453663b13b9735cde9c37920e911a779fcd9d39971e",
    "llm-dlc/tools/test_landing.py": "47c2804aae0fd9af025b57d0cbd0df3783e59d3438e6eecd39d40556f6d502be",
    "llm-dlc/tools/test_landing_timing.py": "aad9651d17a60fb7587585ee84fd65e4dbec425d9e1c682b62b967240a6c881f"
  },
  "id": "writer-only-landing",
  "kind": "decision",
  "schema": "itl-change/v1",
  "scope": "An unconfigured checkout now refuses a run landing before changing the checkout. The writer continues to handle admission, merge preparation and receipts. The queue and replay retain the timing and ancestry helpers they use.",
  "title": "Require the canonical writer for run landings"
}
```
