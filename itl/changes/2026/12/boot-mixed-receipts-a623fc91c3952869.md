# Match legacy and managed dispatch receipts in the same report

Choose the matching fields for each receipt and use those same identities to select scoped observations. Preserve strong dispatch identities and flag overlapping legacy receipts as ambiguous.

- [evidence_projection.py](../../../../llm-dlc/tools/evidence_projection.py)
- [test_evidence_coverage.py](../../../../llm-dlc/tools/test_evidence_coverage.py)

```json
{
  "evidence": {
    "llm-dlc/tools/evidence_projection.py": "305c0c912d002ab18681f4606ca4ac263fc83b7067c6c266134f944b2bb4cfb4",
    "llm-dlc/tools/test_evidence_coverage.py": "427ad541abfba3cf706489662c4533dcb015de99207605b5393148aa9fc56440"
  },
  "id": "boot-mixed-receipts",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Choose the matching fields for each receipt and use those same identities to select scoped observations. Preserve strong dispatch identities and flag overlapping legacy receipts as ambiguous.",
  "title": "Match legacy and managed dispatch receipts in the same report"
}
```
