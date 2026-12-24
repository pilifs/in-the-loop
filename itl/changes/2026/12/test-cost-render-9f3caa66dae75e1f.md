# Skip repeat inventory renders at the same commit

The landing writer starts a fresh estimate for each new input. A later request at the same commit gets a coverage receipt only when the writer confirms the earlier publication. Each request keeps its own delivery and a live test-cost lease prevents a second worker starting the same render.

- [writer_ledger.py](../../../../factory/landing/writer_ledger.py)
- [specification.md](../../../../llm-dlc/specification.md)
- [test_writer_private.py](../../../../llm-dlc/tools/test_writer_private.py)
- [writer_projections.py](../../../../llm-dlc/tools/writer_projections.py)

```json
{
  "evidence": {
    "factory/landing/writer_ledger.py": "e3a9ba201dc50cb1f2bd0e7e30402db7e472ff8ab7c6fc683eed019a2dae4d84",
    "llm-dlc/specification.md": "cc615ab4a16ffdf021d5f32a957301bc9e4bff3468a51d5241aabfd33c7a0cf7",
    "llm-dlc/tools/test_writer_private.py": "8c0f184d95d324343cd1e8e604dd9918f14250ffb2cc999fc45ed03be761a599",
    "llm-dlc/tools/writer_projections.py": "f791563f9e5b4f02ed8c37f5875266a08a904c7c22a4423de53a7eb20157c449"
  },
  "id": "test-cost-render",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The landing writer starts a fresh estimate for each new input. A later request at the same commit gets a coverage receipt only when the writer confirms the earlier publication. Each request keeps its own delivery and a live test-cost lease prevents a second worker starting the same render.",
  "title": "Skip repeat inventory renders at the same commit"
}
```
