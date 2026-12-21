# Trace a changed prerequisite rule into a worker review

Replay job dependencies at 85 recorded admissions. Following two prerequisite paths reveals why a single exception cannot preserve the storage warning. A portable review reproduces the narrower rule and its two required exceptions.

- [admission.py](../../../../llm-dlc/tools/loop_review/admission.py)
- [admissions.md](../../../../llm-dlc/tools/loop_review/admissions.md)
- [test_loop_review.py](../../../../llm-dlc/tools/test_loop_review.py)

```json
{
  "brief": "getintheloop-north-star",
  "evidence": {
    "llm-dlc/tools/loop_review/admission.py": "0030313693e3826581c7a80c67185aa1d31c47be477c47733df8c40b91d38877",
    "llm-dlc/tools/loop_review/admissions.md": "db30b5c54bb20dcfe8b346e0f6bf7e08b39de847c5d3b9e38762bc807d48ad46",
    "llm-dlc/tools/test_loop_review.py": "c665d609a7e8142a6196673ade2e035d50b307e56a1759a6e700ac3b51b23b7c"
  },
  "id": "review-job-admissions",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Replay job dependencies at 85 recorded admissions. Following two prerequisite paths reveals why a single exception cannot preserve the storage warning. A portable review reproduces the narrower rule and its two required exceptions.",
  "title": "Trace a changed prerequisite rule into a worker review"
}
```
