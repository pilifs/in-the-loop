# Keep fix-only remaining defects when a review is reassessed

A reassessment that records a matching or observed fix under outcome now keeps its original finding. An explicit conclusion still takes priority.

- [oco-8-results.md](../../../../llm-dlc/loops/oco-8-results.md)
- [review_findings.py](../../../../llm-dlc/tools/review_findings.py)
- [test_review_findings.py](../../../../llm-dlc/tools/test_review_findings.py)

```json
{
  "evidence": {
    "llm-dlc/loops/oco-8-results.md": "6bf522380907502ac9540be4d18f5208dbec945ce6e7ba62bc996b243a253add",
    "llm-dlc/tools/review_findings.py": "40bcabf1548d38cdc98bd166b785beca1ae5b583657c431e7a2de7f742541118",
    "llm-dlc/tools/test_review_findings.py": "1614064825e5291f3045c2899d490183e2a006b3357ffa70dd901ed073bcedfe"
  },
  "id": "fix-only-findings",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "A reassessment that records a matching or observed fix under outcome now keeps its original finding. An explicit conclusion still takes priority.",
  "title": "Keep fix-only remaining defects when a review is reassessed"
}
```
