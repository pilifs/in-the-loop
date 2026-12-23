# Count each converted ledger value once

Comparisons leave conversion totals unchanged. Notes reuse the imported item, command answers are already decoded, and a delivery to a consumer named answer stays separate. Each lookup now builds its membership set once.

- [check_work.py](../../../../engine/python/check_work.py)
- [ledger_load.py](../../../../engine/work/ledger_load.py)

```json
{
  "evidence": {
    "engine/python/check_work.py": "743d0c3c4ed8cd314ef4341d99003cf77addf565b1c224bdc44f5bdbe622b5bd",
    "engine/work/ledger_load.py": "b5189b6ac6f24dedefeafbf95d70ee643205ee385181c7576c3761a07cebd8a9"
  },
  "id": "shared-work-ledger-counts",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Comparisons leave conversion totals unchanged. Notes reuse the imported item, command answers are already decoded, and a delivery to a consumer named answer stays separate. Each lookup now builds its membership set once.",
  "title": "Count each converted ledger value once"
}
```
